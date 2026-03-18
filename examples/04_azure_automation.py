"""
Example 4: Azure Cloud Automation Agent
=========================================
An agent pre-configured for Azure resource management.

Prerequisites:
  1. Ollama running with a model pulled
  2. Azure CLI logged in: az login
  3. pip install agentforge[azure]

Usage:
  agentforge chat --profile azure-admin
  agentforge run --profile azure-admin "List all resource groups"
  agentforge run --profile azure-admin "Show VM sizes available in eastus"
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

# Import tool packs
import agentforge.tools.builtin  # noqa: F401
import agentforge.tools.azure  # noqa: F401
import agentforge.tools.devops  # noqa: F401
from agentforge.tools.registry import get_tools

console = Console()

AZURE_SYSTEM_PROMPT = """You are an Azure cloud administrator AI assistant.

Your capabilities:
- Manage Azure resource groups, VMs, storage accounts, networking
- Deploy and manage AKS clusters
- Create and monitor ARM/Bicep deployments
- Query Azure Monitor and Log Analytics
- Manage Azure DevOps pipelines and work items

Safety rules:
- Always run 'az deployment group what-if' before deploying templates
- Tag all resources with environment and owner tags
- Never delete resource groups without double-checking with the user
- Use managed identity where possible
"""

MODEL = "llama3.1:8b"


async def main():
    console.print("\n[bold blue]AgentForge - Azure Cloud Agent[/]\n")

    manager = OllamaManager()
    if not await manager.ensure_running():
        console.print("[red]Ollama is not running![/]")
        return

    llm = OllamaProvider(model=MODEL, context_length=8192)
    tools = get_tools(["builtin", "azure", "devops"])

    config = AgentConfig(
        model=MODEL,
        temperature=0.3,
        max_iterations=15,
        system_prompt=AZURE_SYSTEM_PROMPT,
        require_confirmation=True,
    )

    agent = Agent(llm=llm, tools=tools, memory=BufferMemory(), config=config)

    async def confirm(tc: ToolCall) -> bool:
        console.print(f"\n  [yellow]Confirm:[/] {tc.name}")
        console.print(f"  Args: {tc.arguments}")
        return input("  Execute? [y/N] ").strip().lower() in ("y", "yes")

    agent.on_confirm = confirm

    console.print(f"Model: [cyan]{MODEL}[/] | Tools: [cyan]{len(tools)}[/] (builtin + azure + devops)")
    console.print("Try: 'List all resource groups', 'Show my VMs', 'Check AKS clusters'\n")

    while True:
        try:
            user_input = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input or user_input.lower() in ("quit", "exit"):
            break

        response = await agent.run(user_input)
        console.print(Panel(Markdown(response.answer), title="Agent", border_style="blue"))
        console.print()


if __name__ == "__main__":
    asyncio.run(main())
