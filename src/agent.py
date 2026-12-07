"""ReAct agent loop over an OpenAI-compatible chat model.

Yields event dicts so any UI (Chainlit, CLI, web) can render progress:
  {"type": "assistant", "text": str}
  {"type": "assistant_delta", "text": str}   # streaming chunks
  {"type": "tool_start", "id": str, "name": str, "args": dict}
  {"type": "tool_end",   "id": str, "name": str, "result": dict}

The ``id`` is the model's tool-call id, letting a UI pair concurrent
tool_start/tool_end events even when several tools run in parallel.
"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from .config import Settings, load_settings
from .llm import LLM
from .memory import Memory
from .tools import TOOLS, dispatch, sanitize_tool_output

_MAX_TOOL_PAYLOAD = 8000


class Agent:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or load_settings()
        self.llm = LLM(self.settings)
        self.memory = Memory(self.settings.db_path)

    async def run(
        self, thread_id: str, user_text: str, stream: bool | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        """Run the ReAct loop.

        If stream=True (or settings.stream is True), yields assistant_delta
        events for streaming UI. Otherwise yields a single assistant event
        at the end.
        """
        if stream is None:
            stream = self.settings.stream

        self.memory.add(thread_id, "user", user_text, source="user")

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.settings.system_prompt}
        ]
        # Only replay conversational turns (skip persisted tool records).
        messages += [
            m for m in self.memory.history(thread_id) if m["role"] in ("user", "assistant")
        ]

        for _ in range(max(1, self.settings.max_steps)):
            try:
                response = await self.llm.chat_completion(messages, TOOLS, stream=stream)
            except Exception as exc:  # noqa: BLE001
                fallback = (
                    f"I encountered an error contacting the LLM: {exc}. "
                    "Please check your API key and endpoint configuration."
                )
                self.memory.add(thread_id, "assistant", fallback, source="assistant")
                yield {"type": "assistant", "text": fallback}
                return

            if stream:
                # Streaming mode: accumulate text and tool calls
                full_content = ""
                tool_calls_accum: dict[int, dict[str, Any]] = {}

                async for chunk in response:
                    delta = chunk.choices[0].delta
                    content = delta.content or ""
                    if content:
                        full_content += content
                        yield {"type": "assistant_delta", "text": content}

                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            idx = tc.index
                            if idx not in tool_calls_accum:
                                tool_calls_accum[idx] = {
                                    "id": tc.id or f"call_{idx}",
                                    "name": tc.function.name or "",
                                    "arguments": tc.function.arguments or "",
                                }
                            else:
                                if tc.function.arguments:
                                    tool_calls_accum[idx]["arguments"] += tc.function.arguments

                # After stream ends, process tool calls if any
                if not tool_calls_accum:
                    self.memory.add(thread_id, "assistant", full_content, source="assistant")
                    yield {"type": "assistant", "text": full_content}
                    return

                # Build assistant message with tool calls
                assistant_msg: dict[str, Any] = {
                    "role": "assistant",
                    "content": full_content or "",
                }
                tool_call_list = []
                for idx in sorted(tool_calls_accum):
                    tc = tool_calls_accum[idx]
                    tool_call_list.append(
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {
                                "name": tc["name"],
                                "arguments": tc["arguments"],
                            },
                        }
                    )
                assistant_msg["tool_calls"] = tool_call_list
                messages.append(assistant_msg)

                for tc in tool_call_list:
                    name = tc["function"]["name"]
                    try:
                        arguments = json.loads(tc["function"]["arguments"] or "{}")
                    except json.JSONDecodeError:
                        arguments = {}

                    yield {
                        "type": "tool_start",
                        "id": tc["id"],
                        "name": name,
                        "args": arguments,
                    }
                    result = await dispatch(name, arguments)
                    result = sanitize_tool_output(result)
                    yield {
                        "type": "tool_end",
                        "id": tc["id"],
                        "name": name,
                        "result": result,
                    }

                    payload = json.dumps(result, ensure_ascii=False, default=str)
                    if len(payload) > _MAX_TOOL_PAYLOAD:
                        payload = payload[:_MAX_TOOL_PAYLOAD] + "...[truncated]"
                    messages.append(
                        {"role": "tool", "tool_call_id": tc["id"], "content": payload}
                    )
                    self.memory.add(thread_id, "tool", {"name": name, "result": result}, source="tool")

                # Continue loop to get final response after tool results
                continue

            else:
                # Non-streaming mode (original behavior)
                choice = response.choices[0].message

                if not choice.tool_calls:
                    text = choice.content or ""
                    self.memory.add(thread_id, "assistant", text, source="assistant")
                    yield {"type": "assistant", "text": text}
                    return

                messages.append(
                    {
                        "role": "assistant",
                        "content": choice.content or "",
                        "tool_calls": [tc.model_dump() for tc in choice.tool_calls],
                    }
                )

                for tool_call in choice.tool_calls:
                    name = tool_call.function.name
                    try:
                        arguments = json.loads(tool_call.function.arguments or "{}")
                    except json.JSONDecodeError:
                        arguments = {}

                    yield {
                        "type": "tool_start",
                        "id": tool_call.id,
                        "name": name,
                        "args": arguments,
                    }
                    result = await dispatch(name, arguments)
                    result = sanitize_tool_output(result)
                    yield {
                        "type": "tool_end",
                        "id": tool_call.id,
                        "name": name,
                        "result": result,
                    }

                    payload = json.dumps(result, ensure_ascii=False, default=str)
                    if len(payload) > _MAX_TOOL_PAYLOAD:
                        payload = payload[:_MAX_TOOL_PAYLOAD] + "...[truncated]"
                    messages.append(
                        {"role": "tool", "tool_call_id": tool_call.id, "content": payload}
                    )
                    self.memory.add(thread_id, "tool", {"name": name, "result": result}, source="tool")

                # Continue loop to get final response after tool results
                continue

        fallback = (
            "I stopped after reaching the maximum number of steps. "
            "Please narrow the request or increase MAX_STEPS."
        )
        self.memory.add(thread_id, "assistant", fallback, source="assistant")
        yield {"type": "assistant", "text": fallback}