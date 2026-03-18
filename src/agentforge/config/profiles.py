"""Profile management for different agent personas."""

from __future__ import annotations

from pathlib import Path


def list_profiles() -> list[str]:
    """List available configuration profiles."""
    profiles = set()

    # Check local config dir
    local_dir = Path("config/profiles")
    if local_dir.exists():
        for f in local_dir.glob("*.toml"):
            profiles.add(f.stem)

    # Check user config dir
    user_dir = Path("~/.agentforge/profiles").expanduser()
    if user_dir.exists():
        for f in user_dir.glob("*.toml"):
            profiles.add(f.stem)

    return sorted(profiles)
