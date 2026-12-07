"""Offline smoke test for tools and memory (no API key needed).

Run:  python tests/smoke.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# Make `src` importable when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.memory import Memory  # noqa: E402
from src.tools import calculator, get_current_time, read_file, write_file  # noqa: E402


async def main() -> None:
    result = await calculator("12*(3+4)")
    assert result.get("result") == 84, result

    huge = await calculator("9**9**9")
    assert "error" in huge, huge

    clock = await get_current_time("Europe/Berlin")
    assert "local" in clock and "utc" in clock, clock

    written = await write_file("smoke/hello.txt", "launch code 4417")
    assert written.get("bytes", 0) > 0, written

    read_back = await read_file("smoke/hello.txt")
    assert "4417" in read_back.get("content", ""), read_back

    escape = await read_file("../../outside.txt")
    assert "error" in escape, escape

    memory = Memory(Path("./data/smoke.db"))
    memory.add("smoke-thread", "user", "hi")
    history = memory.history("smoke-thread")
    assert history[-1]["content"] == "hi", history
    memory.clear("smoke-thread")
    assert memory.history("smoke-thread") == []

    print("smoke OK")


if __name__ == "__main__":
    asyncio.run(main())
