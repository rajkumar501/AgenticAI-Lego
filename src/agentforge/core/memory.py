"""Memory system - conversation history, summaries, and persistent storage."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path

import aiosqlite

from agentforge.core.types import Message


class Memory(ABC):
    """Abstract memory interface."""

    @abstractmethod
    async def add(self, message: Message) -> None: ...

    @abstractmethod
    async def get_messages(self, max_messages: int | None = None) -> list[Message]: ...

    @abstractmethod
    async def clear(self) -> None: ...

    @abstractmethod
    async def size(self) -> int: ...


class BufferMemory(Memory):
    """Simple sliding-window memory that keeps the last N messages."""

    def __init__(self, max_messages: int = 50) -> None:
        self.max_messages = max_messages
        self._messages: list[Message] = []

    async def add(self, message: Message) -> None:
        self._messages.append(message)
        if len(self._messages) > self.max_messages:
            self._messages = self._messages[-self.max_messages :]

    async def get_messages(self, max_messages: int | None = None) -> list[Message]:
        limit = max_messages or self.max_messages
        return self._messages[-limit:]

    async def clear(self) -> None:
        self._messages.clear()

    async def size(self) -> int:
        return len(self._messages)


class PersistentMemory(Memory):
    """SQLite-backed memory that persists across sessions."""

    def __init__(self, db_path: str | Path = "~/.agentforge/memory.db") -> None:
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialized = False

    async def _ensure_db(self) -> None:
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tool_calls TEXT,
                    tool_result TEXT,
                    timestamp TEXT NOT NULL,
                    created_at REAL DEFAULT (unixepoch('now'))
                )
            """)
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_session
                ON messages(session_id, created_at)
            """)
            await db.commit()
        self._initialized = True

    async def add(self, message: Message, session_id: str = "default") -> None:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO messages (session_id, role, content, tool_calls, tool_result, timestamp)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    session_id,
                    message.role.value,
                    message.content,
                    json.dumps([tc.model_dump() for tc in message.tool_calls]) if message.tool_calls else None,
                    message.tool_result.model_dump_json() if message.tool_result else None,
                    message.timestamp.isoformat(),
                ),
            )
            await db.commit()

    async def get_messages(
        self, max_messages: int | None = None, session_id: str = "default"
    ) -> list[Message]:
        await self._ensure_db()
        limit = max_messages or 100
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT role, content, tool_calls, tool_result, timestamp
                   FROM messages WHERE session_id = ?
                   ORDER BY created_at DESC LIMIT ?""",
                (session_id, limit),
            )
            rows = await cursor.fetchall()

        messages = []
        for row in reversed(rows):
            msg = Message(
                role=row["role"],
                content=row["content"],
            )
            if row["tool_calls"]:
                from agentforge.core.types import ToolCall
                msg.tool_calls = [ToolCall(**tc) for tc in json.loads(row["tool_calls"])]
            if row["tool_result"]:
                from agentforge.core.types import ToolResult
                msg.tool_result = ToolResult.model_validate_json(row["tool_result"])
            messages.append(msg)
        return messages

    async def clear(self, session_id: str = "default") -> None:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            await db.commit()

    async def size(self, session_id: str = "default") -> int:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM messages WHERE session_id = ?", (session_id,)
            )
            row = await cursor.fetchone()
            return row[0] if row else 0
