"""Git operations tools."""

from __future__ import annotations

import asyncio

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


async def _git(*args: str, cwd: str = ".") -> str:
    proc = await asyncio.create_subprocess_exec(
        "git", *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise ToolExecutionError(f"git {' '.join(args)} failed: {stderr.decode()}")
    return stdout.decode().strip()


@tool(name="git_status", category="devops")
async def git_status(repo_path: str = ".") -> str:
    """Show git working tree status.

    Args:
        repo_path: Path to git repository
    """
    return await _git("status", "--short", "--branch", cwd=repo_path)


@tool(name="git_diff", category="devops")
async def git_diff(repo_path: str = ".", staged: bool = False, file: str = "") -> str:
    """Show git diff of changes.

    Args:
        repo_path: Path to git repository
        staged: Show staged changes only
        file: Specific file to diff
    """
    args = ["diff", "--stat"]
    if staged:
        args.append("--cached")
    if file:
        args.extend(["--", file])
    return await _git(*args, cwd=repo_path)


@tool(name="git_log", category="devops")
async def git_log(repo_path: str = ".", count: int = 10, oneline: bool = True) -> str:
    """Show recent git commit history.

    Args:
        repo_path: Path to git repository
        count: Number of commits to show
        oneline: Use one-line format
    """
    args = ["log", f"-{count}"]
    if oneline:
        args.append("--oneline")
    else:
        args.extend(["--format=%H %an <%ae> %s (%cr)"])
    return await _git(*args, cwd=repo_path)


@tool(name="git_branch", category="devops")
async def git_branch(repo_path: str = ".", all: bool = False) -> str:
    """List git branches.

    Args:
        repo_path: Path to git repository
        all: Show remote branches too
    """
    args = ["branch", "-v"]
    if all:
        args.append("-a")
    return await _git(*args, cwd=repo_path)


@tool(name="git_checkout", category="devops", requires_confirmation=True)
async def git_checkout(branch: str, repo_path: str = ".", create: bool = False) -> str:
    """Switch to a git branch.

    Args:
        branch: Branch name
        repo_path: Path to git repository
        create: Create the branch if it doesn't exist
    """
    args = ["checkout"]
    if create:
        args.append("-b")
    args.append(branch)
    return await _git(*args, cwd=repo_path)


@tool(name="git_commit", category="devops", requires_confirmation=True)
async def git_commit(message: str, repo_path: str = ".", add_all: bool = False) -> str:
    """Create a git commit.

    Args:
        message: Commit message
        repo_path: Path to git repository
        add_all: Stage all changes before committing
    """
    if add_all:
        await _git("add", "-A", cwd=repo_path)
    return await _git("commit", "-m", message, cwd=repo_path)


@tool(name="git_push", category="devops", requires_confirmation=True)
async def git_push(repo_path: str = ".", remote: str = "origin", branch: str = "") -> str:
    """Push commits to remote.

    Args:
        repo_path: Path to git repository
        remote: Remote name
        branch: Branch to push (empty for current)
    """
    args = ["push", remote]
    if branch:
        args.append(branch)
    return await _git(*args, cwd=repo_path)


@tool(name="git_clone", category="devops", requires_confirmation=True, timeout=120)
async def git_clone(url: str, dest: str = "", depth: int = 0) -> str:
    """Clone a git repository.

    Args:
        url: Repository URL
        dest: Destination directory
        depth: Shallow clone depth (0 for full clone)
    """
    args = ["clone"]
    if depth > 0:
        args.extend(["--depth", str(depth)])
    args.append(url)
    if dest:
        args.append(dest)
    return await _git(*args)
