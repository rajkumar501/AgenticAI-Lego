"""Shell command execution tools with safety guards."""

from __future__ import annotations

import asyncio
import shlex

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool

# Commands that are always blocked
BLOCKED_COMMANDS = frozenset({
    "rm -rf /", "rm -rf /*", "mkfs", "dd if=/dev/zero",
    ":(){:|:&};:", "chmod -R 777 /", "shutdown", "reboot",
    "init 0", "init 6",
})

# Default allowed command prefixes for safe execution
SAFE_COMMANDS = frozenset({
    "docker", "kubectl", "terraform", "ansible", "ansible-playbook",
    "az", "git", "helm", "pulumi", "gh", "jq", "yq", "curl", "wget",
    "cat", "head", "tail", "grep", "find", "ls", "pwd", "echo", "wc",
    "sort", "uniq", "diff", "env", "whoami", "hostname", "date",
    "pip", "python", "uv", "node", "npm", "go",
})


@tool(name="shell_exec", category="builtin", requires_confirmation=True, timeout=120)
async def shell_exec(command: str, working_dir: str = ".") -> str:
    """Execute a shell command and return its output.

    Args:
        command: The shell command to execute
        working_dir: Working directory for the command
    """
    # Block dangerous commands
    for blocked in BLOCKED_COMMANDS:
        if blocked in command:
            raise ToolExecutionError(f"Blocked dangerous command: {command}")

    proc = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=working_dir,
    )
    stdout, stderr = await proc.communicate()

    output = stdout.decode().strip()
    errors = stderr.decode().strip()

    if proc.returncode != 0:
        return f"EXIT CODE: {proc.returncode}\nSTDOUT:\n{output}\nSTDERR:\n{errors}"

    result = output
    if errors:
        result += f"\nSTDERR:\n{errors}"
    return result


@tool(name="shell_exec_safe", category="builtin", requires_confirmation=False, timeout=60)
async def shell_exec_safe(command: str, working_dir: str = ".") -> str:
    """Execute a safe, read-only shell command (no confirmation needed).

    Args:
        command: The shell command to execute (must start with an allowed command)
        working_dir: Working directory for the command
    """
    # Parse the first token to check if it's allowed
    try:
        tokens = shlex.split(command)
    except ValueError:
        raise ToolExecutionError(f"Invalid command syntax: {command}")

    if not tokens:
        raise ToolExecutionError("Empty command")

    base_cmd = tokens[0].split("/")[-1]  # Handle full paths
    if base_cmd not in SAFE_COMMANDS:
        raise ToolExecutionError(
            f"Command '{base_cmd}' is not in the safe list. Use shell_exec for unrestricted commands."
        )

    proc = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=working_dir,
    )
    stdout, stderr = await proc.communicate()

    output = stdout.decode().strip()
    if proc.returncode != 0:
        errors = stderr.decode().strip()
        return f"EXIT CODE: {proc.returncode}\n{output}\n{errors}"
    return output
