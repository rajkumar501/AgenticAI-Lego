"""Enterprise audit trail - every agent action logged."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import aiosqlite
from pydantic import BaseModel, Field


class AuditEntry(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:16])
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    agent_name: str = ""
    user: str = "system"
    action: str  # "agent.deployed", "tool.executed", "project.created", etc.
    resource: str = ""
    details: dict[str, Any] = Field(default_factory=dict)
    outcome: str = "success"  # "success", "failure", "denied"
    duration_ms: float = 0


class AuditLog:
    """SQLite-backed audit trail for all agent actions."""

    def __init__(self, db_path: str | Path = "~/.agentforge/audit.db") -> None:
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialized = False

    async def _ensure_db(self) -> None:
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS audit_log (
                    id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    agent_name TEXT,
                    user TEXT,
                    action TEXT NOT NULL,
                    resource TEXT,
                    details TEXT,
                    outcome TEXT,
                    duration_ms REAL
                )
            """)
            await db.execute("CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_log(timestamp DESC)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_audit_agent ON audit_log(agent_name)")
            await db.commit()
        self._initialized = True

    async def log(self, entry: AuditEntry) -> None:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO audit_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    entry.id, entry.timestamp.isoformat(), entry.agent_name,
                    entry.user, entry.action, entry.resource,
                    json.dumps(entry.details), entry.outcome, entry.duration_ms,
                ),
            )
            await db.commit()

    async def query(
        self,
        agent_name: str | None = None,
        action: str | None = None,
        limit: int = 100,
    ) -> list[AuditEntry]:
        await self._ensure_db()
        query = "SELECT * FROM audit_log WHERE 1=1"
        params: list[Any] = []
        if agent_name:
            query += " AND agent_name = ?"
            params.append(agent_name)
        if action:
            query += " AND action LIKE ?"
            params.append(f"%{action}%")
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()

        entries = []
        for row in rows:
            entries.append(AuditEntry(
                id=row["id"],
                timestamp=row["timestamp"],
                agent_name=row["agent_name"] or "",
                user=row["user"] or "system",
                action=row["action"],
                resource=row["resource"] or "",
                details=json.loads(row["details"]) if row["details"] else {},
                outcome=row["outcome"] or "success",
                duration_ms=row["duration_ms"] or 0,
            ))
        return entries

    async def count(self, agent_name: str | None = None) -> int:
        await self._ensure_db()
        if agent_name:
            query = "SELECT COUNT(*) FROM audit_log WHERE agent_name = ?"
            params = [agent_name]
        else:
            query = "SELECT COUNT(*) FROM audit_log"
            params = []
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(query, params)
            row = await cursor.fetchone()
        return row[0] if row else 0
