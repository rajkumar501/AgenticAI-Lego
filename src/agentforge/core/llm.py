"""LLM provider interface with Ollama as the primary backend."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator

import ollama
from pydantic import BaseModel

from agentforge.core.types import Message, ToolCall


class LLMResponse(BaseModel):
    """Structured response from an LLM provider."""

    content: str = ""
    tool_calls: list[ToolCall] = []
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: float = 0.0


class LLMProvider(ABC):
    """Abstract base for LLM providers."""

    @abstractmethod
    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        stream: bool = False,
        **kwargs: Any,
    ) -> LLMResponse: ...

    @abstractmethod
    async def chat_stream(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> AsyncIterator[str]: ...

    @abstractmethod
    async def is_available(self) -> bool: ...


class OllamaProvider(LLMProvider):
    """Ollama LLM provider with native tool calling support."""

    def __init__(
        self,
        model: str = "llama3.1:8b",
        base_url: str = "http://localhost:11434",
        context_length: int = 8192,
    ) -> None:
        self.model = model
        self.base_url = base_url
        self.context_length = context_length
        self._client = ollama.AsyncClient(host=base_url)

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        stream: bool = False,
        **kwargs: Any,
    ) -> LLMResponse:
        start = time.perf_counter()

        ollama_messages = [m.to_ollama() for m in messages]

        call_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": ollama_messages,
            "options": {
                "temperature": temperature,
                "num_ctx": self.context_length,
            },
        }
        if tools:
            call_kwargs["tools"] = tools

        response = await self._client.chat(**call_kwargs)

        duration = (time.perf_counter() - start) * 1000

        # Extract message - supports both Pydantic objects and dicts
        msg = getattr(response, "message", None) or (response.get("message", {}) if isinstance(response, dict) else {})

        # Extract content
        content = getattr(msg, "content", "") or (msg.get("content", "") if isinstance(msg, dict) else "")

        # Extract tool calls
        tool_calls: list[ToolCall] = []
        raw_tool_calls = getattr(msg, "tool_calls", None) or (msg.get("tool_calls") if isinstance(msg, dict) else None)
        if raw_tool_calls:
            for tc in raw_tool_calls:
                fn = getattr(tc, "function", None) or (tc.get("function", {}) if isinstance(tc, dict) else {})
                tc_name = getattr(fn, "name", "") or (fn.get("name", "") if isinstance(fn, dict) else "")
                tc_args = getattr(fn, "arguments", {}) or (fn.get("arguments", {}) if isinstance(fn, dict) else {})
                tool_calls.append(ToolCall(name=tc_name, arguments=tc_args))

        # Extract token counts
        def _get(obj: Any, key: str, default: int = 0) -> int:
            return getattr(obj, key, default) or (obj.get(key, default) if isinstance(obj, dict) else default)

        prompt_tokens = _get(response, "prompt_eval_count", 0)
        completion_tokens = _get(response, "eval_count", 0)

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            model=self.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            duration_ms=duration,
        )

    async def chat_stream(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        ollama_messages = [m.to_ollama() for m in messages]

        call_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": ollama_messages,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_ctx": self.context_length,
            },
        }
        if tools:
            call_kwargs["tools"] = tools

        stream = await self._client.chat(**call_kwargs)
        async for chunk in stream:
            msg = getattr(chunk, "message", None) or (chunk.get("message", {}) if isinstance(chunk, dict) else {})
            content = getattr(msg, "content", "") or (msg.get("content", "") if isinstance(msg, dict) else "")
            if content:
                yield content

    async def is_available(self) -> bool:
        try:
            await self._client.list()
            return True
        except Exception:
            return False
