"""Quick live test: Agent + Ollama + real tools."""

import asyncio
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

from agentforge.core.agent import Agent
from agentforge.core.llm import OllamaProvider
from agentforge.core.memory import BufferMemory
from agentforge.core.types import AgentConfig, ToolCall

# Register tools
import agentforge.tools.builtin  # noqa: F401
import agentforge.tools.devops  # noqa: F401
from agentforge.tools.registry import get_tools

console = Console()


async def main():
    console.print("\n[bold blue]AgentForge Live Test[/]\n")

    # Build agent with llama3.2:3b
    llm = OllamaProvider(model="llama3.2:3b", context_length=4096)
    tools = get_tools(["builtin", "devops"])
    config = AgentConfig(
        model="llama3.2:3b",
        temperature=0.3,
        max_iterations=5,
        require_confirmation=False,  # Auto-approve for testing
    )

    agent = Agent(llm=llm, tools=tools, memory=BufferMemory(), config=config)

    async def on_tool_start(tc: ToolCall):
        console.print(f"  [dim]-> {tc.name}({tc.arguments})[/]")

    async def on_tool_end(result):
        icon = "[green]OK[/]" if result.success else "[red]FAIL[/]"
        preview = result.output[:100].replace("\n", " ") if result.output else result.error or ""
        console.print(f"  {icon} {preview}...")

    agent.on_tool_start = on_tool_start
    agent.on_tool_end = on_tool_end

    console.print(f"Model: [cyan]llama3.2:3b[/] | Tools: [cyan]{len(tools)}[/]\n")

    # Test queries
    queries = [
        "What files are in the current directory?",
        "Show me the git status of this repository",
    ]

    for query in queries:
        console.print(f"[bold]User:[/] {query}\n")
        response = await agent.run(query)
        console.print(Panel(
            Markdown(response.answer),
            title=f"Agent ({response.total_iterations} steps, {response.duration_ms:.0f}ms)",
            border_style="blue",
        ))
        console.print()


if __name__ == "__main__":
    asyncio.run(main())
