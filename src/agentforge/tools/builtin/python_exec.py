"""Python code execution tool (sandboxed via subprocess)."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


@tool(name="python_exec", category="builtin", requires_confirmation=True, timeout=60)
async def python_exec(code: str, packages: str = "") -> str:
    """Execute Python code in an isolated subprocess.

    Args:
        code: Python code to execute
        packages: Comma-separated list of packages to install first (e.g. 'requests,pandas')
    """
    # Install packages if requested
    if packages:
        pkg_list = [p.strip() for p in packages.split(",") if p.strip()]
        for pkg in pkg_list:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "pip", "install", "-q", pkg,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await proc.communicate()
            if proc.returncode != 0:
                raise ToolExecutionError(f"Failed to install {pkg}: {stderr.decode()}")

    # Write code to temp file and execute
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(code)
        tmp_path = f.name

    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, tmp_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        output = stdout.decode().strip()
        errors = stderr.decode().strip()

        if proc.returncode != 0:
            return f"EXIT CODE: {proc.returncode}\nOutput:\n{output}\nErrors:\n{errors}"

        result = output
        if errors:
            result += f"\nWarnings:\n{errors}"
        return result or "(no output)"
    finally:
        Path(tmp_path).unlink(missing_ok=True)
