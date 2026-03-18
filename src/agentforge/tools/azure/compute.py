"""Azure compute tools - VMs, App Service, VMSS."""

from __future__ import annotations

from agentforge.tools.azure.auth import _az, _az_table
from agentforge.tools.registry import tool


@tool(name="az_vm_list", category="azure")
async def az_vm_list(resource_group: str = "") -> str:
    """List Azure virtual machines.

    Args:
        resource_group: Filter by resource group (empty for all)
    """
    args = ["vm", "list", "-d"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)


@tool(name="az_vm_show", category="azure")
async def az_vm_show(name: str, resource_group: str) -> str:
    """Show details of a specific VM.

    Args:
        name: VM name
        resource_group: Resource group name
    """
    return await _az("vm", "show", "--name", name, "--resource-group", resource_group, "-d")


@tool(name="az_vm_create", category="azure", requires_confirmation=True, timeout=300)
async def az_vm_create(
    name: str,
    resource_group: str,
    image: str = "Ubuntu2204",
    size: str = "Standard_B2s",
    admin_username: str = "azureuser",
    generate_ssh_keys: bool = True,
) -> str:
    """Create an Azure virtual machine.

    Args:
        name: VM name
        resource_group: Resource group name
        image: OS image (Ubuntu2204, Win2022Datacenter, etc.)
        size: VM size
        admin_username: Admin username
        generate_ssh_keys: Generate SSH keys automatically
    """
    args = [
        "vm", "create",
        "--name", name,
        "--resource-group", resource_group,
        "--image", image,
        "--size", size,
        "--admin-username", admin_username,
    ]
    if generate_ssh_keys:
        args.append("--generate-ssh-keys")
    return await _az(*args)


@tool(name="az_vm_start", category="azure", requires_confirmation=True)
async def az_vm_start(name: str, resource_group: str) -> str:
    """Start an Azure VM.

    Args:
        name: VM name
        resource_group: Resource group name
    """
    return await _az("vm", "start", "--name", name, "--resource-group", resource_group)


@tool(name="az_vm_stop", category="azure", requires_confirmation=True)
async def az_vm_stop(name: str, resource_group: str, deallocate: bool = True) -> str:
    """Stop an Azure VM.

    Args:
        name: VM name
        resource_group: Resource group name
        deallocate: Deallocate to stop billing
    """
    args = ["vm"]
    if deallocate:
        args.append("deallocate")
    else:
        args.append("stop")
    args.extend(["--name", name, "--resource-group", resource_group])
    return await _az(*args)


@tool(name="az_vm_delete", category="azure", requires_confirmation=True)
async def az_vm_delete(name: str, resource_group: str) -> str:
    """Delete an Azure VM.

    Args:
        name: VM name
        resource_group: Resource group name
    """
    return await _az("vm", "delete", "--name", name, "--resource-group", resource_group, "--yes")


@tool(name="az_webapp_list", category="azure")
async def az_webapp_list(resource_group: str = "") -> str:
    """List Azure App Service web apps.

    Args:
        resource_group: Filter by resource group
    """
    args = ["webapp", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)


@tool(name="az_webapp_create", category="azure", requires_confirmation=True, timeout=180)
async def az_webapp_create(
    name: str,
    resource_group: str,
    plan: str,
    runtime: str = "PYTHON:3.12",
) -> str:
    """Create an Azure App Service web app.

    Args:
        name: Web app name (globally unique)
        resource_group: Resource group name
        plan: App Service plan name
        runtime: Runtime stack (e.g. PYTHON:3.12, NODE:20-lts, DOTNETCORE:8.0)
    """
    return await _az(
        "webapp", "create",
        "--name", name,
        "--resource-group", resource_group,
        "--plan", plan,
        "--runtime", runtime,
    )


@tool(name="az_webapp_deploy", category="azure", requires_confirmation=True, timeout=300)
async def az_webapp_deploy(
    name: str,
    resource_group: str,
    src_path: str = ".",
    type: str = "zip",
) -> str:
    """Deploy code to an Azure web app.

    Args:
        name: Web app name
        resource_group: Resource group name
        src_path: Path to deployment source
        type: Deployment type (zip, war, jar, static)
    """
    return await _az(
        "webapp", "deploy",
        "--name", name,
        "--resource-group", resource_group,
        "--src-path", src_path,
        "--type", type,
    )
