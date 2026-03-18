"""Metrics collector for dashboard analytics."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class AgentMetric(BaseModel):
    agent_name: str
    tasks_completed: int = 0
    tasks_failed: int = 0
    total_duration_ms: float = 0
    total_tokens: int = 0
    total_tool_calls: int = 0
    last_active: datetime | None = None

    @property
    def success_rate(self) -> float:
        total = self.tasks_completed + self.tasks_failed
        return (self.tasks_completed / total * 100) if total else 0

    @property
    def avg_duration_ms(self) -> float:
        total = self.tasks_completed + self.tasks_failed
        return (self.total_duration_ms / total) if total else 0


class MetricsCollector:
    """In-memory metrics aggregator with periodic flush to observability."""

    def __init__(self) -> None:
        self._metrics: dict[str, AgentMetric] = {}

    def record(
        self,
        agent_name: str,
        success: bool,
        duration_ms: float = 0,
        tokens: int = 0,
        tool_calls: int = 0,
    ) -> None:
        if agent_name not in self._metrics:
            self._metrics[agent_name] = AgentMetric(agent_name=agent_name)

        m = self._metrics[agent_name]
        if success:
            m.tasks_completed += 1
        else:
            m.tasks_failed += 1
        m.total_duration_ms += duration_ms
        m.total_tokens += tokens
        m.total_tool_calls += tool_calls
        m.last_active = datetime.now(timezone.utc)

    def get_agent_metrics(self, agent_name: str) -> AgentMetric | None:
        return self._metrics.get(agent_name)

    def get_all_metrics(self) -> list[AgentMetric]:
        return list(self._metrics.values())

    def get_dashboard_data(self) -> dict[str, Any]:
        """Aggregate data for the enterprise dashboard."""
        metrics = self.get_all_metrics()
        return {
            "total_agents_active": len(metrics),
            "total_tasks": sum(m.tasks_completed + m.tasks_failed for m in metrics),
            "total_completed": sum(m.tasks_completed for m in metrics),
            "total_failed": sum(m.tasks_failed for m in metrics),
            "total_tokens": sum(m.total_tokens for m in metrics),
            "overall_success_rate": round(
                sum(m.tasks_completed for m in metrics)
                / max(sum(m.tasks_completed + m.tasks_failed for m in metrics), 1)
                * 100,
                1,
            ),
            "agents": [m.model_dump() for m in metrics],
        }
