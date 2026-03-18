"""CI/CD pipeline tools for GitHub Actions, GitLab CI, etc."""

from __future__ import annotations

import asyncio

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


async def _gh(*args: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        "gh", *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"gh {' '.join(args)} failed: {stderr.decode()}")
    return stdout.decode().strip()


@tool(name="gh_workflow_list", category="devops")
async def gh_workflow_list(repo: str = "") -> str:
    """List GitHub Actions workflows.

    Args:
        repo: Repository (owner/repo format, empty for current)
    """
    args = ["workflow", "list"]
    if repo:
        args.extend(["-R", repo])
    return await _gh(*args)


@tool(name="gh_workflow_run", category="devops", requires_confirmation=True)
async def gh_workflow_run(workflow: str, repo: str = "", ref: str = "main") -> str:
    """Trigger a GitHub Actions workflow.

    Args:
        workflow: Workflow name or ID
        repo: Repository (owner/repo format)
        ref: Branch or tag to run against
    """
    args = ["workflow", "run", workflow, "--ref", ref]
    if repo:
        args.extend(["-R", repo])
    return await _gh(*args)


@tool(name="gh_run_list", category="devops")
async def gh_run_list(repo: str = "", workflow: str = "", limit: int = 10) -> str:
    """List recent GitHub Actions workflow runs.

    Args:
        repo: Repository (owner/repo format)
        workflow: Filter by workflow name
        limit: Number of runs to show
    """
    args = ["run", "list", "-L", str(limit)]
    if repo:
        args.extend(["-R", repo])
    if workflow:
        args.extend(["-w", workflow])
    return await _gh(*args)


@tool(name="gh_run_view", category="devops")
async def gh_run_view(run_id: str, repo: str = "") -> str:
    """View details of a specific workflow run.

    Args:
        run_id: Workflow run ID
        repo: Repository (owner/repo format)
    """
    args = ["run", "view", run_id]
    if repo:
        args.extend(["-R", repo])
    return await _gh(*args)


@tool(name="gh_pr_create", category="devops", requires_confirmation=True)
async def gh_pr_create(
    title: str,
    body: str = "",
    base: str = "main",
    repo: str = "",
    draft: bool = False,
) -> str:
    """Create a GitHub pull request.

    Args:
        title: PR title
        body: PR description
        base: Base branch
        repo: Repository (owner/repo format)
        draft: Create as draft PR
    """
    args = ["pr", "create", "--title", title, "--base", base]
    if body:
        args.extend(["--body", body])
    if repo:
        args.extend(["-R", repo])
    if draft:
        args.append("--draft")
    return await _gh(*args)


@tool(name="gh_pr_list", category="devops")
async def gh_pr_list(repo: str = "", state: str = "open") -> str:
    """List pull requests.

    Args:
        repo: Repository (owner/repo format)
        state: PR state (open, closed, merged, all)
    """
    args = ["pr", "list", "--state", state]
    if repo:
        args.extend(["-R", repo])
    return await _gh(*args)


@tool(name="gh_release_create", category="devops", requires_confirmation=True)
async def gh_release_create(
    tag: str,
    title: str = "",
    notes: str = "",
    repo: str = "",
    draft: bool = False,
    prerelease: bool = False,
) -> str:
    """Create a GitHub release.

    Args:
        tag: Release tag (e.g. v1.0.0)
        title: Release title
        notes: Release notes
        repo: Repository (owner/repo format)
        draft: Create as draft
        prerelease: Mark as pre-release
    """
    args = ["release", "create", tag]
    if title:
        args.extend(["--title", title])
    if notes:
        args.extend(["--notes", notes])
    if repo:
        args.extend(["-R", repo])
    if draft:
        args.append("--draft")
    if prerelease:
        args.append("--prerelease")
    return await _gh(*args)
