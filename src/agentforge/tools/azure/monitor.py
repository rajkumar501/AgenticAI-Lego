"""Azure Monitor tools - metrics, alerts, Log Analytics."""

from __future__ import annotations

from agentforge.tools.azure.auth import _az, _az_table
from agentforge.tools.registry import tool


@tool(name="az_monitor_metrics", category="azure")
async def az_monitor_metrics(
    resource: str,
    metric: str,
    interval: str = "PT1H",
    aggregation: str = "Average",
    start_time: str = "",
    end_time: str = "",
) -> str:
    """Get Azure Monitor metrics for a resource.

    Args:
        resource: Full resource ID
        metric: Metric name (e.g. 'Percentage CPU', 'NetworkIn')
        interval: Time grain (PT1M, PT5M, PT1H, PT1D)
        aggregation: Aggregation type (Average, Total, Maximum, Minimum, Count)
        start_time: Start time (ISO 8601)
        end_time: End time (ISO 8601)
    """
    args = [
        "monitor", "metrics", "list",
        "--resource", resource,
        "--metric", metric,
        "--interval", interval,
        "--aggregation", aggregation,
    ]
    if start_time:
        args.extend(["--start-time", start_time])
    if end_time:
        args.extend(["--end-time", end_time])
    return await _az(*args)


@tool(name="az_monitor_alert_list", category="azure")
async def az_monitor_alert_list(resource_group: str = "") -> str:
    """List Azure Monitor alert rules.

    Args:
        resource_group: Filter by resource group
    """
    args = ["monitor", "metrics", "alert", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)


@tool(name="az_monitor_alert_create", category="azure", requires_confirmation=True)
async def az_monitor_alert_create(
    name: str,
    resource_group: str,
    scopes: str,
    condition: str,
    description: str = "",
    severity: int = 2,
) -> str:
    """Create an Azure Monitor metric alert rule.

    Args:
        name: Alert rule name
        resource_group: Resource group name
        scopes: Resource ID(s) to monitor
        condition: Alert condition (e.g. 'avg Percentage CPU > 80')
        description: Alert description
        severity: Alert severity (0-4, 0=Critical)
    """
    args = [
        "monitor", "metrics", "alert", "create",
        "--name", name,
        "--resource-group", resource_group,
        "--scopes", scopes,
        "--condition", condition,
        "--severity", str(severity),
    ]
    if description:
        args.extend(["--description", description])
    return await _az(*args)


@tool(name="az_log_analytics_query", category="azure", timeout=60)
async def az_log_analytics_query(
    workspace: str,
    query: str,
    timespan: str = "PT1H",
) -> str:
    """Run a Kusto query against Azure Log Analytics.

    Args:
        workspace: Log Analytics workspace ID
        query: KQL (Kusto Query Language) query
        timespan: Time range (ISO 8601 duration, e.g. PT1H, P1D, P7D)
    """
    return await _az(
        "monitor", "log-analytics", "query",
        "--workspace", workspace,
        "--analytics-query", query,
        "--timespan", timespan,
    )


@tool(name="az_monitor_activity_log", category="azure")
async def az_monitor_activity_log(
    resource_group: str = "",
    start_time: str = "",
    caller: str = "",
    status: str = "",
    max_events: int = 25,
) -> str:
    """View Azure Activity Log events.

    Args:
        resource_group: Filter by resource group
        start_time: Start time (ISO 8601)
        caller: Filter by caller email
        status: Filter by status (Succeeded, Failed, Started)
        max_events: Maximum events to return
    """
    args = ["monitor", "activity-log", "list", "--max-events", str(max_events)]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    if start_time:
        args.extend(["--start-time", start_time])
    if caller:
        args.extend(["--caller", caller])
    if status:
        args.extend(["--status", status])
    return await _az_table(*args)
