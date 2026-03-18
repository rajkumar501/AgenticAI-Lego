"""Azure DevOps tools - pipelines, repos, work items."""

from __future__ import annotations

import asyncio

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


async def _az_devops(*args: str) -> str:
    """Execute an Azure DevOps CLI command."""
    proc = await asyncio.create_subprocess_exec(
        "az", "devops", *args, "--output", "table",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"az devops {' '.join(args)} failed: {stderr.decode()}")
    return stdout.decode().strip()


async def _az_pipelines(*args: str) -> str:
    """Execute an Azure Pipelines CLI command."""
    proc = await asyncio.create_subprocess_exec(
        "az", "pipelines", *args, "--output", "table",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"az pipelines {' '.join(args)} failed: {stderr.decode()}")
    return stdout.decode().strip()


@tool(name="az_devops_project_list", category="azure")
async def az_devops_project_list(organization: str = "") -> str:
    """List Azure DevOps projects.

    Args:
        organization: Azure DevOps organization URL
    """
    args = ["project", "list"]
    if organization:
        args.extend(["--org", organization])
    return await _az_devops(*args)


@tool(name="az_pipelines_list", category="azure")
async def az_pipelines_list(project: str = "", organization: str = "") -> str:
    """List Azure Pipelines.

    Args:
        project: Azure DevOps project name
        organization: Azure DevOps organization URL
    """
    args = ["list"]
    if project:
        args.extend(["--project", project])
    if organization:
        args.extend(["--org", organization])
    return await _az_pipelines(*args)


@tool(name="az_pipelines_run", category="azure", requires_confirmation=True)
async def az_pipelines_run(
    pipeline_id: str,
    branch: str = "main",
    project: str = "",
    organization: str = "",
) -> str:
    """Trigger an Azure Pipeline run.

    Args:
        pipeline_id: Pipeline ID or name
        branch: Branch to build
        project: Azure DevOps project name
        organization: Azure DevOps organization URL
    """
    args = ["run", "--id", pipeline_id, "--branch", branch]
    if project:
        args.extend(["--project", project])
    if organization:
        args.extend(["--org", organization])
    return await _az_pipelines(*args)


@tool(name="az_pipelines_runs_list", category="azure")
async def az_pipelines_runs_list(
    pipeline_id: str = "",
    project: str = "",
    organization: str = "",
    top: int = 10,
) -> str:
    """List recent pipeline runs.

    Args:
        pipeline_id: Filter by pipeline ID
        project: Azure DevOps project name
        organization: Azure DevOps organization URL
        top: Number of runs to show
    """
    args = ["runs", "list", "--top", str(top)]
    if pipeline_id:
        args.extend(["--pipeline-ids", pipeline_id])
    if project:
        args.extend(["--project", project])
    if organization:
        args.extend(["--org", organization])
    return await _az_pipelines(*args)


@tool(name="az_boards_work_item_list", category="azure")
async def az_boards_work_item_list(
    query: str,
    project: str = "",
    organization: str = "",
) -> str:
    """Query Azure Boards work items using WIQL.

    Args:
        query: WIQL query string (e.g. "SELECT [Title] FROM WorkItems WHERE [State]='Active'")
        project: Azure DevOps project name
        organization: Azure DevOps organization URL
    """
    args = ["query", "--wiql", query]
    if project:
        args.extend(["--project", project])
    if organization:
        args.extend(["--org", organization])

    proc = await asyncio.create_subprocess_exec(
        "az", "boards", *args, "--output", "table",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"az boards query failed: {stderr.decode()}")
    return stdout.decode().strip()


@tool(name="az_boards_work_item_create", category="azure", requires_confirmation=True)
async def az_boards_work_item_create(
    title: str,
    type: str = "Task",
    description: str = "",
    assigned_to: str = "",
    project: str = "",
    organization: str = "",
) -> str:
    """Create an Azure Boards work item.

    Args:
        title: Work item title
        type: Work item type (Task, Bug, User Story, Epic, Feature)
        description: Work item description
        assigned_to: Assign to user
        project: Azure DevOps project name
        organization: Azure DevOps organization URL
    """
    args = ["create", "--title", title, "--type", type]
    if description:
        args.extend(["--description", description])
    if assigned_to:
        args.extend(["--assigned-to", assigned_to])
    if project:
        args.extend(["--project", project])
    if organization:
        args.extend(["--org", organization])

    proc = await asyncio.create_subprocess_exec(
        "az", "boards", "work-item", *args, "--output", "table",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"az boards work-item create failed: {stderr.decode()}")
    return stdout.decode().strip()
