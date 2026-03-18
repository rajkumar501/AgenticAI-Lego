"""Ollama server and model lifecycle management."""

from __future__ import annotations

import asyncio
import shutil
from typing import Any, Callable

import ollama

from agentforge.core.types import ModelInfo


class OllamaManager:
    """Manages the Ollama server lifecycle and model inventory."""

    def __init__(self, base_url: str = "http://localhost:11434") -> None:
        self.base_url = base_url
        self._client = ollama.AsyncClient(host=base_url)

    async def is_installed(self) -> bool:
        """Check if Ollama CLI is installed."""
        return shutil.which("ollama") is not None

    async def is_running(self) -> bool:
        """Check if the Ollama server is running."""
        try:
            await self._client.list()
            return True
        except Exception:
            return False

    async def start_server(self) -> bool:
        """Start the Ollama server in the background."""
        if await self.is_running():
            return True

        proc = await asyncio.create_subprocess_exec(
            "ollama", "serve",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        # Wait briefly for startup
        for _ in range(10):
            await asyncio.sleep(1)
            if await self.is_running():
                return True
        return False

    async def ensure_running(self) -> bool:
        """Ensure Ollama is installed and running, starting if needed."""
        if not await self.is_installed():
            return False
        if await self.is_running():
            return True
        return await self.start_server()

    async def list_models(self) -> list[ModelInfo]:
        """List all locally available models."""
        response = await self._client.list()
        models = []
        model_list = response.models if hasattr(response, "models") else response.get("models", [])
        for m in model_list:
            # Support both Pydantic model objects and dicts
            if hasattr(m, "model"):
                details = m.details if hasattr(m, "details") else None
                models.append(
                    ModelInfo(
                        name=m.model,
                        size_bytes=m.size if hasattr(m, "size") else 0,
                        parameter_size=details.parameter_size if details else "",
                        quantization=details.quantization_level if details else "",
                        family=details.family if details else "",
                        digest=m.digest if hasattr(m, "digest") else "",
                        modified_at=m.modified_at if hasattr(m, "modified_at") else None,
                    )
                )
            else:
                details = m.get("details", {})
                models.append(
                    ModelInfo(
                        name=m.get("name", ""),
                        size_bytes=m.get("size", 0),
                        parameter_size=details.get("parameter_size", ""),
                        quantization=details.get("quantization_level", ""),
                        family=details.get("family", ""),
                        digest=m.get("digest", ""),
                        modified_at=m.get("modified_at"),
                    )
                )
        return models

    async def pull_model(
        self,
        model: str,
        on_progress: Callable[[float, str], None] | None = None,
    ) -> None:
        """Pull a model from the Ollama registry.

        Args:
            model: Model name (e.g. 'llama3.1:8b', 'qwen3:14b')
            on_progress: Callback(percent, status) for progress reporting
        """
        stream = await self._client.pull(model, stream=True)
        async for progress in stream:
            if on_progress:
                total = getattr(progress, "total", 0) or (progress.get("total", 0) if isinstance(progress, dict) else 0)
                completed = getattr(progress, "completed", 0) or (progress.get("completed", 0) if isinstance(progress, dict) else 0)
                percent = (completed / total * 100) if total > 0 else 0
                status = getattr(progress, "status", "") or (progress.get("status", "") if isinstance(progress, dict) else "")
                on_progress(percent, status)

    async def remove_model(self, model: str) -> None:
        """Remove a locally stored model."""
        await self._client.delete(model)

    async def model_info(self, model: str) -> dict[str, Any]:
        """Get detailed information about a model."""
        return await self._client.show(model)

    async def has_model(self, model: str) -> bool:
        """Check if a specific model is available locally."""
        models = await self.list_models()
        model_names = {m.name for m in models}
        # Check both exact match and without tag
        return model in model_names or any(
            m.name.startswith(model.split(":")[0]) for m in models
        )

    async def health_check(self) -> dict[str, Any]:
        """Comprehensive health check."""
        result: dict[str, Any] = {
            "installed": await self.is_installed(),
            "running": False,
            "models": [],
            "errors": [],
        }

        if not result["installed"]:
            result["errors"].append("Ollama is not installed. Visit https://ollama.ai to install.")
            return result

        result["running"] = await self.is_running()
        if not result["running"]:
            result["errors"].append("Ollama server is not running. Run 'ollama serve' to start.")
            return result

        try:
            models = await self.list_models()
            result["models"] = [m.name for m in models]
        except Exception as e:
            result["errors"].append(f"Failed to list models: {e}")

        return result
