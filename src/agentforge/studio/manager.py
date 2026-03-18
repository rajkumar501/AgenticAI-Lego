"""LLM Studio - customize, create, and release Ollama models.

This is the model customization layer. Users can:
1. Create custom models with Modelfiles (system prompts, parameters, adapters)
2. Merge/layer models (e.g., base model + custom system prompt + temperature)
3. Publish models to the local Ollama registry
4. Share Modelfile recipes
5. Benchmark models against eval datasets
6. Manage model lifecycle (versioning, deprecation)
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import structlog

from agentforge.core.types import ModelInfo
from agentforge.ollama import OllamaManager

logger = structlog.get_logger()


class ModelRecipe(object):
    """A recipe for creating a custom Ollama model via Modelfile."""

    def __init__(
        self,
        name: str,
        base_model: str = "llama3.1:8b",
        system_prompt: str = "",
        temperature: float = 0.7,
        context_length: int = 8192,
        stop_tokens: list[str] | None = None,
        template: str = "",
        adapter_path: str = "",
        license_text: str = "",
        parameters: dict[str, Any] | None = None,
    ) -> None:
        self.name = name
        self.base_model = base_model
        self.system_prompt = system_prompt
        self.temperature = temperature
        self.context_length = context_length
        self.stop_tokens = stop_tokens or []
        self.template = template
        self.adapter_path = adapter_path
        self.license_text = license_text
        self.parameters = parameters or {}

    def to_modelfile(self) -> str:
        """Generate an Ollama Modelfile from this recipe."""
        lines = [f"FROM {self.base_model}"]

        if self.adapter_path:
            lines.append(f"ADAPTER {self.adapter_path}")

        if self.template:
            lines.append(f'TEMPLATE """{self.template}"""')

        if self.system_prompt:
            lines.append(f'SYSTEM """{self.system_prompt}"""')

        lines.append(f"PARAMETER temperature {self.temperature}")
        lines.append(f"PARAMETER num_ctx {self.context_length}")

        for token in self.stop_tokens:
            lines.append(f'PARAMETER stop "{token}"')

        for key, value in self.parameters.items():
            lines.append(f"PARAMETER {key} {value}")

        if self.license_text:
            lines.append(f'LICENSE """{self.license_text}"""')

        return "\n".join(lines)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelRecipe:
        return cls(**data)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "base_model": self.base_model,
            "system_prompt": self.system_prompt,
            "temperature": self.temperature,
            "context_length": self.context_length,
            "stop_tokens": self.stop_tokens,
            "template": self.template,
            "adapter_path": self.adapter_path,
            "parameters": self.parameters,
        }


class ModelStudio:
    """LLM Studio - create, customize, benchmark, and release models."""

    def __init__(self, ollama: OllamaManager | None = None) -> None:
        self.ollama = ollama or OllamaManager()
        self._recipes_dir = Path("~/.agentforge/recipes").expanduser()
        self._recipes_dir.mkdir(parents=True, exist_ok=True)

    # ─── Model Creation ──────────────────────────────────────────────────────

    async def create_model(self, recipe: ModelRecipe, on_progress: Any = None) -> str:
        """Create a custom Ollama model from a recipe.

        This generates a Modelfile and runs `ollama create`.
        """
        modelfile_content = recipe.to_modelfile()

        # Save Modelfile
        modelfile_path = self._recipes_dir / f"{recipe.name}.Modelfile"
        modelfile_path.write_text(modelfile_content)

        # Create model via Ollama CLI
        proc = await asyncio.create_subprocess_exec(
            "ollama", "create", recipe.name, "-f", str(modelfile_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            error = stderr.decode()
            logger.error("model_create_failed", name=recipe.name, error=error)
            raise RuntimeError(f"Failed to create model: {error}")

        # Save recipe metadata
        recipe_meta = self._recipes_dir / f"{recipe.name}.json"
        recipe_meta.write_text(json.dumps(recipe.to_dict(), indent=2))

        logger.info("model_created", name=recipe.name, base=recipe.base_model)
        return stdout.decode().strip()

    async def create_agent_model(
        self,
        agent_name: str,
        base_model: str = "llama3.1:8b",
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> str:
        """Quick helper: create a model optimized for a specific agent type."""
        recipe = ModelRecipe(
            name=f"agentforge-{agent_name}",
            base_model=base_model,
            system_prompt=system_prompt,
            temperature=temperature,
            context_length=8192,
        )
        return await self.create_model(recipe)

    # ─── Recipe Management ───────────────────────────────────────────────────

    def list_recipes(self) -> list[dict[str, Any]]:
        """List all saved model recipes."""
        recipes = []
        for meta_file in self._recipes_dir.glob("*.json"):
            try:
                data = json.loads(meta_file.read_text())
                recipes.append(data)
            except Exception:
                pass
        return recipes

    def get_recipe(self, name: str) -> ModelRecipe | None:
        """Load a saved recipe by name."""
        meta_file = self._recipes_dir / f"{name}.json"
        if meta_file.exists():
            data = json.loads(meta_file.read_text())
            return ModelRecipe.from_dict(data)
        return None

    def save_recipe(self, recipe: ModelRecipe) -> None:
        """Save a recipe for later use."""
        meta_file = self._recipes_dir / f"{recipe.name}.json"
        meta_file.write_text(json.dumps(recipe.to_dict(), indent=2))

    def delete_recipe(self, name: str) -> bool:
        """Delete a saved recipe."""
        meta_file = self._recipes_dir / f"{name}.json"
        modelfile = self._recipes_dir / f"{name}.Modelfile"
        deleted = False
        if meta_file.exists():
            meta_file.unlink()
            deleted = True
        if modelfile.exists():
            modelfile.unlink()
            deleted = True
        return deleted

    def export_recipe(self, name: str) -> str:
        """Export a recipe as a shareable Modelfile string."""
        modelfile = self._recipes_dir / f"{name}.Modelfile"
        if modelfile.exists():
            return modelfile.read_text()
        recipe = self.get_recipe(name)
        if recipe:
            return recipe.to_modelfile()
        raise FileNotFoundError(f"Recipe '{name}' not found")

    # ─── Model Lifecycle ─────────────────────────────────────────────────────

    async def list_models(self) -> list[ModelInfo]:
        """List all locally available models."""
        return await self.ollama.list_models()

    async def delete_model(self, name: str) -> None:
        """Remove a model from the local Ollama registry."""
        await self.ollama.remove_model(name)

    async def copy_model(self, source: str, destination: str) -> str:
        """Copy/alias a model."""
        proc = await asyncio.create_subprocess_exec(
            "ollama", "cp", source, destination,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"Failed to copy model: {stderr.decode()}")
        return stdout.decode().strip()

    # ─── Benchmarking ────────────────────────────────────────────────────────

    async def benchmark_model(
        self,
        model: str,
        prompts: list[str],
    ) -> dict[str, Any]:
        """Benchmark a model's speed and quality on a set of prompts."""
        from agentforge.core.llm import OllamaProvider
        from agentforge.core.types import Message, Role
        import time

        llm = OllamaProvider(model=model)
        results = []

        for prompt in prompts:
            messages = [Message(role=Role.USER, content=prompt)]
            start = time.perf_counter()
            try:
                response = await llm.chat(messages)
                duration = (time.perf_counter() - start) * 1000
                results.append({
                    "prompt": prompt[:100],
                    "output_length": len(response.content),
                    "duration_ms": round(duration, 1),
                    "tokens": response.total_tokens,
                    "tokens_per_second": round(response.completion_tokens / (duration / 1000), 1) if duration > 0 else 0,
                })
            except Exception as e:
                results.append({
                    "prompt": prompt[:100],
                    "error": str(e),
                    "duration_ms": (time.perf_counter() - start) * 1000,
                })

        total_tokens = sum(r.get("tokens", 0) for r in results)
        avg_duration = sum(r.get("duration_ms", 0) for r in results) / len(results) if results else 0
        avg_tps = sum(r.get("tokens_per_second", 0) for r in results) / len(results) if results else 0

        return {
            "model": model,
            "total_prompts": len(prompts),
            "avg_duration_ms": round(avg_duration, 1),
            "avg_tokens_per_second": round(avg_tps, 1),
            "total_tokens": total_tokens,
            "results": results,
        }
