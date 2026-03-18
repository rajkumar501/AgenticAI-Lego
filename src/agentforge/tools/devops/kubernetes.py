"""Kubernetes cluster management tools."""

from __future__ import annotations

import asyncio

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


async def _kubectl(*args: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        "kubectl", *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"kubectl {' '.join(args)} failed: {stderr.decode()}")
    return stdout.decode().strip()


@tool(name="kubectl_get", category="devops")
async def kubectl_get(
    resource: str,
    name: str = "",
    namespace: str = "",
    output: str = "wide",
    selector: str = "",
) -> str:
    """Get Kubernetes resources.

    Args:
        resource: Resource type (pods, deployments, services, nodes, etc.)
        name: Specific resource name (optional)
        namespace: Kubernetes namespace (empty for all namespaces with -A)
        output: Output format (wide, json, yaml, name)
        selector: Label selector (e.g. 'app=nginx')
    """
    args = ["get", resource]
    if name:
        args.append(name)
    if namespace:
        args.extend(["-n", namespace])
    elif not name:
        args.append("-A")
    args.extend(["-o", output])
    if selector:
        args.extend(["-l", selector])
    return await _kubectl(*args)


@tool(name="kubectl_describe", category="devops")
async def kubectl_describe(resource: str, name: str, namespace: str = "default") -> str:
    """Describe a Kubernetes resource in detail.

    Args:
        resource: Resource type
        name: Resource name
        namespace: Kubernetes namespace
    """
    return await _kubectl("describe", resource, name, "-n", namespace)


@tool(name="kubectl_logs", category="devops")
async def kubectl_logs(
    pod: str,
    namespace: str = "default",
    container: str = "",
    tail: int = 100,
    previous: bool = False,
) -> str:
    """Get logs from a Kubernetes pod.

    Args:
        pod: Pod name
        namespace: Kubernetes namespace
        container: Specific container name (for multi-container pods)
        tail: Number of lines from the end
        previous: Get logs from previous container instance
    """
    args = ["logs", pod, "-n", namespace, "--tail", str(tail)]
    if container:
        args.extend(["-c", container])
    if previous:
        args.append("--previous")
    return await _kubectl(*args)


@tool(name="kubectl_apply", category="devops", requires_confirmation=True)
async def kubectl_apply(file: str = "", manifest: str = "", namespace: str = "") -> str:
    """Apply a Kubernetes manifest.

    Args:
        file: Path to YAML/JSON manifest file
        manifest: Inline YAML manifest (used if file is empty)
        namespace: Override namespace
    """
    args = ["apply"]
    if file:
        args.extend(["-f", file])
    elif manifest:
        # Write to stdin
        proc = await asyncio.create_subprocess_exec(
            "kubectl", "apply", "-f", "-",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate(input=manifest.encode())
        if proc.returncode != 0:
            raise ToolExecutionError(f"kubectl apply failed: {stderr.decode()}")
        return stdout.decode().strip()
    else:
        raise ToolExecutionError("Either file or manifest must be provided")

    if namespace:
        args.extend(["-n", namespace])
    return await _kubectl(*args)


@tool(name="kubectl_scale", category="devops", requires_confirmation=True)
async def kubectl_scale(
    resource: str,
    name: str,
    replicas: int,
    namespace: str = "default",
) -> str:
    """Scale a Kubernetes deployment or statefulset.

    Args:
        resource: Resource type (deployment, statefulset)
        name: Resource name
        replicas: Desired replica count
        namespace: Kubernetes namespace
    """
    return await _kubectl(
        "scale", f"{resource}/{name}",
        f"--replicas={replicas}",
        "-n", namespace,
    )


@tool(name="kubectl_rollout", category="devops", requires_confirmation=True)
async def kubectl_rollout(
    action: str,
    resource: str,
    name: str,
    namespace: str = "default",
) -> str:
    """Manage rollouts for deployments.

    Args:
        action: Rollout action (status, restart, undo, history)
        resource: Resource type (deployment, statefulset)
        name: Resource name
        namespace: Kubernetes namespace
    """
    return await _kubectl("rollout", action, f"{resource}/{name}", "-n", namespace)


@tool(name="kubectl_exec", category="devops", requires_confirmation=True, timeout=60)
async def kubectl_exec(
    pod: str,
    command: str,
    namespace: str = "default",
    container: str = "",
) -> str:
    """Execute a command inside a Kubernetes pod.

    Args:
        pod: Pod name
        command: Command to execute
        namespace: Kubernetes namespace
        container: Specific container name
    """
    args = ["exec", pod, "-n", namespace]
    if container:
        args.extend(["-c", container])
    args.extend(["--", *command.split()])
    return await _kubectl(*args)


@tool(name="kubectl_top", category="devops")
async def kubectl_top(resource: str = "nodes", namespace: str = "", sort_by: str = "cpu") -> str:
    """Show resource usage (CPU/memory) for nodes or pods.

    Args:
        resource: Resource type (nodes or pods)
        namespace: Kubernetes namespace (for pods)
        sort_by: Sort by cpu or memory
    """
    args = ["top", resource]
    if namespace and resource == "pods":
        args.extend(["-n", namespace])
    elif resource == "pods":
        args.append("-A")
    args.extend(["--sort-by", sort_by])
    return await _kubectl(*args)
