"""SQLite-backed conversation memory with session isolation and poisoning protection."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .config import load_settings


class Memory:
    def __init__(self, db_path: Path | None = None) -> None:
        settings = load_settings()
        self.db_path = db_path or settings.db_path
        self.max_history_turns = getattr(settings, "max_history_turns", 6)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thread_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'assistant',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_thread ON messages(thread_id)"
            )
            # Migration: add source column if it doesn't exist (for existing DBs)
            try:
                conn.execute("ALTER TABLE messages ADD COLUMN source TEXT NOT NULL DEFAULT 'assistant'")
            except sqlite3.OperationalError:
                pass  # column already exists

    def add(self, thread_id: str, role: str, content: Any, source: str = "assistant") -> None:
        """Add a message to thread history.

        source: 'user' | 'assistant' | 'tool' | 'system'
        Only 'user' and 'system' messages are replayed in future turns to prevent
        memory poisoning via assistant/tool-generated content.
        """
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO messages (thread_id, role, content, source) VALUES (?, ?, ?, ?)",
                (thread_id, role, content, source),
            )

    def history(self, thread_id: str, limit: int | None = None) -> list[dict[str, str]]:
        """Return conversation history for a thread.

        Security: Only replays 'user' and 'system' messages. Assistant/tool messages
        are NOT replayed to prevent memory poisoning (a previous turn's assistant
        output could contain injected instructions that affect future responses).
        """
        limit = limit or self.max_history_turns
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT role, content FROM messages "
                "WHERE thread_id = ? AND source IN ('user', 'system') "
                "ORDER BY id DESC LIMIT ?",
                (thread_id, limit),
            ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def clear(self, thread_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE thread_id = ?", (thread_id,))

    def get_all(self, thread_id: str) -> list[dict[str, str]]:
        """Return ALL messages for a thread (for debugging/auditing)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT role, content, source FROM messages "
                "WHERE thread_id = ? ORDER BY id",
                (thread_id,),
            ).fetchall()
        return [{"role": r["role"], "content": r["content"], "source": r["source"]} for r in rows]