"""Filesystem tools - read, write, search, and inspect files."""

from __future__ import annotations

import os
from pathlib import Path

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


@tool(name="read_file", category="builtin")
async def read_file(path: str, max_lines: int = 500) -> str:
    """Read the contents of a file.

    Args:
        path: Path to the file to read
        max_lines: Maximum number of lines to return (0 for all)
    """
    file_path = Path(path).expanduser().resolve()
    if not file_path.exists():
        raise ToolExecutionError(f"File not found: {path}")
    if not file_path.is_file():
        raise ToolExecutionError(f"Not a file: {path}")
    if file_path.stat().st_size > 10 * 1024 * 1024:  # 10MB limit
        raise ToolExecutionError(f"File too large (>10MB): {path}")

    content = file_path.read_text(errors="replace")
    if max_lines > 0:
        lines = content.split("\n")
        if len(lines) > max_lines:
            content = "\n".join(lines[:max_lines])
            content += f"\n\n... ({len(lines) - max_lines} more lines truncated)"
    return content


@tool(name="write_file", category="builtin", requires_confirmation=True)
async def write_file(path: str, content: str, create_dirs: bool = True) -> str:
    """Write content to a file.

    Args:
        path: Path to write to
        content: Content to write
        create_dirs: Create parent directories if they don't exist
    """
    file_path = Path(path).expanduser().resolve()
    if create_dirs:
        file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content)
    return f"Written {len(content)} bytes to {file_path}"


@tool(name="list_directory", category="builtin")
async def list_directory(path: str = ".", show_hidden: bool = False, recursive: bool = False) -> str:
    """List files and directories.

    Args:
        path: Directory to list
        show_hidden: Include hidden files (starting with .)
        recursive: List recursively
    """
    dir_path = Path(path).expanduser().resolve()
    if not dir_path.is_dir():
        raise ToolExecutionError(f"Not a directory: {path}")

    entries = []
    if recursive:
        for item in sorted(dir_path.rglob("*")):
            if not show_hidden and any(p.startswith(".") for p in item.relative_to(dir_path).parts):
                continue
            rel = item.relative_to(dir_path)
            prefix = "d " if item.is_dir() else "f "
            size = f" ({item.stat().st_size:,}B)" if item.is_file() else ""
            entries.append(f"{prefix}{rel}{size}")
            if len(entries) >= 500:
                entries.append("... (truncated at 500 entries)")
                break
    else:
        for item in sorted(dir_path.iterdir()):
            if not show_hidden and item.name.startswith("."):
                continue
            prefix = "d " if item.is_dir() else "f "
            size = f" ({item.stat().st_size:,}B)" if item.is_file() else ""
            entries.append(f"{prefix}{item.name}{size}")

    return "\n".join(entries) if entries else "(empty directory)"


@tool(name="search_files", category="builtin")
async def search_files(
    pattern: str,
    path: str = ".",
    content_pattern: str = "",
    max_results: int = 50,
) -> str:
    """Search for files by name pattern and optionally by content.

    Args:
        pattern: Glob pattern for file names (e.g. '*.py', '**/*.yaml')
        path: Root directory to search
        content_pattern: Optional text to search for inside matched files
        max_results: Maximum number of results to return
    """
    root = Path(path).expanduser().resolve()
    matches = []

    for file_path in root.glob(pattern):
        if not file_path.is_file():
            continue
        if content_pattern:
            try:
                text = file_path.read_text(errors="replace")
                if content_pattern.lower() not in text.lower():
                    continue
            except (PermissionError, OSError):
                continue
        matches.append(str(file_path.relative_to(root)))
        if len(matches) >= max_results:
            break

    if not matches:
        return f"No files matching '{pattern}' found"
    return "\n".join(matches)


@tool(name="file_info", category="builtin")
async def file_info(path: str) -> str:
    """Get detailed information about a file or directory.

    Args:
        path: Path to inspect
    """
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise ToolExecutionError(f"Path not found: {path}")

    stat = p.stat()
    info = [
        f"Path: {p}",
        f"Type: {'directory' if p.is_dir() else 'file'}",
        f"Size: {stat.st_size:,} bytes",
        f"Permissions: {oct(stat.st_mode)[-3:]}",
        f"Owner UID: {stat.st_uid}",
    ]

    if p.is_file():
        line_count = sum(1 for _ in open(p, errors="replace"))
        info.append(f"Lines: {line_count:,}")
        info.append(f"Extension: {p.suffix or '(none)'}")

    return "\n".join(info)
