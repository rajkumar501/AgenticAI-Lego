"""Application settings via pydantic-settings with layered configuration."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """AgentForge configuration - loaded from env vars, .env file, and TOML profiles."""

    model_config = SettingsConfigDict(
        env_prefix="AGENTFORGE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Ollama ---
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen3:4b"
    ollama_temperature: float = 0.7
    ollama_context_length: int = 8192

    # --- Agent ---
    agent_max_iterations: int = 15
    agent_tool_categories: list[str] = ["builtin"]
    agent_require_confirmation: bool = True
    agent_dry_run: bool = False
    agent_stream: bool = True

    # --- Azure ---
    azure_subscription_id: str | None = None
    azure_tenant_id: str | None = None
    azure_default_region: str = "eastus"

    # --- DevOps ---
    docker_host: str = "unix:///var/run/docker.sock"
    kubernetes_context: str | None = None
    terraform_workspace: str = "default"

    # --- Enterprise ---
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_from: str | None = None
    smtp_password: SecretStr | None = None

    # --- Security ---
    sandbox_mode: bool = True

    # --- Paths ---
    data_dir: str = "~/.agentforge"
    memory_db: str = "~/.agentforge/memory.db"

    def get_data_path(self) -> Path:
        path = Path(self.data_dir).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path


def load_profile(profile_name: str) -> dict[str, Any]:
    """Load a TOML profile and return settings overrides."""
    profile_paths = [
        Path(f"config/profiles/{profile_name}.toml"),
        Path(f"~/.agentforge/profiles/{profile_name}.toml").expanduser(),
    ]

    for path in profile_paths:
        if path.exists():
            import tomllib
            with open(path, "rb") as f:
                data = tomllib.load(f)
            # Flatten nested config into env-compatible keys
            flat: dict[str, Any] = {}
            for section, values in data.items():
                if isinstance(values, dict):
                    for key, val in values.items():
                        flat[f"{section}_{key}"] = val
                else:
                    flat[section] = values
            return flat

    return {}
