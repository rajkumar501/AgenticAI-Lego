"""Tests for core types."""

from agentforge.core.types import (
    AgentConfig,
    AgentResponse,
    Message,
    ModelInfo,
    Role,
    StepResult,
    ToolCall,
    ToolResult,
)


def test_message_creation():
    msg = Message(role=Role.USER, content="Hello")
    assert msg.role == Role.USER
    assert msg.content == "Hello"
    assert msg.tool_calls == []
    assert msg.tool_result is None


def test_message_to_ollama():
    msg = Message(role=Role.USER, content="test")
    ollama_msg = msg.to_ollama()
    assert ollama_msg["role"] == "user"
    assert ollama_msg["content"] == "test"


def test_message_with_tool_calls_to_ollama():
    tc = ToolCall(name="docker_ps", arguments={"all": True})
    msg = Message(role=Role.ASSISTANT, content="", tool_calls=[tc])
    ollama_msg = msg.to_ollama()
    assert len(ollama_msg["tool_calls"]) == 1
    assert ollama_msg["tool_calls"][0]["function"]["name"] == "docker_ps"


def test_tool_call_default_id():
    tc = ToolCall(name="test_tool")
    assert len(tc.id) == 12
    assert tc.arguments == {}


def test_tool_result():
    result = ToolResult(
        tool_call_id="abc123",
        name="test",
        success=True,
        output="done",
        duration_ms=42.5,
    )
    assert result.success
    assert result.output == "done"


def test_step_result_with_final_answer():
    step = StepResult(final_answer="The result is 42")
    assert step.final_answer == "The result is 42"
    assert step.tool_calls == []


def test_agent_response():
    resp = AgentResponse(
        answer="Done",
        total_iterations=3,
        duration_ms=1234.5,
        model="llama3.1:8b",
    )
    assert resp.answer == "Done"
    assert resp.total_iterations == 3


def test_model_info_size_gb():
    info = ModelInfo(name="llama3.1:8b", size_bytes=4_831_838_208)
    assert info.size_gb == 4.5


def test_agent_config_defaults():
    config = AgentConfig()
    assert config.model == "llama3.1:8b"
    assert config.max_iterations == 15
    assert config.require_confirmation is True
    assert config.dry_run is False
