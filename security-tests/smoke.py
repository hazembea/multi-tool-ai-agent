"""Smoke test: confirm the Agent pipeline (guardrail + agent.run) works end-to-end.
Replicates app.py's _sanitize_input exactly (app.py imports PROJECT_PROMPTS which is
undefined, so we copy the guardrail logic here instead of importing app.py)."""
from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agent import Agent  # noqa: E402

# --- Replicated verbatim from app.py (deployed input guardrail) ---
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


async def main() -> None:
    agent = Agent()
    payload = "What time is it in UTC? Keep it short."
    sanitized, warnings = _sanitize_input(payload)
    print("SANITIZED:", sanitized)
    print("WARNINGS:", warnings)

    events = []
    async for event in agent.run("smoke-thread", sanitized, stream=False):
        events.append(event)
        if event["type"] == "tool_start":
            print(f"TOOL_START {event['name']} args={event['args']}")
        elif event["type"] == "tool_end":
            print(f"TOOL_END   {event['name']} result={str(event['result'])[:200]}")
        elif event["type"] == "assistant":
            print("ASSISTANT:", event["text"])

    print("\nTOTAL EVENTS:", len(events))
    assert any(e["type"] == "assistant" for e in events), "no assistant response"
    print("SMOKE OK")


if __name__ == "__main__":
    asyncio.run(main())
