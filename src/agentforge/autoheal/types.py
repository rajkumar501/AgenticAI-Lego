"""Auto-heal data models."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class AlertSeverity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Alert(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    source: str  # "k8s", "azure-monitor", "http-probe", "log-watcher"
    severity: AlertSeverity
    title: str
    details: dict[str, Any] = Field(default_factory=dict)
    resource: str = ""
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    acknowledged: bool = False


class IncidentStatus(StrEnum):
    DETECTED = "detected"
    DIAGNOSING = "diagnosing"
    REMEDIATING = "remediating"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    FAILED = "failed"


class Incident(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    alerts: list[Alert] = Field(default_factory=list)
    status: IncidentStatus = IncidentStatus.DETECTED
    severity: AlertSeverity = AlertSeverity.MEDIUM
    title: str = ""
    assigned_agent: str | None = None
    diagnosis: str = ""
    remediation_log: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: datetime | None = None
    postmortem: str = ""

    def add_log(self, message: str) -> None:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self.remediation_log.append(f"[{ts}] {message}")


class PlaybookStep(BaseModel):
    action: str  # tool name or "agent_decide"
    arguments: dict[str, Any] = Field(default_factory=dict)
    timeout: int = 60
    on_failure: str = "continue"  # "continue", "abort", "escalate"
    description: str = ""


class Playbook(BaseModel):
    name: str
    description: str
    trigger: dict[str, Any] = Field(default_factory=dict)
    steps: list[PlaybookStep] = Field(default_factory=list)
    max_retries: int = 2
    cooldown_minutes: int = 5
    escalation_policy: str = "notify"  # "notify", "page", "halt"


class RemediationResult(BaseModel):
    incident_id: str
    success: bool
    actions_taken: list[str] = Field(default_factory=list)
    duration_ms: float = 0
    agent_name: str = ""
    summary: str = ""
