"""Azure resource management tools."""

from __future__ import annotations

from agentforge.tools.azure.auth import _az, _az_table
from agentforge.tools.registry import tool


@tool(name="az_resource_group_list", category="azure")
async def az_resource_group_list(location: str = "") -> str:
    """List Azure resource groups.

    Args:
        location: Filter by Azure region
    """
    args = ["group", "list"]
    if location:
        args.extend(["--query", f"[?location=='{location}']"])
    return await _az_table(*args)


@tool(name="az_resource_group_create", category="azure", requires_confirmation=True)
async def az_resource_group_create(name: str, location: str, tags: str = "") -> str:
    """Create an Azure resource group.

    Args:
        name: Resource group name
        location: Azure region (e.g. eastus, westus2, westeurope)
        tags: Tags as space-separated key=value pairs
    """
    args = ["group", "create", "--name", name, "--location", location]
    if tags:
        args.extend(["--tags", *tags.split()])
    return await _az(*args)


@tool(name="az_resource_group_delete", category="azure", requires_confirmation=True, timeout=300)
async def az_resource_group_delete(name: str) -> str:
    """Delete an Azure resource group and all its resources.

    Args:
        name: Resource group name
    """
    return await _az("group", "delete", "--name", name, "--yes", "--no-wait")


@tool(name="az_resource_list", category="azure")
async def az_resource_list(
    resource_group: str = "",
    resource_type: str = "",
    tag: str = "",
) -> str:
    """List Azure resources.

    Args:
        resource_group: Filter by resource group
        resource_type: Filter by type (e.g. Microsoft.Compute/virtualMachines)
        tag: Filter by tag (key=value)
    """
    args = ["resource", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    if resource_type:
        args.extend(["--resource-type", resource_type])
    if tag:
        args.extend(["--tag", tag])
    return await _az_table(*args)


@tool(name="az_tag_resource", category="azure", requires_confirmation=True)
async def az_tag_resource(resource_id: str, tags: str) -> str:
    """Add or update tags on an Azure resource.

    Args:
        resource_id: Full Azure resource ID
        tags: Tags as space-separated key=value pairs
    """
    return await _az("tag", "update", "--resource-id", resource_id, "--operation", "merge", "--tags", *tags.split())
