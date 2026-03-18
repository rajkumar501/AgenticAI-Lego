"""Agent Manifest - the 'Dockerfile' for AI agents."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class AgentManifest(BaseModel):
    """Defines everything about a specialized agent - like a Dockerfile but for AI."""

    # Identity
    name: str
    display_name: str
    version: str = "1.0.0"
    description: str
    icon: str = "ri-robot-2-line"
    color: str = "#8b5cf6"
    tags: list[str] = Field(default_factory=list)
    category: str = "general"

    # LLM Configuration
    model: str = "qwen3:4b"
    temperature: float = 0.3
    max_iterations: int = 20
    context_length: int = 8192

    # Tool Selection
    tool_categories: list[str] = Field(default_factory=lambda: ["builtin"])
    tool_allowlist: list[str] = Field(default_factory=list)
    tool_denylist: list[str] = Field(default_factory=list)

    # Behavior
    system_prompt: str = ""
    require_confirmation: bool = True
    autonomous: bool = False
    max_autonomous_actions: int = 10

    # Hooks (Python module path for custom behavior)
    hooks_module: str | None = None

    # Auto-heal integration
    monitors: list[str] = Field(default_factory=list)
    playbooks: list[str] = Field(default_factory=list)

    # Capabilities declaration (what this agent can do)
    capabilities: list[str] = Field(default_factory=list)

    # Metadata
    author: str = "agentforge"
    license: str = "Apache-2.0"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    repository: str = ""

    @classmethod
    def from_yaml(cls, path: str) -> AgentManifest:
        """Load manifest from a YAML file."""
        from pathlib import Path
        import yaml

        content = Path(path).read_text()
        data = yaml.safe_load(content)
        return cls(**data)

    def to_yaml(self) -> str:
        """Serialize to YAML."""
        import yaml

        return yaml.dump(
            self.model_dump(exclude_defaults=True),
            default_flow_style=False,
            sort_keys=False,
        )
