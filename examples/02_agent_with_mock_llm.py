"""
Example 2: Agent with Mock LLM
================================
Demonstrates the full ReAct agent loop using a mock LLM
(no Ollama needed). Shows how the agent reasons and calls tools.

Run: python examples/02_agent_with_mock_llm.py
"""

import asyncio
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

from agentforge.core.agent import Agent
from agentforge.core.llm import LLMProvider, LLMResponse
from agentforge.core.memory import BufferMemory
from agentforge.core.types import AgentConfig, Message, ToolCall
from agentforge.tools.registry import tool, get_tools

console = Console()


# ─── Define tools for the agent ──────────────────────────────────────────────

@tool(name="list_containers", category="demo")
async def list_containers() -> str:
    """List running Docker containers."""
    # Simulated output
    return (
        "CONTAINER ID   IMAGE          STATUS          NAMES\n"
        "a1b2c3d4e5f6   nginx:latest   Up 2 hours      web-frontend\n"
        "f6e5d4c3b2a1   redis:7        Up 2 hours      cache-redis\n"
        "1234abcd5678   postgres:16    Up 5 minutes     db-primary"
    )


@tool(name="container_logs", category="demo")
async def container_logs(container: str, tail: int = 20) -> str:
    """Get logs from a Docker container.

    Args:
        container: Container name or ID
        tail: Number of lines from the end
    """
    # Simulated logs
    return (
        f"[Last {tail} lines from {container}]\n"
        "2026-03-17 10:00:01 INFO  Server started on port 5432\n"
        "2026-03-17 10:00:05 INFO  Connection from 10.0.0.2\n"
        "2026-03-17 10:01:12 WARN  Slow query detected (2.3s)\n"
        "2026-03-17 10:01:15 ERROR Connection pool exhausted (max=20)\n"
        "2026-03-17 10:01:16 INFO  Expanding connection pool to 40\n"
        "2026-03-17 10:01:17 INFO  Connection pool recovered"
    )


@tool(name="check_resource_usage", category="demo")
async def check_resource_usage(container: str) -> str:
    """Check CPU and memory usage of a container.

    Args:
        container: Container name or ID
    """
    if "postgres" in container or "db" in container:
        return "CPU: 78% | Memory: 1.8GB / 2GB (90%) | Disk I/O: 45MB/s"
    return "CPU: 12% | Memory: 256MB / 512MB (50%) | Disk I/O: 2MB/s"


# ─── Mock LLM that simulates a DevOps investigation ──────────────────────────

class DevOpsMockLLM(LLMProvider):
    """Simulates an LLM doing a container health investigation."""

    def __init__(self):
        self.model = "mock-devops-llm"
        self._step = 0

    async def chat(self, messages, tools=None, temperature=0.7, stream=False, **kwargs):
        self._step += 1

        if self._step == 1:
            # Step 1: List containers
            return LLMResponse(
                content="Let me check what containers are running first.",
                tool_calls=[ToolCall(name="list_containers", arguments={})],
                model=self.model,
            )
        elif self._step == 2:
            # Step 2: Check db logs (found 3 containers, investigate the db)
            return LLMResponse(
                content="I see 3 containers. The database was started recently (5 min ago). Let me check its logs.",
                tool_calls=[ToolCall(name="container_logs", arguments={"container": "db-primary", "tail": 50})],
                model=self.model,
            )
        elif self._step == 3:
            # Step 3: Check resource usage
            return LLMResponse(
                content="The logs show a connection pool exhaustion event. Let me check resource usage.",
                tool_calls=[ToolCall(name="check_resource_usage", arguments={"container": "db-primary"})],
                model=self.model,
            )
        else:
            # Step 4: Final analysis
            return LLMResponse(
                content=(
                    "## Container Health Report\n\n"
                    "**3 containers running**: web-frontend (nginx), cache-redis, db-primary (postgres)\n\n"
                    "### Issue Found: Database Under Pressure\n"
                    "- **db-primary** is at **78% CPU** and **90% memory** (1.8GB / 2GB)\n"
                    "- Logs show a connection pool exhaustion at 10:01 — pool was auto-expanded from 20 to 40\n"
                    "- The container was restarted 5 minutes ago (possible OOM kill)\n\n"
                    "### Recommendations\n"
                    "1. **Increase memory limit** to at least 4GB: `docker update --memory 4g db-primary`\n"
                    "2. **Set connection pool max** to 50 in postgres.conf\n"
                    "3. **Add monitoring alert** for memory > 80%\n"
                    "4. Consider **read replicas** if query volume continues growing"
                ),
                model=self.model,
            )

    async def chat_stream(self, messages, tools=None, temperature=0.7, **kwargs):
        resp = await self.chat(messages, tools, temperature)
        yield resp.content

    async def is_available(self):
        return True


# ─── Main demo ────────────────────────────────────────────────────────────────

async def main():
    console.print("\n[bold blue]AgentForge - ReAct Agent Demo[/]")
    console.print("[dim]Simulating a DevOps investigation with mock LLM + real tool execution[/]\n")

    # Build the agent
    llm = DevOpsMockLLM()
    tools = get_tools(["demo"])
    config = AgentConfig(model="mock-devops-llm", max_iterations=10, require_confirmation=False)

    agent = Agent(llm=llm, tools=tools, memory=BufferMemory(), config=config)

    # Callbacks for visibility
    async def on_tool_start(tc: ToolCall):
        console.print(f"  [dim]-> Calling {tc.name}({tc.arguments})[/]")

    async def on_tool_end(result):
        status = "[green]OK[/]" if result.success else "[red]FAIL[/]"
        console.print(f"  [dim]<- {status} ({result.duration_ms:.1f}ms)[/]")
        if result.output:
            for line in result.output.split("\n")[:5]:
                console.print(f"  [dim]   {line}[/]")
            if result.output.count("\n") > 5:
                console.print(f"  [dim]   ... ({result.output.count(chr(10)) - 5} more lines)[/]")

    agent.on_tool_start = on_tool_start
    agent.on_tool_end = on_tool_end

    # Run the agent
    console.print("[bold]User:[/] Check the health of all running containers and report any issues\n")

    response = await agent.run("Check the health of all running containers and report any issues")

    console.print()
    console.print(Panel(
        Markdown(response.answer),
        title=f"Agent Response ({response.total_iterations} steps, {response.duration_ms:.0f}ms)",
        border_style="blue",
    ))

    # Show what happened step by step
    console.print("\n[bold]Execution Trace:[/]")
    for i, step in enumerate(response.steps, 1):
        if step.tool_calls:
            tools_used = ", ".join(tc.name for tc in step.tool_calls)
            console.print(f"  Step {i}: [cyan]{tools_used}[/]")
            if step.thought:
                console.print(f"    Thought: [dim]{step.thought}[/]")
        elif step.final_answer:
            console.print(f"  Step {i}: [green]Final Answer[/] ({len(step.final_answer)} chars)")

    console.print()


if __name__ == "__main__":
    asyncio.run(main())
