"""Core agent engine - ReAct loop, LLM providers, memory, and planning."""

from agentforge.core.types import AgentResponse, Message, ToolCall, ToolResult

__all__ = ["AgentResponse", "Message", "ToolCall", "ToolResult"]


def __getattr__(name: str):
    if name == "Agent":
        from agentforge.core.agent import Agent
        return Agent
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
