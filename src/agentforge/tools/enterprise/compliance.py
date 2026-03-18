"""Compliance and security scanning tools."""

from __future__ import annotations

import json
import re
from pathlib import Path

from agentforge.tools.registry import tool

# Common secret patterns
SECRET_PATTERNS = [
    (r"(?i)(password|passwd|pwd)\s*[:=]\s*['\"]?[\w!@#$%^&*]{6,}", "PASSWORD"),
    (r"(?i)(api[_-]?key|apikey)\s*[:=]\s*['\"]?[\w-]{16,}", "API_KEY"),
    (r"(?i)(secret|token)\s*[:=]\s*['\"]?[\w-]{16,}", "SECRET/TOKEN"),
    (r"(?i)(aws_access_key_id)\s*[:=]\s*['\"]?AKIA[\w]{16}", "AWS_KEY"),
    (r"(?i)(aws_secret_access_key)\s*[:=]\s*['\"]?[\w/+]{40}", "AWS_SECRET"),
    (r"(?i)bearer\s+[\w\-.~+/]+=*", "BEARER_TOKEN"),
    (r"ghp_[a-zA-Z0-9]{36}", "GITHUB_TOKEN"),
    (r"-----BEGIN (RSA |EC |DSA )?PRIVATE KEY-----", "PRIVATE_KEY"),
    (r"(?i)(connection_?string|conn_?str)\s*[:=]\s*['\"]?[^'\"\n]{20,}", "CONNECTION_STRING"),
]

SKIP_EXTENSIONS = frozenset({
    ".pyc", ".pyo", ".so", ".dll", ".exe", ".bin", ".png", ".jpg",
    ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".eot",
})


@tool(name="scan_secrets", category="enterprise")
async def scan_secrets(
    path: str = ".",
    extensions: str = ".py,.js,.ts,.yaml,.yml,.json,.env,.toml,.cfg,.ini,.conf",
    max_files: int = 500,
) -> str:
    """Scan codebase for hardcoded secrets and credentials.

    Args:
        path: Root directory to scan
        extensions: Comma-separated file extensions to scan
        max_files: Maximum files to scan
    """
    root = Path(path).expanduser().resolve()
    target_exts = set(extensions.split(","))
    findings = []
    files_scanned = 0

    for file_path in root.rglob("*"):
        if not file_path.is_file():
            continue
        if file_path.suffix in SKIP_EXTENSIONS:
            continue
        if file_path.suffix not in target_exts and extensions != "*":
            continue
        if any(part.startswith(".") for part in file_path.relative_to(root).parts[:-1]):
            continue  # Skip hidden directories (but not .env files)

        files_scanned += 1
        if files_scanned > max_files:
            break

        try:
            content = file_path.read_text(errors="replace")
        except (PermissionError, OSError):
            continue

        for line_num, line in enumerate(content.split("\n"), 1):
            for pattern, category in SECRET_PATTERNS:
                if re.search(pattern, line):
                    rel_path = file_path.relative_to(root)
                    masked = line.strip()[:100]
                    findings.append(f"[{category}] {rel_path}:{line_num} - {masked}...")
                    break

    if not findings:
        return f"No secrets found. Scanned {files_scanned} files in {root}"

    report = [
        f"SECRET SCAN REPORT: {len(findings)} potential secrets found",
        f"Scanned {files_scanned} files in {root}",
        "=" * 60,
    ]
    report.extend(findings)
    return "\n".join(report)


@tool(name="check_dependencies", category="enterprise")
async def check_dependencies(path: str = ".") -> str:
    """Check Python dependencies for known vulnerabilities using pip audit.

    Args:
        path: Path to the project (should contain requirements.txt or pyproject.toml)
    """
    import asyncio

    proc = await asyncio.create_subprocess_exec(
        "pip", "audit", "--format", "json",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=path,
    )
    stdout, stderr = await proc.communicate()

    if proc.returncode == 0:
        return "All dependencies are secure (no known vulnerabilities)"

    try:
        results = json.loads(stdout.decode())
        vulns = results.get("vulnerabilities", [])
        if not vulns:
            return "All dependencies are secure"

        lines = [f"VULNERABILITY REPORT: {len(vulns)} issues found", "=" * 50]
        for v in vulns:
            lines.append(
                f"- {v.get('name', '?')} {v.get('version', '?')}: "
                f"{v.get('vulnerability_id', '?')} - {v.get('description', '')[:100]}"
            )
        return "\n".join(lines)
    except json.JSONDecodeError:
        return f"pip audit output:\n{stdout.decode()}\n{stderr.decode()}"


@tool(name="generate_audit_log", category="enterprise")
async def generate_audit_log(
    actions: str,
    output_path: str,
    user: str = "system",
) -> str:
    """Generate a structured audit log entry.

    Args:
        actions: JSON array of action descriptions
        output_path: Path to append audit entries
        user: User performing the actions
    """
    from datetime import datetime, timezone

    action_list = json.loads(actions)
    out_path = Path(output_path).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    entries = []
    for action in action_list:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "user": user,
            "action": action,
            "source": "agentforge",
        }
        entries.append(json.dumps(entry))

    # Append to file
    with open(out_path, "a") as f:
        for entry in entries:
            f.write(entry + "\n")

    return f"Logged {len(entries)} audit entries to {out_path}"
