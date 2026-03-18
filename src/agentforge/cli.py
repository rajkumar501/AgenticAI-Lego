"""CLI application built with Typer + Rich for beautiful terminal output."""

from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from agentforge import __version__

app = typer.Typer(
    name="agentforge",
    help="AgentForge - Agentic AI for Enterprise, DevOps & Azure",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
model_app = typer.Typer(help="Manage Ollama models")
tools_app = typer.Typer(help="Manage agent tools")
config_app = typer.Typer(help="Manage configuration")

app.add_typer(model_app, name="model")
app.add_typer(tools_app, name="tools")
app.add_typer(config_app, name="config")

console = Console()


def _run(coro):
    """Run an async function from sync context."""
    return asyncio.run(coro)


# ─── Main Commands ───────────────────────────────────────────────────────────


@app.command()
def chat(
    profile: Optional[str] = typer.Option(None, "--profile", "-p", help="Load a config profile"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="Ollama model to use"),
    categories: Optional[str] = typer.Option(None, "--tools", "-t", help="Tool categories (comma-separated)"),
    no_confirm: bool = typer.Option(False, "--no-confirm", help="Skip confirmation for destructive ops"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview tool actions without executing"),
) -> None:
    """Start an interactive chat session with the agent."""
    _run(_chat_loop(profile, model, categories, no_confirm, dry_run))


async def _chat_loop(
    profile: str | None,
    model_name: str | None,
    categories: str | None,
    no_confirm: bool,
    dry_run: bool,
) -> None:
    from prompt_toolkit import PromptSession
    from prompt_toolkit.history import FileHistory

    from agentforge.config.settings import Settings, load_profile
    from agentforge.core.agent import Agent
    from agentforge.core.llm import OllamaProvider
    from agentforge.core.memory import BufferMemory
    from agentforge.core.types import AgentConfig, ToolCall
    from agentforge.ollama import OllamaManager
    from agentforge.tools.registry import get_tools

    # Load settings
    settings = Settings()
    if profile:
        overrides = load_profile(profile)
        for key, val in overrides.items():
            if hasattr(settings, key):
                setattr(settings, key, val)

    # Apply CLI overrides
    if model_name:
        settings.ollama_model = model_name
    if categories:
        settings.agent_tool_categories = categories.split(",")

    # Ensure Ollama is running
    manager = OllamaManager(settings.ollama_host)
    console.print("[bold blue]AgentForge[/] v" + __version__)

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
        task = progress.add_task("Connecting to Ollama...", total=None)
        if not await manager.ensure_running():
            console.print("[red]Error:[/] Ollama is not running. Install from https://ollama.ai and run 'ollama serve'")
            raise typer.Exit(1)

        progress.update(task, description=f"Checking model {settings.ollama_model}...")
        if not await manager.has_model(settings.ollama_model):
            progress.update(task, description=f"Pulling {settings.ollama_model}...")
            await manager.pull_model(settings.ollama_model)

    # Import tool packs based on categories
    tool_cats = settings.agent_tool_categories
    if "devops" in tool_cats:
        import agentforge.tools.devops  # noqa: F401
    if "azure" in tool_cats:
        import agentforge.tools.azure  # noqa: F401
    if "enterprise" in tool_cats:
        import agentforge.tools.enterprise  # noqa: F401
    import agentforge.tools.builtin  # noqa: F401

    tools = get_tools(tool_cats)

    # Build agent
    llm = OllamaProvider(
        model=settings.ollama_model,
        base_url=settings.ollama_host,
        context_length=settings.ollama_context_length,
    )
    config = AgentConfig(
        model=settings.ollama_model,
        temperature=settings.ollama_temperature,
        max_iterations=settings.agent_max_iterations,
        tool_categories=tool_cats,
        require_confirmation=not no_confirm,
        dry_run=dry_run,
    )

    agent = Agent(llm=llm, tools=tools, memory=BufferMemory(), config=config)

    # Set up confirmation callback
    async def confirm_tool(tc: ToolCall) -> bool:
        console.print(f"\n[yellow]Tool requires confirmation:[/] {tc.name}")
        console.print(f"  Arguments: {tc.arguments}")
        response = input("  Execute? [y/N] ").strip().lower()
        return response in ("y", "yes")

    async def on_tool_start(tc: ToolCall) -> None:
        console.print(f"  [dim]Running {tc.name}...[/]")

    async def on_tool_end(result) -> None:
        status = "[green]OK[/]" if result.success else "[red]FAIL[/]"
        console.print(f"  {status} ({result.duration_ms:.0f}ms)")

    agent.on_confirm = confirm_tool
    agent.on_tool_start = on_tool_start
    agent.on_tool_end = on_tool_end

    console.print(f"Model: [cyan]{settings.ollama_model}[/] | Tools: [cyan]{len(tools)}[/] ({', '.join(tool_cats)})")
    if dry_run:
        console.print("[yellow]DRY RUN MODE[/] - tools will preview actions without executing")
    console.print("Type [bold]quit[/] to exit, [bold]clear[/] to reset memory\n")

    # Interactive loop
    history_path = settings.get_data_path() / "chat_history"
    session = PromptSession(history=FileHistory(str(history_path)))

    while True:
        try:
            user_input = await asyncio.to_thread(session.prompt, "You> ")
        except (EOFError, KeyboardInterrupt):
            console.print("\nGoodbye!")
            break

        user_input = user_input.strip()
        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            console.print("Goodbye!")
            break
        if user_input.lower() == "clear":
            await agent.memory.clear()
            console.print("[dim]Memory cleared[/]")
            continue

        try:
            response = await agent.run(user_input)
            console.print()
            console.print(Panel(Markdown(response.answer), title="Agent", border_style="blue"))
            console.print(
                f"[dim]{response.total_iterations} steps | {response.duration_ms:.0f}ms[/]\n"
            )
        except Exception as e:
            console.print(f"[red]Error:[/] {e}")


@app.command()
def run(
    query: str = typer.Argument(..., help="Task for the agent to execute"),
    profile: Optional[str] = typer.Option(None, "--profile", "-p"),
    model: Optional[str] = typer.Option(None, "--model", "-m"),
    categories: Optional[str] = typer.Option(None, "--tools", "-t"),
    dry_run: bool = typer.Option(False, "--dry-run"),
) -> None:
    """Execute a single query and exit."""
    _run(_single_run(query, profile, model, categories, dry_run))


async def _single_run(
    query: str,
    profile: str | None,
    model_name: str | None,
    categories: str | None,
    dry_run: bool,
) -> None:
    from agentforge.config.settings import Settings, load_profile
    from agentforge.core.agent import Agent
    from agentforge.core.llm import OllamaProvider
    from agentforge.core.memory import BufferMemory
    from agentforge.core.types import AgentConfig
    from agentforge.ollama import OllamaManager
    from agentforge.tools.registry import get_tools

    settings = Settings()
    if profile:
        overrides = load_profile(profile)
        for key, val in overrides.items():
            if hasattr(settings, key):
                setattr(settings, key, val)
    if model_name:
        settings.ollama_model = model_name
    if categories:
        settings.agent_tool_categories = categories.split(",")

    manager = OllamaManager(settings.ollama_host)
    if not await manager.ensure_running():
        console.print("[red]Ollama is not running[/]")
        raise typer.Exit(1)

    tool_cats = settings.agent_tool_categories
    if "devops" in tool_cats:
        import agentforge.tools.devops  # noqa: F401
    if "azure" in tool_cats:
        import agentforge.tools.azure  # noqa: F401
    if "enterprise" in tool_cats:
        import agentforge.tools.enterprise  # noqa: F401
    import agentforge.tools.builtin  # noqa: F401

    tools = get_tools(tool_cats)
    llm = OllamaProvider(model=settings.ollama_model, base_url=settings.ollama_host)
    config = AgentConfig(
        model=settings.ollama_model,
        dry_run=dry_run,
        require_confirmation=False,
    )

    agent = Agent(llm=llm, tools=tools, memory=BufferMemory(), config=config)
    response = await agent.run(query)
    console.print(Markdown(response.answer))


# ─── Model Commands ──────────────────────────────────────────────────────────


@model_app.command("list")
def model_list() -> None:
    """List locally available Ollama models."""
    _run(_model_list())


async def _model_list() -> None:
    from agentforge.ollama import OllamaManager

    manager = OllamaManager()
    models = await manager.list_models()

    table = Table(title="Ollama Models")
    table.add_column("Name", style="cyan")
    table.add_column("Size", justify="right")
    table.add_column("Parameters", justify="right")
    table.add_column("Quantization")
    table.add_column("Family")

    for m in models:
        table.add_row(
            m.name,
            f"{m.size_gb} GB",
            m.parameter_size,
            m.quantization,
            m.family,
        )

    console.print(table)


@model_app.command("pull")
def model_pull(name: str = typer.Argument(..., help="Model name (e.g. llama3.1:8b)")) -> None:
    """Download a model from Ollama registry."""
    _run(_model_pull(name))


async def _model_pull(name: str) -> None:
    from agentforge.ollama import OllamaManager

    manager = OllamaManager()
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}")) as progress:
        task = progress.add_task(f"Pulling {name}...", total=None)

        def on_progress(percent: float, status: str) -> None:
            progress.update(task, description=f"Pulling {name}: {percent:.0f}% - {status}")

        await manager.pull_model(name, on_progress=on_progress)

    console.print(f"[green]Model {name} pulled successfully[/]")


@model_app.command("remove")
def model_remove(name: str = typer.Argument(..., help="Model name to remove")) -> None:
    """Remove a locally stored model."""
    _run(_model_remove(name))


async def _model_remove(name: str) -> None:
    from agentforge.ollama import OllamaManager

    manager = OllamaManager()
    await manager.remove_model(name)
    console.print(f"[green]Model {name} removed[/]")


@model_app.command("info")
def model_info(name: str = typer.Argument(..., help="Model name")) -> None:
    """Show detailed model information."""
    _run(_model_info(name))


async def _model_info(name: str) -> None:
    import json

    from agentforge.ollama import OllamaManager

    manager = OllamaManager()
    info = await manager.model_info(name)
    console.print_json(json.dumps(info, indent=2, default=str))


# ─── Tools Commands ──────────────────────────────────────────────────────────


@tools_app.command("list")
def tools_list(
    category: Optional[str] = typer.Option(None, "--category", "-c"),
) -> None:
    """List all registered tools."""
    # Import all tool packs
    import agentforge.tools.builtin  # noqa: F401

    try:
        import agentforge.tools.devops  # noqa: F401
    except Exception:
        pass
    try:
        import agentforge.tools.azure  # noqa: F401
    except Exception:
        pass
    try:
        import agentforge.tools.enterprise  # noqa: F401
    except Exception:
        pass

    from agentforge.tools.registry import get_tools

    cats = [category] if category else None
    tools = get_tools(cats)

    table = Table(title="Registered Tools")
    table.add_column("Name", style="cyan")
    table.add_column("Category", style="green")
    table.add_column("Description")
    table.add_column("Confirm", justify="center")
    table.add_column("Timeout", justify="right")

    for t in sorted(tools, key=lambda x: (x.category, x.name)):
        confirm = "[red]Yes[/]" if t.requires_confirmation else ""
        table.add_row(t.name, t.category, t.description, confirm, f"{t.timeout}s")

    console.print(table)
    console.print(f"\n[dim]Total: {len(tools)} tools[/]")


# ─── Config Commands ─────────────────────────────────────────────────────────


@config_app.command("show")
def config_show() -> None:
    """Show current configuration."""
    from agentforge.config.settings import Settings

    settings = Settings()
    table = Table(title="Current Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value")

    for key, value in settings.model_dump().items():
        display = str(value)
        if "password" in key.lower() or "secret" in key.lower():
            display = "****" if value else "(not set)"
        table.add_row(key, display)

    console.print(table)


@config_app.command("profiles")
def config_profiles() -> None:
    """List available configuration profiles."""
    from agentforge.config.profiles import list_profiles

    profiles = list_profiles()
    if not profiles:
        console.print("[dim]No profiles found. Create .toml files in config/profiles/[/]")
        return

    for p in profiles:
        console.print(f"  [cyan]{p}[/]")


# ─── Doctor Command ──────────────────────────────────────────────────────────


@app.command()
def doctor() -> None:
    """Check system health - Ollama, Docker, kubectl, az, terraform."""
    _run(_doctor())


async def _doctor() -> None:
    import shutil

    from agentforge.ollama import OllamaManager

    console.print("[bold]System Health Check[/]\n")

    # Check Ollama
    manager = OllamaManager()
    health = await manager.health_check()

    _check("Ollama installed", health["installed"])
    _check("Ollama server running", health["running"])
    if health["models"]:
        console.print(f"  Models: {', '.join(health['models'][:5])}")

    # Check CLI tools
    tools_to_check = {
        "docker": "Docker",
        "kubectl": "Kubernetes CLI",
        "terraform": "Terraform",
        "ansible": "Ansible",
        "az": "Azure CLI",
        "gh": "GitHub CLI",
        "git": "Git",
        "helm": "Helm",
    }

    console.print()
    for cmd, name in tools_to_check.items():
        found = shutil.which(cmd) is not None
        _check(f"{name} ({cmd})", found)

    console.print()


def _check(label: str, ok: bool) -> None:
    icon = "[green]OK[/]" if ok else "[red]NOT FOUND[/]"
    console.print(f"  {icon} {label}")


# ─── Web UI ──────────────────────────────────────────────────────────────────


@app.command()
def ui(
    host: str = typer.Option("0.0.0.0", "--host", "-h", help="Host to bind to"),
    port: int = typer.Option(8000, "--port", "-p", help="Port to listen on"),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload on changes"),
) -> None:
    """Launch the web dashboard UI."""
    import uvicorn

    console.print(f"[bold blue]AgentForge Web UI[/] starting on http://localhost:{port}")
    console.print("[dim]Press Ctrl+C to stop[/]\n")
    uvicorn.run(
        "agentforge.web.app:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info",
    )


@app.command()
def server(
    host: str = typer.Option("0.0.0.0", "--host"),
    port: int = typer.Option(8000, "--port", "-p"),
) -> None:
    """Start the REST API server (no UI)."""
    import uvicorn

    console.print(f"[bold blue]AgentForge API[/] on http://localhost:{port}/docs")
    uvicorn.run("agentforge.api:app", host=host, port=port, log_level="info")


# ─── Version ─────────────────────────────────────────────────────────────────


@app.command()
def version() -> None:
    """Show version information."""
    console.print(f"[bold blue]AgentForge[/] v{__version__}")


if __name__ == "__main__":
    app()
