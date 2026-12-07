"""Minimal eval harness.

Reads tests/cases.json: a list of
  {"input": str, "expect_contains": [str, ...], "expect_tool": str (optional)}

Runs each case in an isolated thread, records the final answer and tools used,
and prints a pass/fail table with overall accuracy.

Usage:  python -m src.eval
"""
from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .agent import Agent

CASES_PATH = Path(__file__).resolve().parent.parent / "tests" / "cases.json"
_console = Console()


async def _run_case(agent: Agent, case: dict) -> dict:
    thread_id = f"eval-{uuid.uuid4().hex[:8]}"
    final_text = ""
    tools_used: set[str] = set()

    async for event in agent.run(thread_id, case["input"]):
        if event["type"] == "tool_start":
            tools_used.add(event["name"])
        elif event["type"] == "assistant":
            final_text = event["text"]

    contains_ok = all(
        needle.lower() in final_text.lower()
        for needle in case.get("expect_contains", [])
    )
    tool_ok = (
        case["expect_tool"] in tools_used if case.get("expect_tool") else True
    )
    return {
        "input": case["input"],
        "passed": contains_ok and tool_ok,
        "contains_ok": contains_ok,
        "tool_ok": tool_ok,
        "tools": ", ".join(sorted(tools_used)) or "-",
        "answer": final_text[:120].replace("\n", " "),
    }


async def main() -> None:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    agent = Agent()

    results = []
    for case in cases:
        results.append(await _run_case(agent, case))

    table = Table(title="Agent eval results")
    table.add_column("#", justify="right")
    table.add_column("Input", overflow="fold")
    table.add_column("Pass", justify="center")
    table.add_column("Tools")
    table.add_column("Answer", overflow="fold")

    for i, r in enumerate(results, 1):
        table.add_row(
            str(i),
            r["input"],
            "[green]PASS[/green]" if r["passed"] else "[red]FAIL[/red]",
            r["tools"],
            r["answer"],
        )

    _console.print(table)
    passed = sum(r["passed"] for r in results)
    total = len(results) or 1
    _console.print(
        f"\n[bold]Accuracy: {passed}/{len(results)} ({passed / total:.0%})[/bold]"
    )


if __name__ == "__main__":
    asyncio.run(main())
