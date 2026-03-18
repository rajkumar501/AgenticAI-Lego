"""Docker container management tools."""

from __future__ import annotations

import asyncio
import json

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


async def _docker_cmd(*args: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        "docker", *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"docker {' '.join(args)} failed: {stderr.decode()}")
    return stdout.decode().strip()


@tool(name="docker_ps", category="devops")
async def docker_ps(all: bool = False, format: str = "table") -> str:
    """List Docker containers.

    Args:
        all: Show all containers including stopped
        format: Output format (table or json)
    """
    args = ["ps"]
    if all:
        args.append("-a")
    if format == "json":
        args.extend(["--format", "{{json .}}"])
    return await _docker_cmd(*args)


@tool(name="docker_images", category="devops")
async def docker_images() -> str:
    """List Docker images."""
    return await _docker_cmd("images", "--format", "table {{.Repository}}\t{{.Tag}}\t{{.Size}}\t{{.CreatedSince}}")


@tool(name="docker_logs", category="devops")
async def docker_logs(container: str, tail: int = 100, follow: bool = False) -> str:
    """Get logs from a Docker container.

    Args:
        container: Container name or ID
        tail: Number of lines from the end
        follow: Follow log output (will timeout after tool timeout)
    """
    args = ["logs", "--tail", str(tail)]
    if not follow:
        args.append(container)
    return await _docker_cmd(*args)


@tool(name="docker_run", category="devops", requires_confirmation=True, timeout=120)
async def docker_run(
    image: str,
    name: str = "",
    ports: str = "",
    env: str = "",
    detach: bool = True,
    command: str = "",
) -> str:
    """Run a Docker container.

    Args:
        image: Docker image to run
        name: Container name
        ports: Port mapping (e.g. '8080:80,443:443')
        env: Environment variables as JSON (e.g. '{"KEY": "value"}')
        detach: Run in background
        command: Command to run in the container
    """
    args = ["run"]
    if detach:
        args.append("-d")
    if name:
        args.extend(["--name", name])
    if ports:
        for port in ports.split(","):
            args.extend(["-p", port.strip()])
    if env:
        env_dict = json.loads(env)
        for k, v in env_dict.items():
            args.extend(["-e", f"{k}={v}"])
    args.append(image)
    if command:
        args.extend(command.split())
    return await _docker_cmd(*args)


@tool(name="docker_stop", category="devops", requires_confirmation=True)
async def docker_stop(container: str) -> str:
    """Stop a running Docker container.

    Args:
        container: Container name or ID
    """
    return await _docker_cmd("stop", container)


@tool(name="docker_build", category="devops", requires_confirmation=True, timeout=300)
async def docker_build(path: str = ".", tag: str = "", dockerfile: str = "") -> str:
    """Build a Docker image.

    Args:
        path: Build context path
        tag: Image tag (e.g. 'myapp:latest')
        dockerfile: Path to Dockerfile (default: Dockerfile in context)
    """
    args = ["build"]
    if tag:
        args.extend(["-t", tag])
    if dockerfile:
        args.extend(["-f", dockerfile])
    args.append(path)
    return await _docker_cmd(*args)


@tool(name="docker_compose_up", category="devops", requires_confirmation=True, timeout=180)
async def docker_compose_up(file: str = "docker-compose.yml", detach: bool = True, services: str = "") -> str:
    """Start services with Docker Compose.

    Args:
        file: Path to docker-compose file
        detach: Run in background
        services: Specific services to start (comma-separated)
    """
    args = ["compose", "-f", file, "up"]
    if detach:
        args.append("-d")
    if services:
        args.extend(services.split(","))
    return await _docker_cmd(*args)


@tool(name="docker_compose_down", category="devops", requires_confirmation=True)
async def docker_compose_down(file: str = "docker-compose.yml", volumes: bool = False) -> str:
    """Stop and remove Docker Compose services.

    Args:
        file: Path to docker-compose file
        volumes: Also remove volumes
    """
    args = ["compose", "-f", file, "down"]
    if volumes:
        args.append("-v")
    return await _docker_cmd(*args)
