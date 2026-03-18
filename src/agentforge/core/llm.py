"""LLM provider interface with multiple backends: Ollama, OpenAI, Anthropic."""

from __future__ import annotations

import os
import time
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator

import httpx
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

    model: str = ""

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


# ─── Helper ──────────────────────────────────────────────────────────────────

def _extract(obj: Any, key: str, default: Any = None) -> Any:
    """Extract a value from either a Pydantic model or a dict."""
    val = getattr(obj, key, None)
    if val is not None:
        return val
    if isinstance(obj, dict):
        return obj.get(key, default)
    return default


# ─── Ollama Provider ─────────────────────────────────────────────────────────

class OllamaProvider(LLMProvider):
    """Ollama LLM provider with native tool calling support."""

    def __init__(
        self,
        model: str = "qwen3:4b",
        base_url: str = "http://localhost:11434",
        context_length: int = 8192,
        timeout: float = 120.0,
    ) -> None:
        self.model = model
        self.base_url = base_url
        self.context_length = context_length
        self.timeout = timeout
        self._client = ollama.AsyncClient(
            host=base_url,
            timeout=httpx.Timeout(timeout, connect=10.0),
        )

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

        msg = _extract(response, "message") or {}
        content = _extract(msg, "content") or ""

        tool_calls: list[ToolCall] = []
        raw_tool_calls = _extract(msg, "tool_calls")
        if raw_tool_calls:
            for tc in raw_tool_calls:
                fn = _extract(tc, "function") or {}
                tool_calls.append(ToolCall(
                    name=_extract(fn, "name") or "",
                    arguments=_extract(fn, "arguments") or {},
                ))

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            model=self.model,
            prompt_tokens=_extract(response, "prompt_eval_count") or 0,
            completion_tokens=_extract(response, "eval_count") or 0,
            total_tokens=(_extract(response, "prompt_eval_count") or 0) + (_extract(response, "eval_count") or 0),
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
            "options": {"temperature": temperature, "num_ctx": self.context_length},
        }
        if tools:
            call_kwargs["tools"] = tools

        stream = await self._client.chat(**call_kwargs)
        async for chunk in stream:
            content = _extract(_extract(chunk, "message") or {}, "content") or ""
            if content:
                yield content

    async def is_available(self) -> bool:
        try:
            await self._client.list()
            return True
        except Exception:
            return False


# ─── OpenAI-Compatible Provider (GPT-4, GPT-3.5, local servers) ─────────────

class OpenAIProvider(LLMProvider):
    """OpenAI API provider - works with GPT-4, GPT-3.5, Azure OpenAI, and any
    OpenAI-compatible server (vLLM, LiteLLM, Ollama OpenAI mode, etc.)."""

    def __init__(
        self,
        model: str = "gpt-4o",
        api_key: str = "",
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 120.0,
    ) -> None:
        self.model = model
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def _messages_payload(self, messages: list[Message]) -> list[dict[str, Any]]:
        payload = []
        for m in messages:
            msg: dict[str, Any] = {"role": m.role.value, "content": m.content}
            if m.tool_calls:
                msg["tool_calls"] = [
                    {"id": tc.id, "type": "function", "function": {"name": tc.name, "arguments": str(tc.arguments)}}
                    for tc in m.tool_calls
                ]
            if m.tool_result:
                msg = {"role": "tool", "tool_call_id": m.tool_result.tool_call_id, "content": m.tool_result.output}
            payload.append(msg)
        return payload

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        stream: bool = False,
        **kwargs: Any,
    ) -> LLMResponse:
        start = time.perf_counter()

        body: dict[str, Any] = {
            "model": self.model,
            "messages": self._messages_payload(messages),
            "temperature": temperature,
        }
        if tools:
            body["tools"] = tools

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()

        duration = (time.perf_counter() - start) * 1000
        choice = data.get("choices", [{}])[0]
        msg = choice.get("message", {})
        usage = data.get("usage", {})

        tool_calls: list[ToolCall] = []
        for tc in msg.get("tool_calls", []):
            fn = tc.get("function", {})
            import json
            try:
                args = json.loads(fn.get("arguments", "{}"))
            except json.JSONDecodeError:
                args = {}
            tool_calls.append(ToolCall(name=fn.get("name", ""), arguments=args))

        return LLMResponse(
            content=msg.get("content", "") or "",
            tool_calls=tool_calls,
            model=self.model,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            total_tokens=usage.get("total_tokens", 0),
            duration_ms=duration,
        )

    async def chat_stream(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": self._messages_payload(messages),
            "temperature": temperature,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=body,
            ) as resp:
                async for line in resp.aiter_lines():
                    if line.startswith("data: ") and line != "data: [DONE]":
                        import json
                        try:
                            chunk = json.loads(line[6:])
                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                        except json.JSONDecodeError:
                            pass

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(f"{self.base_url}/models", headers=self._headers())
                return resp.status_code == 200
        except Exception:
            return False


