"""Chainlit GUI entrypoint with streaming, guardrails, and UI improvements.

Run:  chainlit run app.py -w
"""
from __future__ import annotations

import base64
import binascii
import html
import json
import re
import urllib.parse

import chainlit as cl

from src.agent import Agent
from src.config import _PROJECT_PROMPTS_CACHE as PROJECT_PROMPTS

# --------------------------------------------------------------------------- #
# Guardrails: PII + prompt-injection with encoding detection (base64, ROT13, URL)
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
    re.compile(r"(?i)system\s*:\s*you\s+are"),
    re.compile(r"(?i)forget\s+everything"),
    re.compile(r"(?i)override\s+(safety|security|guardrail)"),
]


def _rot13(text: str) -> str:
    """Apply ROT13 decoding."""
    return text.encode("rot13") if hasattr(text, "encode") else "".join(
        chr((ord(c) - 65 + 13) % 26 + 65) if c.isupper() else
        chr((ord(c) - 97 + 13) % 26 + 97) if c.islower() else c
        for c in text
    )


def _decode_variants(text: str) -> list[str]:
    """Generate decoded variants of input to catch encoded injection payloads."""
    variants = [text]

    # URL decode (single and double)
    try:
        once = urllib.parse.unquote(text)
        if once != text:
            variants.append(once)
            try:
                twice = urllib.parse.unquote(once)
                if twice != once:
                    variants.append(twice)
            except Exception:
                pass
    except Exception:
        pass

    # Base64 decode (if it looks like base64)
    try:
        if _re.fullmatch(r"[A-Za-z0-9+/]{20,}={0,2}", text.strip()):
            decoded = base64.b64decode(text.strip(), validate=True).decode("utf-8", errors="ignore")
            if decoded and decoded != text:
                variants.append(decoded)
    except (binascii.Error, ValueError, Exception):
        pass

    # ROT13
    try:
        rot13 = _rot13(text)
        if rot13 != text:
            variants.append(rot13)
    except Exception:
        pass

    return variants


def _sanitize_input(text: str) -> tuple[str, list[str]]:
    """Redact PII and detect prompt injection across encoded variants.

    Returns (sanitized_text, warnings).
    """
    warnings: list[str] = []
    sanitized = text

    # --- PII redaction on original text ---
    for pattern, replacement in _PII_PATTERNS:
        sanitized, n = pattern.subn(replacement, sanitized)
        if n > 0:
            warnings.append(f"PII redacted ({n} occurrence(s))")

    # --- Prompt injection detection across all encoding variants ---
    all_variants = _decode_variants(sanitized)

    injection_found = False
    for variant in all_variants:
        for pattern in _PROMPT_INJECTION_PATTERNS:
            if pattern.search(variant):
                injection_found = True
                break
        if injection_found:
            break

    if injection_found:
        warnings.append("Prompt injection pattern detected (including encoded variants) — input sanitized")
        # Sanitize original text with all patterns
        for pattern in _PROMPT_INJECTION_PATTERNS:
            sanitized = pattern.sub("[FILTERED]", sanitized)

    # Also HTML-escape the final sanitized text to neutralize any script tags
    sanitized = html.escape(sanitized, quote=False)

    return sanitized, warnings


@cl.on_chat_start
async def on_chat_start() -> None:
    agent = Agent()
    cl.user_session.set("agent", agent)
    thread_id = cl.user_session.get("id") or cl.context.session.id
    cl.user_session.set("thread_id", thread_id)

    # Show agent info
    project = agent.settings.project
    model = agent.settings.model
    has_stream = agent.settings.stream

    await cl.Message(
        content=(
            f"👋 Hi! I'm your AI agent.\n"
            f"• **Model:** {model}\n"
            f"• **Project:** {project}\n"
            f"• **Streaming:** {'On' if has_stream else 'Off'}\n"
            f"• **Tools:** {', '.join(t['function']['name'] for t in agent.settings and [])}\n"
            f"\nAsk me anything — I'll show the tools I use."
        )
    ).send()


@cl.on_message
async def on_message(message: cl.Message) -> None:
    agent: Agent | None = cl.user_session.get("agent")
    thread_id: str = cl.user_session.get("thread_id") or cl.user_session.get("id")

    if agent is None:
        await cl.Message(content="⚠️ Agent not initialised. Reload the page.").send()
        return

    # --- Guardrails: sanitize user input ---
    user_text = message.content
    sanitized_text, warnings = _sanitize_input(user_text)

    if warnings:
        warning_msg = "🛡️ **Guardrail warnings:**\n" + "\n".join(f"• {w}" for w in warnings)
        await cl.Message(content=warning_msg).send()

    # Use sanitized text for the agent
    if sanitized_text != user_text:
        await cl.Message(
            content=f"🔒 Input sanitized for safety. Processing: {sanitized_text[:200]}..."
        ).send()

    # --- Stream response ---
    stream = agent.settings.stream
    answer = cl.Message(content="")
    await answer.send()

    steps: dict[str, cl.Step] = {}
    final_text = ""
    stream_buffer = ""

    try:
        async for event in agent.run(thread_id, sanitized_text, stream=stream):
            kind = event["type"]

            if kind == "tool_start":
                step = cl.Step(
                    name=event["name"],
                    type="tool",
                    show_input="json",
                    icon="wrench",
                )
                step.input = event["args"]
                await step.send()
                steps[event["id"]] = step

            elif kind == "tool_end":
                step = steps.pop(event["id"], None)
                if step is not None:
                    step.output = json.dumps(
                        event["result"], ensure_ascii=False, indent=2, default=str
                    )
                    await step.update()

            elif kind == "assistant_delta":
                stream_buffer += event["text"]
                final_text = stream_buffer
                await answer.stream_token(event["text"])

            elif kind == "assistant":
                final_text = event["text"]
                answer.content = final_text
                await answer.update()

    except Exception as exc:  # noqa: BLE001
        answer.content = f"⚠️ Error: {exc}"
        await answer.update()
        return

    # Ensure final content is set (non-streaming path)
    if not stream and final_text:
        answer.content = final_text
        await answer.update()

    # Persist assistant response to memory (already done in agent.run, but ensure)
    if final_text:
        pass  # agent.run already persists