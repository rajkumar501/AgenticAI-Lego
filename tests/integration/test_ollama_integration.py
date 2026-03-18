"""Integration tests requiring a running Ollama instance."""

import pytest

from agentforge.core.agent import Agent
from agentforge.core.llm import OllamaProvider
from agentforge.core.memory import BufferMemory
from agentforge.core.types import AgentConfig
from agentforge.ollama import OllamaManager


@pytest.fixture
async def ollama_check():
    """Skip tests if Ollama is not running."""
    manager = OllamaManager()
    if not await manager.is_running():
        pytest.skip("Ollama server is not running")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_ollama_health_check(ollama_check):
    manager = OllamaManager()
    health = await manager.health_check()
    assert health["installed"]
    assert health["running"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_ollama_list_models(ollama_check):
    manager = OllamaManager()
    models = await manager.list_models()
    assert isinstance(models, list)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_simple_chat(ollama_check):
    """Test basic chat without tools."""
    llm = OllamaProvider(model="llama3.1:8b")
    agent = Agent(
        llm=llm,
        memory=BufferMemory(),
        config=AgentConfig(model="llama3.1:8b", max_iterations=3),
    )

    response = await agent.run("What is 2 + 2? Reply with just the number.")
    assert response.answer
    assert response.total_iterations >= 1
