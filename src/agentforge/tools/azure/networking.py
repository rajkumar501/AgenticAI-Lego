"""Azure networking tools - VNets, NSGs, Load Balancers."""

from __future__ import annotations

from agentforge.tools.azure.auth import _az, _az_table
from agentforge.tools.registry import tool


@tool(name="az_vnet_list", category="azure")
async def az_vnet_list(resource_group: str = "") -> str:
    """List Azure virtual networks.

    Args:
        resource_group: Filter by resource group
    """
    args = ["network", "vnet", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)


@tool(name="az_vnet_create", category="azure", requires_confirmation=True)
async def az_vnet_create(
    name: str,
    resource_group: str,
    address_prefix: str = "10.0.0.0/16",
    subnet_name: str = "default",
    subnet_prefix: str = "10.0.0.0/24",
    location: str = "",
) -> str:
    """Create an Azure virtual network with a subnet.

    Args:
        name: VNet name
        resource_group: Resource group name
        address_prefix: VNet address space (CIDR)
        subnet_name: Default subnet name
        subnet_prefix: Subnet address range (CIDR)
        location: Azure region
    """
    args = [
        "network", "vnet", "create",
        "--name", name,
        "--resource-group", resource_group,
        "--address-prefix", address_prefix,
        "--subnet-name", subnet_name,
        "--subnet-prefix", subnet_prefix,
    ]
    if location:
        args.extend(["--location", location])
    return await _az(*args)


@tool(name="az_nsg_list", category="azure")
async def az_nsg_list(resource_group: str = "") -> str:
    """List Network Security Groups.

    Args:
        resource_group: Filter by resource group
    """
    args = ["network", "nsg", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)


@tool(name="az_nsg_rule_create", category="azure", requires_confirmation=True)
async def az_nsg_rule_create(
    nsg_name: str,
    resource_group: str,
    name: str,
    priority: int,
    direction: str = "Inbound",
    access: str = "Allow",
    protocol: str = "Tcp",
    source_address: str = "*",
    destination_port: str = "80",
) -> str:
    """Create a Network Security Group rule.

    Args:
        nsg_name: NSG name
        resource_group: Resource group name
        name: Rule name
        priority: Rule priority (100-4096)
        direction: Inbound or Outbound
        access: Allow or Deny
        protocol: Tcp, Udp, Icmp, or *
        source_address: Source IP or CIDR (use * for any)
        destination_port: Destination port or range
    """
    return await _az(
        "network", "nsg", "rule", "create",
        "--nsg-name", nsg_name,
        "--resource-group", resource_group,
        "--name", name,
        "--priority", str(priority),
        "--direction", direction,
        "--access", access,
        "--protocol", protocol,
        "--source-address-prefixes", source_address,
        "--destination-port-ranges", destination_port,
    )


@tool(name="az_lb_list", category="azure")
async def az_lb_list(resource_group: str = "") -> str:
    """List Azure Load Balancers.

    Args:
        resource_group: Filter by resource group
    """
    args = ["network", "lb", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)


@tool(name="az_public_ip_list", category="azure")
async def az_public_ip_list(resource_group: str = "") -> str:
    """List Azure public IP addresses.

    Args:
        resource_group: Filter by resource group
    """
    args = ["network", "public-ip", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)
