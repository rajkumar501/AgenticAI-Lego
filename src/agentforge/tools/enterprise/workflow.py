"""Workflow automation tools - task management, webhooks, notifications."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx

from agentforge.tools.registry import tool


@tool(name="send_webhook", category="enterprise", requires_confirmation=True, timeout=15)
async def send_webhook(
    url: str,
    payload: str,
    headers: str = "",
    method: str = "POST",
) -> str:
    """Send a webhook notification.

    Args:
        url: Webhook URL
        payload: JSON payload
        headers: JSON headers string
        method: HTTP method (POST, PUT)
    """
    parsed_headers = json.loads(headers) if headers else {}
    parsed_headers.setdefault("Content-Type", "application/json")

    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.request(
            method=method,
            url=url,
            headers=parsed_headers,
            content=payload,
        )
    return f"Status: {response.status_code}\nBody: {response.text[:1000]}"


@tool(name="send_slack_message", category="enterprise", requires_confirmation=True, timeout=15)
async def send_slack_message(
    webhook_url: str,
    message: str,
    channel: str = "",
    username: str = "AgentForge",
) -> str:
    """Send a message to Slack via webhook.

    Args:
        webhook_url: Slack incoming webhook URL
        message: Message text (supports Slack markdown)
        channel: Override channel
        username: Bot username
    """
    payload = {"text": message, "username": username}
    if channel:
        payload["channel"] = channel

    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(webhook_url, json=payload)

    if response.status_code == 200:
        return "Slack message sent successfully"
    return f"Failed to send Slack message: {response.status_code} {response.text}"


@tool(name="send_teams_message", category="enterprise", requires_confirmation=True, timeout=15)
async def send_teams_message(
    webhook_url: str,
    title: str,
    message: str,
    color: str = "0076D7",
) -> str:
    """Send a message to Microsoft Teams via webhook.

    Args:
        webhook_url: Teams incoming webhook URL
        title: Message card title
        message: Message text
        color: Theme color (hex without #)
    """
    payload = {
        "@type": "MessageCard",
        "@context": "http://schema.org/extensions",
        "themeColor": color,
        "summary": title,
        "sections": [
            {
                "activityTitle": title,
                "text": message,
                "facts": [
                    {"name": "Source", "value": "AgentForge"},
                    {"name": "Time", "value": datetime.now(timezone.utc).isoformat()},
                ],
            }
        ],
    }

    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(webhook_url, json=payload)

    if response.status_code == 200:
        return "Teams message sent successfully"
    return f"Failed to send Teams message: {response.status_code} {response.text}"


@tool(name="create_task_checklist", category="enterprise")
async def create_task_checklist(
    tasks: str,
    output_path: str = "",
) -> str:
    """Create a structured task checklist from a description.

    Args:
        tasks: JSON array of task objects with 'title', 'assignee', 'priority', 'due_date' fields
        output_path: Optional path to save checklist as JSON
    """
    task_list = json.loads(tasks)

    lines = ["# Task Checklist", f"Generated: {datetime.now(timezone.utc).isoformat()}", ""]
    for i, task in enumerate(task_list, 1):
        status = "[ ]"
        title = task.get("title", "Untitled")
        assignee = task.get("assignee", "Unassigned")
        priority = task.get("priority", "medium")
        due = task.get("due_date", "TBD")
        lines.append(f"{i}. {status} **{title}** (P:{priority}) - @{assignee} - Due: {due}")

    checklist = "\n".join(lines)

    if output_path:
        from pathlib import Path
        out = Path(output_path).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(task_list, indent=2))
        return f"{checklist}\n\nSaved to: {out}"

    return checklist
