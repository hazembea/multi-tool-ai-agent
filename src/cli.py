"""Terminal chat client — test the agent without a browser.

Run:  python -m src.cli [project_name]
Type 'exit' or press Ctrl+C to quit.
"""
from __future__ import annotations

import asyncio
import sys
import uuid

from rich.console import Console

from .agent import Agent

console = Console()


async def main() -> None:
    # Project-based memory: use project name as thread_id
    project_name = sys.argv[1] if len(sys.argv) > 1 else "default"
    thread_id = f"project-{project_name}"
    
    agent = Agent()
    console.print(
        f"[bold]Agent ready (project: {project_name}).[/bold] Type a message, or 'exit' to quit.\n"
        f"[dim]model={agent.settings.model} max_steps={agent.settings.max_steps} thread={thread_id}[/dim]\n"
    )
    while True:
        try:
            text = console.input("[bold cyan]you>[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        if text.lower() in {"exit", "quit", ":q"}:
            break

        async for event in agent.run(thread_id, text):
            kind = event["type"]
            if kind == "tool_start":
                console.print(f"[yellow]>> {event['name']}[/yellow] {event['args']}")
            elif kind == "tool_end":
                preview = str(event["result"])
                if len(preview) > 300:
                    preview = preview[:300] + "..."
                console.print(f"[dim]<< {event['name']}: {preview}[/dim]")
            elif kind == "assistant":
                console.print(f"[bold green]agent>[/bold green] {event['text']}\n")

    console.print("[dim]bye[/dim]")


if __name__ == "__main__":
    asyncio.run(main())
