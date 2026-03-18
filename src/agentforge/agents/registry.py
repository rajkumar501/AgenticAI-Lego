"""Agent Registry - Docker Hub for AI agents."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import structlog

from agentforge.agents.manifest import AgentManifest

logger = structlog.get_logger()

# Built-in agent definitions (registered at import time)
_BUILTIN_AGENTS: dict[str, AgentManifest] = {}

# Default search paths for YAML manifests
_DEFAULT_PATHS = [
    Path(__file__).parent.parent.parent.parent / "config" / "agents",
    Path("~/.agentforge/agents").expanduser(),
    Path("config/agents"),
]


class AgentRegistry:
    """Registry of agent manifests - discover, browse, deploy."""

    def __init__(self, search_paths: list[Path] | None = None) -> None:
        self._agents: dict[str, AgentManifest] = {}
        self._search_paths = search_paths or _DEFAULT_PATHS
        self._discovered = False

    def discover(self) -> None:
        """Scan directories for agent manifests and register built-ins."""
        # Register built-in agents first
        for name, manifest in _BUILTIN_AGENTS.items():
            self._agents[name] = manifest

        # Scan YAML files
        for path in self._search_paths:
            if not path.exists():
                continue
            for yaml_file in path.glob("*.yaml"):
                try:
                    manifest = AgentManifest.from_yaml(str(yaml_file))
                    self._agents[manifest.name] = manifest
                    logger.debug("agent_discovered", name=manifest.name, source=str(yaml_file))
                except Exception as e:
                    logger.warning("agent_manifest_error", file=str(yaml_file), error=str(e))

            for yml_file in path.glob("*.yml"):
                try:
                    manifest = AgentManifest.from_yaml(str(yml_file))
                    self._agents[manifest.name] = manifest
                except Exception:
                    pass

        self._discovered = True
        logger.info("registry_discovered", total_agents=len(self._agents))

    def _ensure_discovered(self) -> None:
        if not self._discovered:
            self.discover()

    def list_agents(
        self,
        tags: list[str] | None = None,
        category: str | None = None,
    ) -> list[AgentManifest]:
        """List agents, optionally filtered by tags or category."""
        self._ensure_discovered()
        agents = list(self._agents.values())

        if tags:
            agents = [a for a in agents if any(t in a.tags for t in tags)]
        if category:
            agents = [a for a in agents if a.category == category]

        return sorted(agents, key=lambda a: a.name)

    def get_agent(self, name: str) -> AgentManifest | None:
        """Get a specific agent manifest by name."""
        self._ensure_discovered()
        return self._agents.get(name)

    def register(self, manifest: AgentManifest) -> None:
        """Register a new agent manifest."""
        self._agents[manifest.name] = manifest
        logger.info("agent_registered", name=manifest.name)

    def unregister(self, name: str) -> bool:
        """Remove an agent from the registry."""
        if name in self._agents:
            del self._agents[name]
            return True
        return False

    @property
    def count(self) -> int:
        self._ensure_discovered()
        return len(self._agents)

    def search(self, query: str) -> list[AgentManifest]:
        """Search agents by name, description, or tags."""
        self._ensure_discovered()
        q = query.lower()
        results = []
        for agent in self._agents.values():
            if (
                q in agent.name.lower()
                or q in agent.display_name.lower()
                or q in agent.description.lower()
                or any(q in t for t in agent.tags)
            ):
                results.append(agent)
        return results


def register_builtin(manifest: AgentManifest) -> None:
    """Register a built-in agent (called from agents/builtin/)."""
    _BUILTIN_AGENTS[manifest.name] = manifest