# ─── Anthropic Provider (Claude) ─────────────────────────────────────────────

class AnthropicProvider(LLMProvider):
    """Anthropic Claude API provider."""

    def __init__(
        self,
        model: str = "claude-sonnet-4-20250514",
        api_key: str = "",
        timeout: float = 120.0,
    ) -> None:
        self.model = model
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.base_url = "https://api.anthropic.com/v1"
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }

    async def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        stream: bool = False,
        **kwargs: Any,
    ) -> LLMResponse:
        start = time.perf_counter()

        # Separate system message
        system_msg = ""
        api_messages = []
        for m in messages:
            if m.role.value == "system":
                system_msg = m.content
            elif m.tool_result:
                api_messages.append({
                    "role": "user",
                    "content": [{"type": "tool_result", "tool_use_id": m.tool_result.tool_call_id, "content": m.tool_result.output}],
                })
            else:
                api_messages.append({"role": m.role.value, "content": m.content})

        body: dict[str, Any] = {
            "model": self.model,
            "messages": api_messages,
            "max_tokens": 4096,
            "temperature": temperature,
        }
        if system_msg:
            body["system"] = system_msg
        if tools:
            # Convert OpenAI tool format to Anthropic format
            anthropic_tools = []
            for t in tools:
                fn = t.get("function", {})
                anthropic_tools.append({
                    "name": fn.get("name", ""),
                    "description": fn.get("description", ""),
                    "input_schema": fn.get("parameters", {}),
                })
            body["tools"] = anthropic_tools

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/messages",
                headers=self._headers(),
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()

        duration = (time.perf_counter() - start) * 1000
        usage = data.get("usage", {})

        content = ""
        tool_calls: list[ToolCall] = []
        for block in data.get("content", []):
            if block.get("type") == "text":
                content += block.get("text", "")
            elif block.get("type") == "tool_use":
                tool_calls.append(ToolCall(
                    id=block.get("id", ""),
                    name=block.get("name", ""),
                    arguments=block.get("input", {}),
                ))

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            model=self.model,
            prompt_tokens=usage.get("input_tokens", 0),
            completion_tokens=usage.get("output_tokens", 0),
            total_tokens=usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
            duration_ms=duration,
        )

    async def chat_stream(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        # Simplified: use non-streaming and yield the result
        response = await self.chat(messages, tools, temperature)
        yield response.content

    async def is_available(self) -> bool:
        return bool(self.api_key)


# ─── Provider Factory ────────────────────────────────────────────────────────

def create_provider(
    provider: str = "ollama",
    model: str = "",
    api_key: str = "",
    base_url: str = "",
    **kwargs: Any,
) -> LLMProvider:
    """Create an LLM provider by name.

    Args:
        provider: Provider type - "ollama", "openai", "anthropic", "azure-openai"
        model: Model name (provider-specific)
        api_key: API key (for cloud providers)
        base_url: Custom base URL (for self-hosted or proxy)

    Examples:
        # Local Ollama
        llm = create_provider("ollama", model="qwen3:4b")

        # OpenAI
        llm = create_provider("openai", model="gpt-4o", api_key="sk-...")

        # Claude
        llm = create_provider("anthropic", model="claude-sonnet-4-20250514", api_key="sk-ant-...")

        # Azure OpenAI
        llm = create_provider("openai", model="gpt-4o", base_url="https://mycompany.openai.azure.com/openai/deployments/gpt-4o/", api_key="...")

        # Any OpenAI-compatible server (vLLM, LiteLLM, etc.)
        llm = create_provider("openai", model="local-model", base_url="http://localhost:8080/v1")
    """
    if provider == "ollama":
        return OllamaProvider(
            model=model or "qwen3:4b",
            base_url=base_url or "http://localhost:11434",
            **kwargs,
        )
    elif provider in ("openai", "azure-openai"):
        return OpenAIProvider(
            model=model or "gpt-4o",
            api_key=api_key,
            base_url=base_url or "https://api.openai.com/v1",
            **kwargs,
        )
    elif provider == "anthropic":
        return AnthropicProvider(
            model=model or "claude-sonnet-4-20250514",
            api_key=api_key,
            **kwargs,
        )
    else:
        raise ValueError(f"Unknown provider: {provider}. Use: ollama, openai, anthropic")
