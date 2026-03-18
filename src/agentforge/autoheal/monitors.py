"""Monitor adapters - pluggable health check sources."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Any

from agentforge.autoheal.types import Alert, AlertSeverity


class BaseMonitor(ABC):
    """Base class for all monitors."""

    name: str = "base"
    poll_interval: int = 30  # seconds
    enabled: bool = True

    @abstractmethod
    async def check(self) -> list[Alert]:
        """Run the health check and return any alerts."""
        ...


class HttpEndpointMonitor(BaseMonitor):
    """Monitor HTTP endpoints for availability and latency."""

    name = "http-endpoint"

    def __init__(
        self,
        endpoints: list[dict[str, Any]],
        timeout: int = 10,
        latency_threshold_ms: int = 5000,
    ) -> None:
        self.endpoints = endpoints  # [{"url": "...", "name": "...", "expected_status": 200}]
        self.timeout = timeout
        self.latency_threshold_ms = latency_threshold_ms

    async def check(self) -> list[Alert]:
        import httpx
        import time

        alerts = []
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for ep in self.endpoints:
                url = ep["url"]
                name = ep.get("name", url)
                expected = ep.get("expected_status", 200)
                try:
                    start = time.perf_counter()
                    resp = await client.get(url)
                    latency_ms = (time.perf_counter() - start) * 1000

                    if resp.status_code != expected:
                        alerts.append(Alert(
                            source=self.name,
                            severity=AlertSeverity.HIGH,
                            title=f"{name} returned {resp.status_code} (expected {expected})",
                            resource=url,
                            details={"status_code": resp.status_code, "latency_ms": latency_ms},
                        ))
                    elif latency_ms > self.latency_threshold_ms:
                        alerts.append(Alert(
                            source=self.name,
                            severity=AlertSeverity.MEDIUM,
                            title=f"{name} high latency: {latency_ms:.0f}ms",
                            resource=url,
                            details={"latency_ms": latency_ms},
                        ))
                except Exception as e:
                    alerts.append(Alert(
                        source=self.name,
                        severity=AlertSeverity.CRITICAL,
                        title=f"{name} is unreachable: {type(e).__name__}",
                        resource=url,
                        details={"error": str(e)},
                    ))
        return alerts


class KubernetesPodMonitor(BaseMonitor):
    """Monitor Kubernetes pods for crashes, restarts, and pending states."""

    name = "k8s-pod-health"

    def __init__(self, namespace: str = "", context: str = "") -> None:
        self.namespace = namespace
        self.context = context

    async def check(self) -> list[Alert]:
        alerts = []
        args = ["kubectl", "get", "pods", "-o", "json"]
        if self.namespace:
            args.extend(["-n", self.namespace])
        else:
            args.append("-A")

        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            return alerts

        import json
        try:
            data = json.loads(stdout.decode())
        except json.JSONDecodeError:
            return alerts

        for pod in data.get("items", []):
            name = pod["metadata"]["name"]
            ns = pod["metadata"].get("namespace", "default")
            status = pod.get("status", {})
            phase = status.get("phase", "Unknown")

            # Check for CrashLoopBackOff
            for cs in status.get("containerStatuses", []):
                restart_count = cs.get("restartCount", 0)
                waiting = cs.get("state", {}).get("waiting", {})
                reason = waiting.get("reason", "")

                if reason == "CrashLoopBackOff":
                    alerts.append(Alert(
                        source=self.name,
                        severity=AlertSeverity.CRITICAL,
                        title=f"Pod {name} in CrashLoopBackOff ({restart_count} restarts)",
                        resource=f"{ns}/{name}",
                        details={"namespace": ns, "restarts": restart_count, "reason": reason},
                    ))
                elif reason == "OOMKilled":
                    alerts.append(Alert(
                        source=self.name,
                        severity=AlertSeverity.HIGH,
                        title=f"Pod {name} OOMKilled",
                        resource=f"{ns}/{name}",
                        details={"namespace": ns, "restarts": restart_count},
                    ))
                elif restart_count > 5:
                    alerts.append(Alert(
                        source=self.name,
                        severity=AlertSeverity.MEDIUM,
                        title=f"Pod {name} has {restart_count} restarts",
                        resource=f"{ns}/{name}",
                        details={"namespace": ns, "restarts": restart_count},
                    ))

            # Check for stuck pending
            if phase == "Pending":
                alerts.append(Alert(
                    source=self.name,
                    severity=AlertSeverity.MEDIUM,
                    title=f"Pod {name} stuck in Pending state",
                    resource=f"{ns}/{name}",
                    details={"namespace": ns, "phase": phase},
                ))

        return alerts


class LogErrorRateMonitor(BaseMonitor):
    """Monitor log files for error rate spikes."""

    name = "log-error-rate"

    def __init__(
        self,
        log_path: str,
        error_threshold: int = 10,
        window_lines: int = 100,
    ) -> None:
        self.log_path = log_path
        self.error_threshold = error_threshold
        self.window_lines = window_lines

    async def check(self) -> list[Alert]:
        import re
        from pathlib import Path

        alerts = []
        path = Path(self.log_path)
        if not path.exists():
            return alerts

        lines = path.read_text(errors="replace").split("\n")[-self.window_lines:]
        error_pattern = re.compile(r"(?i)\b(error|exception|fatal|panic)\b")
        error_count = sum(1 for line in lines if error_pattern.search(line))

        if error_count >= self.error_threshold:
            severity = AlertSeverity.CRITICAL if error_count > self.error_threshold * 3 else AlertSeverity.HIGH
            alerts.append(Alert(
                source=self.name,
                severity=severity,
                title=f"Error rate spike: {error_count} errors in last {self.window_lines} lines",
                resource=self.log_path,
                details={"error_count": error_count, "window": self.window_lines},
            ))

        return alerts
