"""
Example 5: Building Your Own Custom Tools
===========================================
Step-by-step tutorial on creating custom tools for AgentForge.

Run: python examples/05_custom_tool_tutorial.py
"""

import asyncio
import json
from rich.console import Console
from rich.panel import Panel

from agentforge.tools.registry import tool, execute_tool, get_tools

console = Console()


# ─── Step 1: Simple tool with @tool decorator ────────────────────────────────

@tool(name="disk_usage", category="custom")
async def disk_usage(path: str = "/") -> str:
    """Check disk usage for a path.

    Args:
        path: Filesystem path to check
    """
    import shutil
    total, used, free = shutil.disk_usage(path)
    return (
        f"Path: {path}\n"
        f"Total: {total // (1024**3)} GB\n"
        f"Used:  {used // (1024**3)} GB ({used/total*100:.1f}%)\n"
        f"Free:  {free // (1024**3)} GB"
    )


# ─── Step 2: Tool with confirmation required ─────────────────────────────────

@tool(name="create_backup", category="custom", requires_confirmation=True, timeout=120)
async def create_backup(source: str, destination: str, compress: bool = True) -> str:
    """Create a backup of a directory.

    Args:
        source: Directory to back up
        destination: Where to store the backup
        compress: Use gzip compression
    """
    # In production, this would actually create the backup
    action = "compressed " if compress else ""
    return f"Created {action}backup: {source} -> {destination}"


# ─── Step 3: Tool that calls external APIs ───────────────────────────────────

@tool(name="check_service_health", category="custom", timeout=10)
async def check_service_health(services: str) -> str:
    """Check health of multiple services.

    Args:
        services: Comma-separated list of service URLs to check
    """
    import httpx

    results = []
    async with httpx.AsyncClient(timeout=5) as client:
        for svc in services.split(","):
            svc = svc.strip()
            try:
                resp = await client.get(svc)
                results.append(f"  OK  {svc} ({resp.status_code})")
            except Exception as e:
                results.append(f"  FAIL {svc} ({type(e).__name__})")

    return "Service Health:\n" + "\n".join(results)


# ─── Step 4: Tool that processes structured data ─────────────────────────────

@tool(name="analyze_json", category="custom")
async def analyze_json(data: str) -> str:
    """Analyze a JSON dataset and return statistics.

    Args:
        data: JSON array of objects
    """
    records = json.loads(data)
    if not records:
        return "Empty dataset"

    keys = set()
    for r in records:
        keys.update(r.keys())

    analysis = [
        f"Records: {len(records)}",
        f"Fields: {', '.join(sorted(keys))}",
    ]

    # Numeric field stats
    for key in sorted(keys):
        values = [r.get(key) for r in records if isinstance(r.get(key), (int, float))]
        if values:
            analysis.append(f"  {key}: min={min(values)}, max={max(values)}, avg={sum(values)/len(values):.2f}")

    return "\n".join(analysis)


# ─── Demo ─────────────────────────────────────────────────────────────────────

async def main():
    console.print("\n[bold blue]AgentForge - Custom Tool Tutorial[/]\n")

    # Show all custom tools
    tools = get_tools(["custom"])
    console.print(f"[bold]Registered {len(tools)} custom tools:[/]\n")
    for t in tools:
        confirm = " [red](requires confirmation)[/]" if t.requires_confirmation else ""
        console.print(f"  [cyan]{t.name}[/] - {t.description}{confirm}")

    console.print()

    # Execute each tool
    console.print("[bold]Running tools:[/]\n")

    # Disk usage
    result = await execute_tool("disk_usage", {"path": "/"})
    console.print(Panel(result.output, title="disk_usage('/')", border_style="cyan"))

    # Backup (dry run since it requires confirmation)
    result = await execute_tool(
        "create_backup",
        {"source": "/app/data", "destination": "/backups/2026-03-17.tar.gz"},
        dry_run=True,
    )
    console.print(Panel(result.output, title="create_backup (dry run)", border_style="yellow"))

    # JSON analysis
    sample_data = json.dumps([
        {"name": "web-1", "cpu": 45, "memory": 2048, "status": "healthy"},
        {"name": "web-2", "cpu": 72, "memory": 3072, "status": "healthy"},
        {"name": "db-1", "cpu": 88, "memory": 8192, "status": "warning"},
        {"name": "cache-1", "cpu": 12, "memory": 512, "status": "healthy"},
    ])
    result = await execute_tool("analyze_json", {"data": sample_data})
    console.print(Panel(result.output, title="analyze_json", border_style="green"))

    # Show the auto-generated schema for one tool
    console.print("\n[bold]Auto-generated Ollama schema (disk_usage):[/]")
    t = get_tools(["custom"])[0]
    console.print_json(json.dumps(t.to_ollama_schema(), indent=2))

    console.print("\n[bold green]Your custom tools are ready to use with any agent![/]")
    console.print("[dim]Just import them before creating your agent, and they'll be auto-registered.[/]\n")


if __name__ == "__main__":
    asyncio.run(main())
