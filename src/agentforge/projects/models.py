"""Project management data models."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class ProjectStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class TaskStatus(StrEnum):
    PENDING = "pending"
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentAssignment(BaseModel):
    agent_name: str
    role: str = "primary"  # "primary", "support", "monitor"
    assigned_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    config_overrides: dict[str, Any] = Field(default_factory=dict)
    status: str = "active"


class AgentTask(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    project_id: str
    title: str
    description: str
    assigned_agent: str
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 2  # 1=critical, 5=low
    result: str = ""
    error: str = ""
    steps_taken: int = 0
    duration_ms: float = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    completed_at: datetime | None = None


class Project(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    name: str
    description: str
    owner: str = "admin"
    status: ProjectStatus = ProjectStatus.ACTIVE
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    agents: list[AgentAssignment] = Field(default_factory=list)
    tasks: list[AgentTask] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)

    @property
    def pending_tasks(self) -> int:
        return sum(1 for t in self.tasks if t.status in (TaskStatus.PENDING, TaskStatus.QUEUED))

    @property
    def completed_tasks(self) -> int:
        return sum(1 for t in self.tasks if t.status == TaskStatus.COMPLETED)

    @property
    def active_agents(self) -> int:
        return sum(1 for a in self.agents if a.status == "active")


class StatusReport(BaseModel):
    project_id: str
    project_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    agents_assigned: int
    tasks_total: int
    tasks_completed: int
    tasks_pending: int
    tasks_failed: int
    summary: str = ""
