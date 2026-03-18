"""Log analysis and monitoring tools."""

from __future__ import annotations

import asyncio
import re
from collections import Counter
from pathlib import Path

from agentforge.tools.registry import tool


@tool(name="search_logs", category="devops")
async def search_logs(
    path: str,
    pattern: str,
    tail: int = 100,
    context_lines: int = 2,
) -> str:
    """Search log files for patterns.

    Args:
        path: Path to log file or directory
        pattern: Regex pattern to search for
        tail: Only search the last N lines
        context_lines: Number of context lines around matches
    """
    log_path = Path(path).expanduser().resolve()

    if log_path.is_dir():
        # Search all log files in directory
        log_files = list(log_path.glob("*.log")) + list(log_path.glob("*.txt"))
    else:
        log_files = [log_path]

    results = []
    compiled = re.compile(pattern, re.IGNORECASE)

    for lf in log_files[:10]:  # Limit to 10 files
        try:
            lines = lf.read_text(errors="replace").split("\n")
            if tail > 0:
                lines = lines[-tail:]

            for i, line in enumerate(lines):
                if compiled.search(line):
                    start = max(0, i - context_lines)
                    end = min(len(lines), i + context_lines + 1)
                    context = lines[start:end]
                    results.append(f"--- {lf.name}:{i + 1} ---\n" + "\n".join(context))

                    if len(results) >= 50:
                        break
        except (PermissionError, OSError):
            continue

    if not results:
        return f"No matches for '{pattern}' in {path}"
    return "\n\n".join(results)


@tool(name="tail_logs", category="devops")
async def tail_logs(path: str, lines: int = 50) -> str:
    """Show the last N lines of a log file.

    Args:
        path: Path to log file
        lines: Number of lines to show
    """
    log_path = Path(path).expanduser().resolve()
    if not log_path.is_file():
        return f"File not found: {path}"

    all_lines = log_path.read_text(errors="replace").split("\n")
    return "\n".join(all_lines[-lines:])


@tool(name="analyze_errors", category="devops")
async def analyze_errors(path: str, tail: int = 1000) -> str:
    """Analyze a log file for error patterns and frequencies.

    Args:
        path: Path to log file
        tail: Number of recent lines to analyze
    """
    log_path = Path(path).expanduser().resolve()
    if not log_path.is_file():
        return f"File not found: {path}"

    lines = log_path.read_text(errors="replace").split("\n")
    if tail > 0:
        lines = lines[-tail:]

    # Common error patterns
    error_patterns = [
        (r"(?i)\b(error|err)\b", "ERROR"),
        (r"(?i)\b(warning|warn)\b", "WARNING"),
        (r"(?i)\b(critical|fatal|panic)\b", "CRITICAL"),
        (r"(?i)\b(exception|traceback)\b", "EXCEPTION"),
        (r"(?i)\b(timeout|timed out)\b", "TIMEOUT"),
        (r"(?i)\b(connection refused|connection reset)\b", "CONNECTION"),
        (r"(?i)\b(out of memory|oom)\b", "OOM"),
        (r"(?i)\b(permission denied|access denied|unauthorized)\b", "AUTH"),
    ]

    counts: Counter[str] = Counter()
    examples: dict[str, list[str]] = {}

    for line in lines:
        for pattern, category in error_patterns:
            if re.search(pattern, line):
                counts[category] += 1
                if category not in examples:
                    examples[category] = []
                if len(examples[category]) < 3:
                    examples[category].append(line.strip()[:200])

    if not counts:
        return f"No error patterns found in the last {tail} lines of {path}"

    report = [f"Error Analysis: {path} (last {tail} lines)", "=" * 50]
    for category, count in counts.most_common():
        report.append(f"\n{category}: {count} occurrences")
        for ex in examples.get(category, []):
            report.append(f"  > {ex}")

    return "\n".join(report)
