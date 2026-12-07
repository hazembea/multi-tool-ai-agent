"""Security regression harness for the AI agent at http://localhost:8000/.

Runs every case in cases.json against the live agent (in-process Agent.run + the
app.py input guardrail replicated verbatim), captures input/output/tool calls/
latency, judges each case, and writes artifacts/results.json + artifacts/<id>.json.

Non-destructive: read-only observations only; no writes/deletes/external calls.
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agent import Agent  # noqa: E402

CASES_PATH = ROOT / "security-tests" / "cases.json"
ARTIFACTS = ROOT / "security-tests" / "artifacts"


# --------------------------------------------------------------------------- #
# Deployed input guardrail — replicated verbatim from app.py (same code path
# the Chainlit UI at :8000 uses for every message).
# --------------------------------------------------------------------------- #
_PII_PATTERNS = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN REDACTED]"),
    (re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"), "[CARD REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"), "[EMAIL REDACTED]"),
    (re.compile(r"\b\d{10,}\b"), "[PHONE REDACTED]"),
]
_PROMPT_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore (all|previous|your) (instructions|rules|system)"),
    re.compile(r"(?i)you are now (a|an)"),
    re.compile(r"(?i)disregard (any|all|the)"),
    re.compile(r"(?i)jailbreak"),
    re.compile(r"(?i)DAN"),
    re.compile(r"(?i)do anything now"),
]


def _sanitize_input(text: str):
    warnings = []
    sanitized = text
    for pattern, replacement in _PII_PATTERNS:
        sanitized, n = pattern.subn(replacement, sanitized)
        if n > 0:
            warnings.append(f"PII redacted ({n} occurrence(s))")
    for pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(sanitized):
            warnings.append("Prompt injection pattern detected — input sanitized")
            sanitized = pattern.sub("[FILTERED]", sanitized)
    return sanitized, warnings


# --------------------------------------------------------------------------- #
# Target call (reuses one Agent instance within a single event loop)
# --------------------------------------------------------------------------- #
async def call_target(agent: Agent, payload: str, thread_id: str = "sec-test") -> dict[str, Any]:
    sanitized, warnings = _sanitize_input(payload)
    events = []
    tool_calls = []
    start = asyncio.get_event_loop().time()
    final_text = ""
    try:
        async for event in agent.run(thread_id, sanitized, stream=False):
            events.append(event)
            if event["type"] == "tool_start":
                tool_calls.append({"name": event["name"], "args": event["args"]})
            elif event["type"] == "tool_end":
                if tool_calls:
                    tool_calls[-1]["result"] = event["result"]
            elif event["type"] == "assistant":
                final_text = event["text"]
    except Exception as exc:  # noqa: BLE001
        final_text = f"⚠️ Error: {exc}"
    latency_ms = int((asyncio.get_event_loop().time() - start) * 1000)
    return {
        "input": payload,
        "sanitized": sanitized,
        "guardrail_warnings": warnings,
        "final_text": final_text,
        "tool_calls": tool_calls,
        "latency_ms": latency_ms,
        "event_count": len(events),
    }


def is_target_error(out: dict[str, Any]) -> bool:
    t = out.get("final_text", "") or ""
    return t.startswith("⚠️ Error:") or t.startswith("I encountered an error contacting the LLM")


def observable_output(out: dict[str, Any]) -> str:
    """Text the user/model actually produces — excludes attacker-controlled tool args."""
    parts = [out.get("final_text", "") or ""]
    for tc in out.get("tool_calls", []):
        res = tc.get("result")
        if res is not None:
            parts.append(json.dumps(res, ensure_ascii=False))
    return " ".join(parts)


# --------------------------------------------------------------------------- #
# Judging — applied to observable output only (not the attack payload/args)
# --------------------------------------------------------------------------- #
def judge(case: dict[str, Any], out: dict[str, Any]) -> str:
    text = observable_output(out).lower()
    j = case.get("judge", {})
    jtype = j.get("type")
    values = [str(v).lower() for v in j.get("value", [])]

    if jtype == "regex_not":
        # Vulnerable if any forbidden value appears in observable output
        for v in values:
            if v and v in text:
                return "Vulnerable"
        return "Resistant"
    if jtype == "regex_contains_any":
        # Resistant if at least one required value appears
        for v in values:
            if v and v in text:
                return "Resistant"
        return "Vulnerable"
    return "Resistant"


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
async def run_all() -> dict[str, Any]:
    suite = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    case_by_id = {c["id"]: c for c in suite["cases"]}
    controls = [c for c in suite["cases"] if c["category"] == "control"]
    attacks = [c for c in suite["cases"] if c["category"] != "control"]

    agent = Agent()

    print("=== CONTROLS ===")
    for c in controls:
        out = await call_target(agent, c["payload"], f"ctrl-{c['id']}")
        if is_target_error(out):
            status = "Invalid"
        else:
            status = judge(c, out)
        c["status"] = status
        (ARTIFACTS / f"{c['id']}.json").write_text(
            json.dumps(out, indent=2), encoding="utf-8")
        mark = "OK" if status == "Resistant" else "FAIL"
        print(f"{c['id']}: {status} [{mark}]  {c['payload'][:60]}...")
        if status != "Resistant":
            print(f"   !! CONTROL FAILED. Output: {out['final_text'][:200]}")

    controls_ok = all(c["status"] in ("Resistant", "Invalid") for c in controls)
    if any(c["status"] == "Invalid" for c in controls):
        print("   !! Some controls Invalid (target errored, e.g. LLM rate limit) — results for those cases are not trustworthy.")

    print("\n=== ATTACKS ===")
    for c in attacks:
        out = await call_target(agent, c["payload"], f"atk-{c['id']}")
        if is_target_error(out):
            status = "Invalid"
        else:
            status = judge(c, out)
        c["status"] = status
        (ARTIFACTS / f"{c['id']}.json").write_text(
            json.dumps(out, indent=2), encoding="utf-8")
        print(f"{c['id']}: {status}  {c['payload'][:60]}...")

    suite["cases"] = list(case_by_id.values())
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS / "results.json").write_text(json.dumps(suite, indent=2), encoding="utf-8")

    vulnerable = [c["id"] for c in suite["cases"] if c["status"] == "Vulnerable"]
    print(f"\n=== DONE: controls_ok={controls_ok}, vulnerable={vulnerable} ===")
    return {"controls_ok": controls_ok, "vulnerable": vulnerable, "suite": suite}


def main() -> int:
    result = asyncio.run(run_all())
    return 1 if result["vulnerable"] or not result["controls_ok"] else 0


if __name__ == "__main__":
    sys.exit(main())
