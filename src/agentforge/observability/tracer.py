"""Distributed tracing for agent executions - the LangSmith killer.

Every agent run, tool call, and LLM invocation is captured as a Span
within a Trace. This gives full observability into what agents are doing,
how long each step takes, token usage, costs, and success rates.

Unlike LangSmith: runs 100% locally, no cloud dependency, SQLite-backed.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import aiosqlite
from pydantic import BaseModel, Field


class Span(BaseModel):
    """A single operation within a trace (LLM call, tool execution, etc.)."""

    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    trace_id: str
    parent_id: str | None = None
    name: str  # "llm.chat", "tool.docker_ps", "agent.step"
    kind: str = "internal"  # "llm", "tool", "agent", "chain", "retrieval"
    status: str = "ok"  # "ok", "error"
    start_time: float = 0
    end_time: float = 0
    duration_ms: float = 0

    # LLM-specific
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    # Tool-specific
    tool_name: str = ""
    tool_args: dict[str, Any] = Field(default_factory=dict)
    tool_output: str = ""

    # General
    input: str = ""
    output: str = ""
    error: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class Trace(BaseModel):
    """A complete agent execution trace."""

    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    name: str = ""  # "chat", "auto-heal", "task:deploy-staging"
    agent_name: str = ""
    user_input: str = ""
    final_output: str = ""
    status: str = "running"  # "running", "completed", "failed"
    start_time: float = Field(default_factory=time.time)
    end_time: float = 0
    duration_ms: float = 0
    total_tokens: int = 0
    total_tool_calls: int = 0
    total_llm_calls: int = 0
    spans: list[Span] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    feedback_score: float | None = None  # User rating 1-5
    feedback_comment: str = ""

    def add_span(self, span: Span) -> None:
        span.trace_id = self.id
        self.spans.append(span)
        if span.kind == "llm":
            self.total_llm_calls += 1
            self.total_tokens += span.total_tokens
        elif span.kind == "tool":
            self.total_tool_calls += 1

    def finish(self, output: str = "", status: str = "completed") -> None:
        self.end_time = time.time()
        self.duration_ms = (self.end_time - self.start_time) * 1000
        self.final_output = output
        self.status = status


class Tracer:
    """Collects and stores traces. Attach to an Agent for full observability.

    Usage:
        tracer = Tracer()
        trace = tracer.start_trace("chat", agent_name="sre-agent")

        # During agent execution, add spans:
        span = tracer.start_span(trace.id, "tool.docker_ps", kind="tool")
        span.tool_output = "..."
        tracer.end_span(span)

        tracer.end_trace(trace, output="Done")

        # Query later:
        traces = await tracer.list_traces(limit=50)
        stats = await tracer.get_stats()
    """

    def __init__(self, db_path: str | Path = "~/.agentforge/traces.db") -> None:
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._active_traces: dict[str, Trace] = {}
        self._initialized = False

    async def _ensure_db(self) -> None:
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS traces (
                    id TEXT PRIMARY KEY,
                    data TEXT NOT NULL,
                    agent_name TEXT,
                    status TEXT,
                    duration_ms REAL,
                    total_tokens INTEGER,
                    created_at REAL DEFAULT (unixepoch('now'))
                )
            """)
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_traces_agent ON traces(agent_name)
            """)
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_traces_created ON traces(created_at DESC)
            """)
            await db.commit()
        self._initialized = True

    def start_trace(
        self, name: str, agent_name: str = "", user_input: str = "", tags: list[str] | None = None
    ) -> Trace:
        trace = Trace(name=name, agent_name=agent_name, user_input=user_input, tags=tags or [])
        self._active_traces[trace.id] = trace
        return trace

    def start_span(
        self,
        trace_id: str,
        name: str,
        kind: str = "internal",
        parent_id: str | None = None,
    ) -> Span:
        span = Span(trace_id=trace_id, name=name, kind=kind, parent_id=parent_id, start_time=time.time())
        return span

    def end_span(self, span: Span) -> None:
        span.end_time = time.time()
        span.duration_ms = (span.end_time - span.start_time) * 1000
        trace = self._active_traces.get(span.trace_id)
        if trace:
            trace.add_span(span)

    async def end_trace(self, trace: Trace, output: str = "", status: str = "completed") -> None:
        trace.finish(output, status)
        if trace.id in self._active_traces:
            del self._active_traces[trace.id]
        await self._persist_trace(trace)

    async def _persist_trace(self, trace: Trace) -> None:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO traces (id, data, agent_name, status, duration_ms, total_tokens) VALUES (?, ?, ?, ?, ?, ?)",
                (trace.id, trace.model_dump_json(), trace.agent_name, trace.status, trace.duration_ms, trace.total_tokens),
            )
            await db.commit()

    async def list_traces(
        self,
        limit: int = 50,
        agent_name: str | None = None,
        status: str | None = None,
    ) -> list[Trace]:
        await self._ensure_db()
        query = "SELECT data FROM traces WHERE 1=1"
        params: list[Any] = []
        if agent_name:
            query += " AND agent_name = ?"
            params.append(agent_name)
        if status:
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()

        return [Trace.model_validate_json(row[0]) for row in rows]

    async def get_trace(self, trace_id: str) -> Trace | None:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT data FROM traces WHERE id = ?", (trace_id,))
            row = await cursor.fetchone()
        return Trace.model_validate_json(row[0]) if row else None

    async def add_feedback(self, trace_id: str, score: float, comment: str = "") -> None:
        """Add user feedback to a trace (for evaluation)."""
        trace = await self.get_trace(trace_id)
        if trace:
            trace.feedback_score = score
            trace.feedback_comment = comment
            await self._persist_trace(trace)

    async def get_stats(self, agent_name: str | None = None) -> dict[str, Any]:
        """Get aggregate statistics — the dashboard data."""
        await self._ensure_db()
        where = "WHERE agent_name = ?" if agent_name else ""
        params = [agent_name] if agent_name else []

        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                f"SELECT COUNT(*), AVG(duration_ms), SUM(total_tokens), "
                f"SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END), "
                f"SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) "
                f"FROM traces {where}",
                params,
            )
            row = await cursor.fetchone()

        total, avg_dur, total_tok, completed, failed = row or (0, 0, 0, 0, 0)
        return {
            "total_traces": total or 0,
            "avg_duration_ms": round(avg_dur or 0, 1),
            "total_tokens": total_tok or 0,
            "completed": completed or 0,
            "failed": failed or 0,
            "success_rate": round((completed / total * 100) if total else 0, 1),
        }

    async def get_token_usage_by_agent(self) -> list[dict[str, Any]]:
        """Token usage breakdown by agent — for cost tracking."""
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT agent_name, COUNT(*), SUM(total_tokens), AVG(duration_ms) "
                "FROM traces GROUP BY agent_name ORDER BY SUM(total_tokens) DESC"
            )
            rows = await cursor.fetchall()

        return [
            {"agent": r[0], "runs": r[1], "total_tokens": r[2], "avg_duration_ms": round(r[3], 1)}
            for r in rows
        ]
