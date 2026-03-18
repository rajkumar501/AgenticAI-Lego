"""Azure ARM/Bicep template deployment tools."""

from __future__ import annotations

from agentforge.tools.azure.auth import _az, _az_table
from agentforge.tools.registry import tool


@tool(name="az_deployment_create", category="azure", requires_confirmation=True, timeout=600)
async def az_deployment_create(
    resource_group: str,
    template_file: str,
    parameters_file: str = "",
    name: str = "",
) -> str:
    """Deploy an ARM/Bicep template to a resource group.

    Args:
        resource_group: Target resource group
        template_file: Path to ARM template (.json) or Bicep file (.bicep)
        parameters_file: Path to parameters file
        name: Deployment name
    """
    args = [
        "deployment", "group", "create",
        "--resource-group", resource_group,
        "--template-file", template_file,
    ]
    if parameters_file:
        args.extend(["--parameters", parameters_file])
    if name:
        args.extend(["--name", name])
    return await _az(*args)


@tool(name="az_deployment_validate", category="azure")
async def az_deployment_validate(
    resource_group: str,
    template_file: str,
    parameters_file: str = "",
) -> str:
    """Validate an ARM/Bicep template without deploying.

    Args:
        resource_group: Target resource group
        template_file: Path to ARM template or Bicep file
        parameters_file: Path to parameters file
    """
    args = [
        "deployment", "group", "validate",
        "--resource-group", resource_group,
        "--template-file", template_file,
    ]
    if parameters_file:
        args.extend(["--parameters", parameters_file])
    return await _az(*args)


@tool(name="az_deployment_list", category="azure")
async def az_deployment_list(resource_group: str) -> str:
    """List deployments in a resource group.

    Args:
        resource_group: Resource group name
    """
    return await _az_table("deployment", "group", "list", "--resource-group", resource_group)


@tool(name="az_deployment_show", category="azure")
async def az_deployment_show(name: str, resource_group: str) -> str:
    """Show details of a deployment.

    Args:
        name: Deployment name
        resource_group: Resource group name
    """
    return await _az("deployment", "group", "show", "--name", name, "--resource-group", resource_group)


@tool(name="az_deployment_export", category="azure")
async def az_deployment_export(resource_group: str) -> str:
    """Export the ARM template for a resource group.

    Args:
        resource_group: Resource group name
    """
    return await _az("group", "export", "--name", resource_group)


@tool(name="az_bicep_build", category="azure")
async def az_bicep_build(file: str) -> str:
    """Compile a Bicep file to ARM template JSON.

    Args:
        file: Path to .bicep file
    """
    return await _az("bicep", "build", "--file", file)


@tool(name="az_what_if", category="azure", timeout=120)
async def az_what_if(
    resource_group: str,
    template_file: str,
    parameters_file: str = "",
) -> str:
    """Preview changes a deployment would make (what-if analysis).

    Args:
        resource_group: Target resource group
        template_file: Path to ARM template or Bicep file
        parameters_file: Path to parameters file
    """
    args = [
        "deployment", "group", "what-if",
        "--resource-group", resource_group,
        "--template-file", template_file,
        "--no-pretty-print",
    ]
    if parameters_file:
        args.extend(["--parameters", parameters_file])
    return await _az(*args)
