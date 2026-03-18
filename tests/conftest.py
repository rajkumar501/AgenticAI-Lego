"""Shared test fixtures for AgentForge."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest

from agentforge.core.llm import LLMProvider, LLMResponse
from agentforge.core.memory import BufferMemory
from agentforge.core.types import AgentConfig, Message, ToolCall
from agentforge.tools.registry import RegisteredTool, clear_registry


class MockLLMProvider(LLMProvider):
    """Mock LLM that returns predefined responses."""

    def __init__(self, responses: list[LLMResponse] | None = None) -> None:
        self.model = "mock-model"
        self.responses = responses or []
        self._call_index = 0
        self.calls: list[dict[str, Any]] = []

    def add_response(self, content: str = "", tool_calls: list[ToolCall] | None = None) -> None:
        self.responses.append(
            LLMResponse(
                content=content,
                tool_calls=tool_calls or [],
                model=self.model,
            )
        )

    async def chat(self, messages, tools=None, temperature=0.7, stream=False, **kwargs):
        self.calls.append({"messages": messages, "tools": tools, "temperature": temperature})
        if self._call_index < len(self.responses):
            resp = self.responses[self._call_index]
            self._call_index += 1
            return resp
        return LLMResponse(content="No more mock responses", model=self.model)

    async def chat_stream(self, messages, tools=None, temperature=0.7, **kwargs):
        response = await self.chat(messages, tools, temperature)
        yield response.content

    async def is_available(self) -> bool:
        return True


@pytest.fixture
def mock_llm():
    """Return a fresh MockLLMProvider."""
    return MockLLMProvider()


@pytest.fixture
def buffer_memory():
    """Return a fresh BufferMemory."""
    return BufferMemory(max_messages=50)


@pytest.fixture
def agent_config():
    """Return default agent config for testing."""
    return AgentConfig(
        model="mock-model",
        max_iterations=5,
        require_confirmation=False,
        dry_run=False,
    )


@pytest.fixture(autouse=True)
def clean_registry():
    """Clear the tool registry before each test."""
    clear_registry()
    yield
    clear_registry()
