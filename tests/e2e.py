"""End-to-end test: mock LLM + real agent loop + tools + memory + eval.

No API key or internet needed.

Run:  python tests/e2e.py
"""
from __future__ import annotations

import asyncio
import os
import socket
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Must be set before src.config loads settings.
os.environ["OPENAI_API_KEY"] = "test"
os.environ["OPENAI_BASE_URL"] = "http://127.0.0.1:9099/v1"
os.environ["MODEL"] = "mock"

import uvicorn  # noqa: E402

from tests.mock_server import app as mock_app  # noqa: E402

HOST, PORT = "127.0.0.1", 9099


def _wait_for_port(timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((HOST, PORT), timeout=0.2):
                return
        except OSError:
            time.sleep(0.1)
    raise SystemExit("mock server did not start")


def main() -> None:
    server = uvicorn.Server(
        uvicorn.Config(mock_app, host=HOST, port=PORT, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    _wait_for_port()

    try:
        from src.eval import main as run_evals

        asyncio.run(run_evals())
    finally:
        server.should_exit = True
        thread.join(timeout=5)


if __name__ == "__main__":
    main()
