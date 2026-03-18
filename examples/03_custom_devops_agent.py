"""
Example 3: Custom DevOps Agent with Ollama
============================================
This is the real deal — a DevOps agent using Ollama with actual tools.

Prerequisites:
  1. Install Ollama: https://ollama.ai
  2. Pull a model: ollama pull llama3.1:8b
  3. Run: python examples/03_custom_devops_agent.py

Usage:
  agentforge chat --profile devops
  # or run single commands:
  agentforge run --profile devops "List all Docker containers"
  agentforge run --profile devops "Show git status and recent commits"
"""

import asyncio
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

from agentforge.core.agent import Agent
from agentforge.core.llm import OllamaProvider
from agentforge.core.memory import BufferMemory
from agentforge.core.types import AgentConfig, ToolCall
from agentforge.ollama import OllamaManager

# Import tool packs — this registers them automatically
import agentforge.tools.builtin  # noqa: F401
import agentforge.tools.devops  # noqa: F401
from agentforge.tools.registry import get_tools

console = Console()

MODEL = "llama3.1:8b"


async def main():
    console.print("\n[bold blue]AgentForge - DevOps Agent[/]\n")

    # 1. Ensure Ollama is ready
    manager = OllamaManager()
    if not await manager.ensure_running():
        console.print("[red]Ollama is not running![/] Install from https://ollama.ai")
        return

    if not await manager.has_model(MODEL):
        console.print(f"[yellow]Pulling {MODEL}...[/]")
        await manager.pull_model(MODEL, on_progress=lambda p, s: console.print(f"  {p:.0f}% {s}", end="\r"))
        console.print()

    # 2. Build the agent with DevOps tools
    llm = OllamaProvider(model=MODEL, context_length=8192)
    tools = get_tools(["builtin", "devops"])

    config = AgentConfig(
        model=MODEL,
        temperature=0.3,  # Low temp for precise DevOps work
        max_iterations=10,
        require_confirmation=True,
    )

    agent = Agent(llm=llm, tools=tools, memory=BufferMemory(max_messages=30), config=config)

    # 3. Set up confirmation for dangerous operations
    async def confirm(tc: ToolCall) -> bool:
        console.print(f"\n  [yellow]Confirm:[/] {tc.name}({tc.arguments})")
        resp = input("  Execute? [y/N] ").strip().lower()
        return resp in ("y", "yes")

    async def on_tool_start(tc: ToolCall):
        console.print(f"  [dim]-> {tc.name}[/]")

    async def on_tool_end(result):
        icon = "[green]OK[/]" if result.success else "[red]FAIL[/]"
        console.print(f"  {icon} {result.name} ({result.duration_ms:.0f}ms)")

    agent.on_confirm = confirm
    agent.on_tool_start = on_tool_start
    agent.on_tool_end = on_tool_end

    # 4. Interactive loop
    console.print(f"Model: [cyan]{MODEL}[/] | Tools: [cyan]{len(tools)}[/]")
    console.print("Type [bold]quit[/] to exit\n")

    while True:
        try:
            user_input = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input or user_input.lower() in ("quit", "exit", "q"):
            break

        response = await agent.run(user_input)
        console.print()
        console.print(Panel(
            Markdown(response.answer),
            title=f"Agent ({response.total_iterations} steps)",
            border_style="blue",
        ))
        console.print()


if __name__ == "__main__":
    asyncio.run(main())
