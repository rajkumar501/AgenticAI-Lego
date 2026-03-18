"""Azure Storage tools - Blob, Table, Queue."""

from __future__ import annotations

from agentforge.tools.azure.auth import _az, _az_table
from agentforge.tools.registry import tool


@tool(name="az_storage_account_list", category="azure")
async def az_storage_account_list(resource_group: str = "") -> str:
    """List Azure storage accounts.

    Args:
        resource_group: Filter by resource group
    """
    args = ["storage", "account", "list"]
    if resource_group:
        args.extend(["--resource-group", resource_group])
    return await _az_table(*args)


@tool(name="az_storage_account_create", category="azure", requires_confirmation=True)
async def az_storage_account_create(
    name: str,
    resource_group: str,
    location: str = "eastus",
    sku: str = "Standard_LRS",
    kind: str = "StorageV2",
) -> str:
    """Create an Azure storage account.

    Args:
        name: Storage account name (globally unique, lowercase alphanumeric)
        resource_group: Resource group name
        location: Azure region
        sku: Storage SKU (Standard_LRS, Standard_GRS, Premium_LRS, etc.)
        kind: Storage kind (StorageV2, BlobStorage, etc.)
    """
    return await _az(
        "storage", "account", "create",
        "--name", name,
        "--resource-group", resource_group,
        "--location", location,
        "--sku", sku,
        "--kind", kind,
    )


@tool(name="az_storage_container_list", category="azure")
async def az_storage_container_list(account_name: str) -> str:
    """List blob containers in a storage account.

    Args:
        account_name: Storage account name
    """
    return await _az_table("storage", "container", "list", "--account-name", account_name, "--auth-mode", "login")


@tool(name="az_storage_container_create", category="azure", requires_confirmation=True)
async def az_storage_container_create(name: str, account_name: str, public_access: str = "off") -> str:
    """Create a blob container.

    Args:
        name: Container name
        account_name: Storage account name
        public_access: Public access level (off, blob, container)
    """
    return await _az(
        "storage", "container", "create",
        "--name", name,
        "--account-name", account_name,
        "--public-access", public_access,
        "--auth-mode", "login",
    )


@tool(name="az_storage_blob_list", category="azure")
async def az_storage_blob_list(container: str, account_name: str, prefix: str = "") -> str:
    """List blobs in a container.

    Args:
        container: Container name
        account_name: Storage account name
        prefix: Filter by blob name prefix
    """
    args = ["storage", "blob", "list", "--container-name", container, "--account-name", account_name, "--auth-mode", "login"]
    if prefix:
        args.extend(["--prefix", prefix])
    return await _az_table(*args)


@tool(name="az_storage_blob_upload", category="azure", requires_confirmation=True, timeout=120)
async def az_storage_blob_upload(
    file: str,
    container: str,
    account_name: str,
    name: str = "",
    overwrite: bool = True,
) -> str:
    """Upload a file to Azure Blob Storage.

    Args:
        file: Local file path
        container: Container name
        account_name: Storage account name
        name: Blob name (defaults to filename)
        overwrite: Overwrite if exists
    """
    args = [
        "storage", "blob", "upload",
        "--file", file,
        "--container-name", container,
        "--account-name", account_name,
        "--auth-mode", "login",
    ]
    if name:
        args.extend(["--name", name])
    if overwrite:
        args.append("--overwrite")
    return await _az(*args)


@tool(name="az_storage_blob_download", category="azure", timeout=120)
async def az_storage_blob_download(
    name: str,
    container: str,
    account_name: str,
    file: str,
) -> str:
    """Download a blob from Azure Storage.

    Args:
        name: Blob name
        container: Container name
        account_name: Storage account name
        file: Local destination path
    """
    return await _az(
        "storage", "blob", "download",
        "--name", name,
        "--container-name", container,
        "--account-name", account_name,
        "--file", file,
        "--auth-mode", "login",
    )
