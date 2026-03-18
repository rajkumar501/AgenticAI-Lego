"""Azure authentication and credential management."""

from __future__ import annotations

import asyncio

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


async def _az(*args: str) -> str:
    """Execute an Azure CLI command."""
    proc = await asyncio.create_subprocess_exec(
        "az", *args, "--output", "json",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"az {' '.join(args)} failed: {stderr.decode()}")
    return stdout.decode().strip()


async def _az_table(*args: str) -> str:
    """Execute an Azure CLI command with table output."""
    proc = await asyncio.create_subprocess_exec(
        "az", *args, "--output", "table",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"az {' '.join(args)} failed: {stderr.decode()}")
    return stdout.decode().strip()


@tool(name="az_login_status", category="azure")
async def az_login_status() -> str:
    """Check current Azure login status and active subscription."""
    return await _az("account", "show")


@tool(name="az_subscription_list", category="azure")
async def az_subscription_list() -> str:
    """List all available Azure subscriptions."""
    return await _az_table("account", "list")


@tool(name="az_subscription_set", category="azure", requires_confirmation=True)
async def az_subscription_set(subscription: str) -> str:
    """Switch to a different Azure subscription.

    Args:
        subscription: Subscription name or ID
    """
    return await _az("account", "set", "--subscription", subscription)
