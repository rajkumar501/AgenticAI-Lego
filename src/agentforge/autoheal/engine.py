"""Auto-Heal Engine - the core monitoring and remediation loop."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Callable

import structlog

from agentforge.agents.factory import create_agent_from_manifest
from agentforge.agents.registry import AgentRegistry
from agentforge.autoheal.monitors import BaseMonitor
from agentforge.autoheal.types import (
    Alert,
    AlertSeverity,
    Incident,
    IncidentStatus,
    RemediationResult,
)

logger = structlog.get_logger()


class AutoHealEngine:
    """Continuous monitoring → detect → diagnose → auto-remediate → notify."""

    def __init__(
        self,
        monitors: list[BaseMonitor],
        agent_registry: AgentRegistry,
        poll_interval: int = 30,
        notification_fn: Callable[[Incident, str], Any] | None = None,
    ) -> None:
        self.monitors = monitors
        self.registry = agent_registry
        self.poll_interval = poll_interval
        self.notification_fn = notification_fn

        self._running = False
        self._task: asyncio.Task | None = None
        self.incidents: list[Incident] = []
        self.resolved_incidents: list[Incident] = []
        self._cooldowns: dict[str, float] = {}  # resource -> last_remediation_time

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self) -> None:
        """Start the auto-heal background loop."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop())
        logger.info("autoheal_started", monitors=len(self.monitors))

    async def stop(self) -> None:
        """Stop the auto-heal loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("autoheal_stopped")

    async def _loop(self) -> None:
        """Main loop: poll → correlate → dispatch."""
        while self._running:
            try:
                alerts = await self._poll_monitors()
                if alerts:
                    incidents = self._correlate_alerts(alerts)
                    for incident in incidents:
                        if self._is_in_cooldown(incident):
                            logger.debug("incident_in_cooldown", title=incident.title)
                            continue
                        self.incidents.append(incident)
                        asyncio.create_task(self._handle_incident(incident))
            except Exception as e:
                logger.error("autoheal_loop_error", error=str(e))

            await asyncio.sleep(self.poll_interval)

    async def _poll_monitors(self) -> list[Alert]:
        """Poll all monitors concurrently."""
        tasks = [m.check() for m in self.monitors if m.enabled]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        alerts = []
        for result in results:
            if isinstance(result, list):
                alerts.extend(result)
            elif isinstance(result, Exception):
                logger.warning("monitor_failed", error=str(result))
        return alerts

    def _correlate_alerts(self, alerts: list[Alert]) -> list[Incident]:
        """Group related alerts into incidents."""
        # Simple correlation: group by resource
        by_resource: dict[str, list[Alert]] = {}
        for alert in alerts:
            key = alert.resource or alert.title
            by_resource.setdefault(key, []).append(alert)

        incidents = []
        for resource, resource_alerts in by_resource.items():
            # Determine severity (highest of grouped alerts)
            severities = [a.severity for a in resource_alerts]
            max_severity = min(severities, key=lambda s: list(AlertSeverity).index(s))

            incident = Incident(
                alerts=resource_alerts,
                severity=max_severity,
                title=resource_alerts[0].title,
            )
            incidents.append(incident)

        return incidents

    def _is_in_cooldown(self, incident: Incident) -> bool:
        """Prevent remediation loops."""
        resource = incident.alerts[0].resource if incident.alerts else ""
        if resource in self._cooldowns:
            elapsed = time.time() - self._cooldowns[resource]
            if elapsed < 300:  # 5 minute cooldown
                return True
        return False

    async def _handle_incident(self, incident: Incident) -> None:
        """Full incident lifecycle: diagnose → remediate → verify."""
        start = time.perf_counter()
        incident.status = IncidentStatus.DIAGNOSING
        incident.add_log(f"Incident detected: {incident.title}")

        try:
            # Find the right agent (SRE or Resolver)
            agent_manifest = self.registry.get_agent("sre-agent")
            if not agent_manifest:
                agent_manifest = self.registry.get_agent("resolver-agent")
            if not agent_manifest:
                incident.status = IncidentStatus.ESCALATED
                incident.add_log("No suitable agent found. Escalating.")
                await self._notify(incident, "No agent available for auto-heal")
                return

            incident.assigned_agent = agent_manifest.name
            incident.add_log(f"Assigned to {agent_manifest.display_name}")

            # Create agent instance
            agent = await create_agent_from_manifest(agent_manifest)

            # Build the incident prompt
            alert_details = "\n".join(
                f"- [{a.severity.upper()}] {a.title} (resource: {a.resource})"
                for a in incident.alerts
            )
            prompt = (
                f"INCIDENT ALERT - AUTO-HEAL\n"
                f"Severity: {incident.severity.upper()}\n"
                f"Title: {incident.title}\n\n"
                f"Alerts:\n{alert_details}\n\n"
                f"Please diagnose this issue and apply a safe remediation. "
                f"After fixing, verify the fix worked."
            )

            incident.status = IncidentStatus.REMEDIATING
            incident.add_log("Agent is diagnosing and remediating...")

            response = await agent.run(prompt)

            duration = (time.perf_counter() - start) * 1000
            incident.diagnosis = response.answer
            incident.status = IncidentStatus.RESOLVED
            incident.resolved_at = datetime.now(timezone.utc)
            incident.add_log(f"Resolved in {duration:.0f}ms")

            # Set cooldown
            resource = incident.alerts[0].resource if incident.alerts else ""
            self._cooldowns[resource] = time.time()

            # Move to resolved
            if incident in self.incidents:
                self.incidents.remove(incident)
            self.resolved_incidents.append(incident)

            await self._notify(incident, f"Auto-healed: {incident.title}")
            logger.info("incident_resolved", title=incident.title, duration_ms=duration)

        except Exception as e:
            incident.status = IncidentStatus.FAILED
            incident.add_log(f"Auto-heal failed: {e}")
            await self._notify(incident, f"Auto-heal failed for: {incident.title}")
            logger.error("incident_failed", title=incident.title, error=str(e))

    async def _notify(self, incident: Incident, message: str) -> None:
        """Send notification about incident status."""
        if self.notification_fn:
            try:
                await self.notification_fn(incident, message)
            except Exception as e:
                logger.warning("notification_failed", error=str(e))

    def get_status(self) -> dict[str, Any]:
        """Get engine status for dashboard."""
        return {
            "running": self._running,
            "monitors": [{"name": m.name, "enabled": m.enabled} for m in self.monitors],
            "active_incidents": len(self.incidents),
            "resolved_incidents": len(self.resolved_incidents),
            "incidents": [i.model_dump() for i in self.incidents[-20:]],
            "recent_resolved": [i.model_dump() for i in self.resolved_incidents[-20:]],
        }
