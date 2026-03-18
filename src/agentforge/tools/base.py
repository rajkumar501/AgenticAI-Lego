"""Base tool class and result types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ToolExecutionError(Exception):
    """Raised when a tool fails to execute."""


class BaseTool(ABC):
    """Abstract base for all tools."""

    name: str
    description: str
    category: str
    parameters_schema: dict[str, Any]
    requires_confirmation: bool = False
    timeout: int = 30

    @abstractmethod
    async def execute(self, **kwargs: Any) -> str:
        """Execute the tool and return string output."""
        ...

    def to_ollama_schema(self) -> dict[str, Any]:
        """Convert to Ollama tool-calling format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }
