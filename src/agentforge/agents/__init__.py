"""Agent Pool - registry, manifests, factory, and specialized agents."""

from agentforge.agents.manifest import AgentManifest
from agentforge.agents.registry import AgentRegistry
from agentforge.agents.factory import create_agent_from_manifest

__all__ = ["AgentManifest", "AgentRegistry", "create_agent_from_manifest"]
