"""Azure Kubernetes Service (AKS) management tools."""

from __future__ import annotations

from agentforge.tools.azure.auth import _az, _az_table
from agentforge.tools.registry import tool


@tool(name="az_aks_list", category="azure")
async def az_aks_list(resource_group: str = "") -> str:
    """List AKS clusters.

    Args:
        resource_group: Filter by resource group
    """
    args = ["aks", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)


@tool(name="az_aks_show", category="azure")
async def az_aks_show(name: str, resource_group: str) -> str:
    """Show details of an AKS cluster.

    Args:
        name: Cluster name
        resource_group: Resource group name
    """
    return await _az("aks", "show", "--name", name, "--resource-group", resource_group)


@tool(name="az_aks_create", category="azure", requires_confirmation=True, timeout=600)
async def az_aks_create(
    name: str,
    resource_group: str,
    node_count: int = 3,
    node_vm_size: str = "Standard_DS2_v2",
    kubernetes_version: str = "",
    enable_managed_identity: bool = True,
) -> str:
    """Create an AKS cluster.

    Args:
        name: Cluster name
        resource_group: Resource group name
        node_count: Number of nodes
        node_vm_size: VM size for nodes
        kubernetes_version: Kubernetes version (empty for latest)
        enable_managed_identity: Use managed identity
    """
    args = [
        "aks", "create",
        "--name", name,
        "--resource-group", resource_group,
        "--node-count", str(node_count),
        "--node-vm-size", node_vm_size,
        "--generate-ssh-keys",
    ]
    if kubernetes_version:
        args.extend(["--kubernetes-version", kubernetes_version])
    if enable_managed_identity:
        args.append("--enable-managed-identity")
    return await _az(*args)


@tool(name="az_aks_get_credentials", category="azure", requires_confirmation=True)
async def az_aks_get_credentials(name: str, resource_group: str, overwrite: bool = True) -> str:
    """Get AKS cluster credentials for kubectl.

    Args:
        name: Cluster name
        resource_group: Resource group name
        overwrite: Overwrite existing kubeconfig entry
    """
    args = ["aks", "get-credentials", "--name", name, "--resource-group", resource_group]
    if overwrite:
        args.append("--overwrite-existing")
    return await _az(*args)


@tool(name="az_aks_scale", category="azure", requires_confirmation=True, timeout=300)
async def az_aks_scale(
    name: str,
    resource_group: str,
    node_count: int,
    nodepool_name: str = "nodepool1",
) -> str:
    """Scale an AKS node pool.

    Args:
        name: Cluster name
        resource_group: Resource group name
        node_count: Desired node count
        nodepool_name: Name of the node pool to scale
    """
    return await _az(
        "aks", "nodepool", "scale",
        "--cluster-name", name,
        "--resource-group", resource_group,
        "--name", nodepool_name,
        "--node-count", str(node_count),
    )


@tool(name="az_aks_upgrade", category="azure", requires_confirmation=True, timeout=600)
async def az_aks_upgrade(name: str, resource_group: str, kubernetes_version: str) -> str:
    """Upgrade an AKS cluster to a new Kubernetes version.

    Args:
        name: Cluster name
        resource_group: Resource group name
        kubernetes_version: Target Kubernetes version
    """
    return await _az(
        "aks", "upgrade",
        "--name", name,
        "--resource-group", resource_group,
        "--kubernetes-version", kubernetes_version,
        "--yes",
    )


@tool(name="az_aks_nodepool_list", category="azure")
async def az_aks_nodepool_list(name: str, resource_group: str) -> str:
    """List node pools in an AKS cluster.

    Args:
        name: Cluster name
        resource_group: Resource group name
    """
    return await _az_table("aks", "nodepool", "list", "--cluster-name", name, "--resource-group", resource_group)
