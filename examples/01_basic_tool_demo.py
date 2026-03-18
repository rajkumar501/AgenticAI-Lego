"""
Example 1: Basic Tool Demo
===========================
Demonstrates the @tool decorator, tool registry, and tool execution
without needing Ollama. This is the foundation of the framework.

Run: python examples/01_basic_tool_demo.py
"""

import asyncio
from rich.console import Console
from rich.table import Table

from agentforge.tools.registry import tool, get_tools, execute_tool, clear_registry

console = Console()


# ─── Define custom tools ─────────────────────────────────────────────────────

@tool(name="greet", category="demo")
async def greet(name: str, greeting: str = "Hello") -> str:
    """Greet someone by name.

    Args:
        name: Person's name
        greeting: The greeting to use
    """
    return f"{greeting}, {name}! Welcome to AgentForge."


@tool(name="add_numbers", category="demo")
async def add_numbers(a: float, b: float) -> str:
    """Add two numbers together.

    Args:
        a: First number
        b: Second number
    """
    return f"{a} + {b} = {a + b}"


@tool(name="system_info", category="demo")
async def system_info() -> str:
    """Get basic system information."""
    import platform
    return (
        f"OS: {platform.system()} {platform.release()}\n"
        f"Machine: {platform.machine()}\n"
        f"Python: {platform.python_version()}\n"
        f"Node: {platform.node()}"
    )


@tool(name="deploy_app", category="demo", requires_confirmation=True, timeout=60)
async def deploy_app(app_name: str, environment: str = "staging") -> str:
    """Deploy an application to an environment.

    Args:
        app_name: Application name
        environment: Target environment (staging, production)
    """
    return f"Deployed {app_name} to {environment} successfully!"


# ─── Main demo ────────────────────────────────────────────────────────────────

async def main():
    console.print("\n[bold blue]AgentForge - Tool System Demo[/]\n")

    # 1. Show registered tools
    tools = get_tools(["demo"])
    table = Table(title="Registered Demo Tools")
    table.add_column("Name", style="cyan")
    table.add_column("Description")
    table.add_column("Needs Confirm", justify="center")
    table.add_column("Parameters")

    for t in tools:
        params = ", ".join(t.parameters_schema.get("properties", {}).keys())
        confirm = "[red]Yes[/]" if t.requires_confirmation else "[green]No[/]"
        table.add_row(t.name, t.description, confirm, params)

    console.print(table)

    # 2. Show auto-generated JSON schema
    console.print("\n[bold]Auto-generated Ollama tool schema for 'greet':[/]")
    greet_tool = get_tools(["demo"])[0]
    import json
    console.print_json(json.dumps(greet_tool.to_ollama_schema(), indent=2))

    # 3. Execute tools
    console.print("\n[bold]Executing tools:[/]\n")

    result = await execute_tool("greet", {"name": "Madhuri", "greeting": "Hey"})
    console.print(f"  [cyan]greet[/] -> {result.output} [dim]({result.duration_ms:.1f}ms)[/]")

    result = await execute_tool("add_numbers", {"a": 42, "b": 58})
    console.print(f"  [cyan]add_numbers[/] -> {result.output} [dim]({result.duration_ms:.1f}ms)[/]")

    result = await execute_tool("system_info", {})
    console.print(f"  [cyan]system_info[/] ->")
    for line in result.output.split("\n"):
        console.print(f"    {line}")

    # 4. Dry run mode
    console.print("\n[bold]Dry run mode (safe preview):[/]\n")
    result = await execute_tool("deploy_app", {"app_name": "myapi", "environment": "production"}, dry_run=True)
    console.print(f"  [yellow]{result.output}[/]")

    # 5. Error handling
    console.print("\n[bold]Error handling:[/]\n")
    result = await execute_tool("nonexistent_tool", {})
    console.print(f"  [red]Error:[/] {result.error}")

    console.print("\n[green]Demo complete![/]\n")


if __name__ == "__main__":
    asyncio.run(main())
