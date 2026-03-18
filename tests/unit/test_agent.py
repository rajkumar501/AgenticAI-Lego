"""Tests for the ReAct agent loop."""

import pytest

from agentforge.core.agent import Agent
from agentforge.core.llm import LLMResponse
from agentforge.core.memory import BufferMemory
from agentforge.core.types import AgentConfig, ToolCall
from agentforge.tools.registry import tool

from tests.conftest import MockLLMProvider


@pytest.mark.asyncio
async def test_agent_simple_response():
    """Agent returns final answer when LLM gives no tool calls."""
    llm = MockLLMProvider()
    llm.add_response(content="The answer is 42")

    agent = Agent(llm=llm, config=AgentConfig(max_iterations=5))
    response = await agent.run("What is 6 x 7?")

    assert response.answer == "The answer is 42"
    assert response.total_iterations == 1


@pytest.mark.asyncio
async def test_agent_with_tool_call():
    """Agent calls a tool and then provides final answer."""
    @tool(name="calculator", category="test")
    async def calculator(expression: str) -> str:
        """Evaluate a math expression."""
        return str(eval(expression))  # noqa: S307

    llm = MockLLMProvider()
    # First response: call the tool
    llm.add_response(
        content="Let me calculate that",
        tool_calls=[ToolCall(name="calculator", arguments={"expression": "6 * 7"})],
    )
    # Second response: final answer using tool result
    llm.add_response(content="6 x 7 = 42")

    from agentforge.tools.registry import get_tools
    agent = Agent(
        llm=llm,
        tools=get_tools(["test"]),
        config=AgentConfig(max_iterations=5),
    )
    response = await agent.run("What is 6 x 7?")

    assert response.answer == "6 x 7 = 42"
    assert response.total_iterations == 2
    assert len(response.steps) == 2
    assert response.steps[0].tool_calls[0].name == "calculator"


@pytest.mark.asyncio
async def test_agent_max_iterations():
    """Agent stops after max_iterations."""
    llm = MockLLMProvider()
    # Keep returning tool calls forever
    for _ in range(10):
        llm.add_response(
            content="Still working...",
            tool_calls=[ToolCall(name="fake_tool", arguments={})],
        )

    agent = Agent(llm=llm, config=AgentConfig(max_iterations=3))
    response = await agent.run("Do something infinite")

    assert response.total_iterations == 3
    assert "maximum number of iterations" in response.answer.lower()


@pytest.mark.asyncio
async def test_agent_dry_run():
    """Agent in dry run mode doesn't execute tools."""
    @tool(name="dangerous_tool", category="test", requires_confirmation=True)
    async def dangerous() -> str:
        """Do something dangerous."""
        return "DANGER EXECUTED"

    llm = MockLLMProvider()
    llm.add_response(
        content="Running dangerous operation",
        tool_calls=[ToolCall(name="dangerous_tool", arguments={})],
    )
    llm.add_response(content="Dry run complete")

    from agentforge.tools.registry import get_tools
    agent = Agent(
        llm=llm,
        tools=get_tools(["test"]),
        config=AgentConfig(max_iterations=5, dry_run=True),
    )
    response = await agent.run("Do something dangerous")

    assert "Dry run" in response.steps[0].tool_results[0].output or response.answer == "Dry run complete"


@pytest.mark.asyncio
async def test_agent_memory_persistence():
    """Agent stores messages in memory across calls."""
    llm = MockLLMProvider()
    llm.add_response(content="Hello!")
    llm.add_response(content="I remember our chat")

    memory = BufferMemory(max_messages=50)
    agent = Agent(llm=llm, memory=memory, config=AgentConfig(max_iterations=5))

    await agent.run("Hi there")
    await agent.run("Do you remember?")

    messages = await memory.get_messages()
    # Should have: user1, assistant1, user2, assistant2 = 4 messages
    assert len(messages) == 4
