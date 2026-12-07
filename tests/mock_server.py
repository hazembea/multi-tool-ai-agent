"""Mock OpenAI-compatible server for offline testing.

Speaks just enough of /v1/chat/completions to exercise the agent's tool loop
without a real API key or network call.

Run:  uvicorn tests.mock_server:app --port 9099
Then: set OPENAI_API_KEY=test
      set OPENAI_BASE_URL=http://127.0.0.1:9099/v1
      python -m src.eval
"""
from __future__ import annotations

import json

from fastapi import FastAPI, Request

app = FastAPI(title="Mock OpenAI API")


def _completion(message: dict, finish_reason: str = "stop") -> dict:
    return {
        "id": "chatcmpl-mock",
        "object": "chat.completion",
        "created": 0,
        "model": "mock",
        "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


@app.post("/v1/chat/completions")
async def chat_completions(request: Request) -> dict:
    body = await request.json()
    messages = body.get("messages", [])
    last = messages[-1] if messages else {"role": "user", "content": ""}

    # Second turn: the model has seen a tool result -> answer with it.
    if last.get("role") == "tool":
        content = str(last.get("content", ""))
        return _completion(
            {"role": "assistant", "content": f"Tool result: {content[:600]}"}
        )

    text = (last.get("content") or "").lower()
    if "time" in text:
        name, args = "get_current_time", {"timezone_name": "Europe/Berlin"}
    elif any(word in text for word in ("file", "readme", "notes", "read")):
        name, args = "read_file", {"path": "notes.md"}
    else:
        name, args = "calculator", {"expression": "12*(3+4)"}

    return _completion(
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_mock_1",
                    "type": "function",
                    "function": {
                        "name": name,
                        "arguments": json.dumps(args),
                    },
                }
            ],
        },
        finish_reason="tool_calls",
    )
