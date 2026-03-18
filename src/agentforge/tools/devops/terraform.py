"""Terraform infrastructure-as-code tools."""

from __future__ import annotations

import asyncio

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


async def _terraform(*args: str, cwd: str = ".") -> str:
    proc = await asyncio.create_subprocess_exec(
        "terraform", *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"terraform {' '.join(args)} failed:\n{stderr.decode()}")
    return stdout.decode().strip()


@tool(name="terraform_init", category="devops", requires_confirmation=True, timeout=120)
async def terraform_init(working_dir: str = ".", backend_config: str = "") -> str:
    """Initialize a Terraform working directory.

    Args:
        working_dir: Path to Terraform configuration
        backend_config: Backend config overrides (e.g. 'bucket=my-bucket')
    """
    args = ["init", "-no-color"]
    if backend_config:
        for config in backend_config.split(","):
            args.extend(["-backend-config", config.strip()])
    return await _terraform(*args, cwd=working_dir)


@tool(name="terraform_plan", category="devops", timeout=180)
async def terraform_plan(
    working_dir: str = ".",
    var_file: str = "",
    target: str = "",
    destroy: bool = False,
) -> str:
    """Run Terraform plan to preview changes.

    Args:
        working_dir: Path to Terraform configuration
        var_file: Path to tfvars file
        target: Specific resource to target
        destroy: Plan for destruction
    """
    args = ["plan", "-no-color"]
    if var_file:
        args.extend(["-var-file", var_file])
    if target:
        args.extend(["-target", target])
    if destroy:
        args.append("-destroy")
    return await _terraform(*args, cwd=working_dir)


@tool(name="terraform_apply", category="devops", requires_confirmation=True, timeout=600)
async def terraform_apply(
    working_dir: str = ".",
    var_file: str = "",
    target: str = "",
    auto_approve: bool = False,
) -> str:
    """Apply Terraform changes to infrastructure.

    Args:
        working_dir: Path to Terraform configuration
        var_file: Path to tfvars file
        target: Specific resource to target
        auto_approve: Skip interactive approval (agent must confirm instead)
    """
    args = ["apply", "-no-color"]
    if auto_approve:
        args.append("-auto-approve")
    if var_file:
        args.extend(["-var-file", var_file])
    if target:
        args.extend(["-target", target])
    return await _terraform(*args, cwd=working_dir)


@tool(name="terraform_destroy", category="devops", requires_confirmation=True, timeout=600)
async def terraform_destroy(working_dir: str = ".", auto_approve: bool = False) -> str:
    """Destroy all Terraform-managed infrastructure.

    Args:
        working_dir: Path to Terraform configuration
        auto_approve: Skip interactive approval
    """
    args = ["destroy", "-no-color"]
    if auto_approve:
        args.append("-auto-approve")
    return await _terraform(*args, cwd=working_dir)


@tool(name="terraform_output", category="devops")
async def terraform_output(working_dir: str = ".", name: str = "") -> str:
    """Get Terraform output values.

    Args:
        working_dir: Path to Terraform configuration
        name: Specific output name (empty for all)
    """
    args = ["output", "-no-color", "-json"]
    if name:
        args.append(name)
    return await _terraform(*args, cwd=working_dir)


@tool(name="terraform_state_list", category="devops")
async def terraform_state_list(working_dir: str = ".") -> str:
    """List resources in Terraform state.

    Args:
        working_dir: Path to Terraform configuration
    """
    return await _terraform("state", "list", cwd=working_dir)


@tool(name="terraform_validate", category="devops")
async def terraform_validate(working_dir: str = ".") -> str:
    """Validate Terraform configuration files.

    Args:
        working_dir: Path to Terraform configuration
    """
    return await _terraform("validate", "-no-color", cwd=working_dir)
