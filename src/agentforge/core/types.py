"""Shared Pydantic models - the data contracts every component relies on."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class Role(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ToolCall(BaseModel):
    """A request from the LLM to invoke a tool."""

    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    """The output of a tool execution."""

    tool_call_id: str
    name: str
    success: bool = True
    output: str = ""
    error: str | None = None
    duration_ms: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class Message(BaseModel):
    """A single message in the conversation."""

    role: Role
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_result: ToolResult | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_ollama(self) -> dict[str, Any]:
        """Convert to Ollama message format."""
        msg: dict[str, Any] = {"role": self.role.value, "content": self.content}
        if self.tool_calls:
            msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.name, "arguments": tc.arguments},
                }
                for tc in self.tool_calls
            ]
        if self.tool_result:
            msg["role"] = "tool"
            msg["content"] = self.tool_result.output if self.tool_result.success else (self.tool_result.error or "")
        return msg


class StepResult(BaseModel):
    """Result of a single agent think-act-observe cycle."""

    thought: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_results: list[ToolResult] = Field(default_factory=list)
    final_answer: str | None = None
    raw_response: str = ""


class AgentResponse(BaseModel):
    """Final response from the agent after completing a task."""

    answer: str
    steps: list[StepResult] = Field(default_factory=list)
    total_iterations: int = 0
    total_tokens: int = 0
    duration_ms: float = 0.0
    model: str = ""


class ModelInfo(BaseModel):
    """Information about an Ollama model."""

    name: str
    size_bytes: int = 0
    parameter_size: str = ""
    quantization: str = ""
    family: str = ""
    supports_tools: bool = False
    modified_at: datetime | None = None
    digest: str = ""

    @property
    def size_gb(self) -> float:
        return round(self.size_bytes / (1024**3), 2)


class AgentConfig(BaseModel):
    """Runtime configuration for an agent instance."""

    model: str = "llama3.1:8b"
    temperature: float = 0.7
    max_iterations: int = 15
    tool_categories: list[str] = Field(default_factory=lambda: ["builtin"])
    system_prompt: str | None = None
    require_confirmation: bool = True
    dry_run: bool = False
    context_length: int = 8192
    stream: bool = True
