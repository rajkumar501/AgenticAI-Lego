"""Agent Factory - turns manifests into live Agent instances."""

from __future__ import annotations

import importlib
from typing import Any

import structlog

from agentforge.agents.manifest import AgentManifest
from agentforge.config.settings import Settings
from agentforge.core.agent import Agent
from agentforge.core.llm import OllamaProvider
from agentforge.core.memory import BufferMemory, Memory
from agentforge.core.types import AgentConfig
from agentforge.tools.registry import get_tools

logger = structlog.get_logger()


async def create_agent_from_manifest(
    manifest: AgentManifest,
    memory: Memory | None = None,
    settings: Settings | None = None,
    config_overrides: dict[str, Any] | None = None,
) -> Agent:
    """Build a fully configured Agent from a manifest definition.

    This is the bridge between the manifest system and the core Agent class.
    The specialization comes entirely from configuration - no subclassing.
    """
    settings = settings or Settings()

    # 1. Import tool categories to trigger registration
    for cat in manifest.tool_categories:
        try:
            importlib.import_module(f"agentforge.tools.{cat}")
        except ImportError:
            if cat == "builtin":
                import agentforge.tools.builtin  # noqa: F401
            logger.warning("tool_category_not_found", category=cat)

    # 2. Get and filter tools
    tools = get_tools(manifest.tool_categories)

    if manifest.tool_allowlist:
        tools = [t for t in tools if t.name in manifest.tool_allowlist]
    if manifest.tool_denylist:
        tools = [t for t in tools if t.name not in manifest.tool_denylist]

    # 3. Build LLM provider
    model = manifest.model
    if config_overrides and "model" in config_overrides:
        model = config_overrides["model"]

    llm = OllamaProvider(
        model=model,
        base_url=settings.ollama_host,
        context_length=manifest.context_length,
    )

    # 4. Build agent config
    config = AgentConfig(
        model=model,
        temperature=manifest.temperature,
        max_iterations=manifest.max_iterations,
        tool_categories=manifest.tool_categories,
        system_prompt=manifest.system_prompt or None,
        require_confirmation=manifest.require_confirmation,
        dry_run=config_overrides.get("dry_run", False) if config_overrides else False,
    )

    # 5. Create agent
    agent = Agent(
        llm=llm,
        tools=tools,
        memory=memory or BufferMemory(max_messages=100),
        config=config,
    )

    # 6. Load and attach hooks if specified
    if manifest.hooks_module:
        try:
            hooks = importlib.import_module(manifest.hooks_module)
            if hasattr(hooks, "on_tool_start"):
                agent.on_tool_start = hooks.on_tool_start
            if hasattr(hooks, "on_tool_end"):
                agent.on_tool_end = hooks.on_tool_end
            if hasattr(hooks, "on_confirm"):
                agent.on_confirm = hooks.on_confirm
            if hasattr(hooks, "setup"):
                await hooks.setup(agent, manifest)
            logger.info("hooks_loaded", module=manifest.hooks_module)
        except ImportError:
            logger.warning("hooks_module_not_found", module=manifest.hooks_module)

    logger.info(
        "agent_created",
        name=manifest.name,
        model=model,
        tools=len(tools),
    )

    return agent
