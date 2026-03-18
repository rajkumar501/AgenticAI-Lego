"""Ansible automation tools."""

from __future__ import annotations

import asyncio

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


@tool(name="ansible_playbook", category="devops", requires_confirmation=True, timeout=300)
async def ansible_playbook(
    playbook: str,
    inventory: str = "",
    limit: str = "",
    tags: str = "",
    extra_vars: str = "",
    check: bool = False,
) -> str:
    """Run an Ansible playbook.

    Args:
        playbook: Path to the playbook file
        inventory: Path to inventory file or comma-separated host list
        limit: Limit to specific hosts or groups
        tags: Only run plays and tasks tagged with these
        extra_vars: Extra variables as JSON string
        check: Dry run mode (don't make changes)
    """
    args = ["ansible-playbook", playbook, "--no-color"]
    if inventory:
        args.extend(["-i", inventory])
    if limit:
        args.extend(["--limit", limit])
    if tags:
        args.extend(["--tags", tags])
    if extra_vars:
        args.extend(["-e", extra_vars])
    if check:
        args.append("--check")

    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"ansible-playbook failed:\n{stdout.decode()}\n{stderr.decode()}")
    return stdout.decode().strip()


@tool(name="ansible_inventory", category="devops")
async def ansible_inventory(inventory: str, host: str = "", list_all: bool = True) -> str:
    """Show Ansible inventory information.

    Args:
        inventory: Path to inventory file
        host: Show info for specific host
        list_all: List all hosts
    """
    args = ["ansible-inventory", "-i", inventory]
    if host:
        args.extend(["--host", host])
    elif list_all:
        args.append("--list")
    args.append("--yaml")

    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"ansible-inventory failed: {stderr.decode()}")
    return stdout.decode().strip()


@tool(name="ansible_adhoc", category="devops", requires_confirmation=True, timeout=60)
async def ansible_adhoc(
    pattern: str,
    module: str,
    args: str = "",
    inventory: str = "",
) -> str:
    """Run an Ansible ad-hoc command.

    Args:
        pattern: Host pattern (e.g. 'all', 'webservers', '192.168.1.1')
        module: Ansible module to use (e.g. 'ping', 'shell', 'copy')
        args: Module arguments
        inventory: Path to inventory file
    """
    cmd = ["ansible", pattern, "-m", module]
    if args:
        cmd.extend(["-a", args])
    if inventory:
        cmd.extend(["-i", inventory])

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"ansible ad-hoc failed: {stderr.decode()}")
    return stdout.decode().strip()
