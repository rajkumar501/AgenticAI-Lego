"""Project Manager - CRUD, agent assignment, task dispatch."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite
import structlog

from agentforge.agents.factory import create_agent_from_manifest
from agentforge.agents.registry import AgentRegistry
from agentforge.projects.models import (
    AgentAssignment,
    AgentTask,
    Project,
    ProjectStatus,
    StatusReport,
    TaskStatus,
)

logger = structlog.get_logger()


class ProjectManager:
    """Manages projects, agent assignments, and task dispatch."""

    def __init__(
        self,
        agent_registry: AgentRegistry,
        db_path: str | Path = "~/.agentforge/projects.db",
    ) -> None:
        self.registry = agent_registry
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._projects: dict[str, Project] = {}
        self._initialized = False

    async def _ensure_db(self) -> None:
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    data TEXT NOT NULL,
                    updated_at REAL DEFAULT (unixepoch('now'))
                )
            """)
            await db.commit()

            # Load existing projects
            cursor = await db.execute("SELECT id, data FROM projects")
            rows = await cursor.fetchall()
            for row in rows:
                try:
                    self._projects[row[0]] = Project.model_validate_json(row[1])
                except Exception:
                    pass
        self._initialized = True

    async def _save_project(self, project: Project) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO projects (id, data) VALUES (?, ?)",
                (project.id, project.model_dump_json()),
            )
            await db.commit()

    # ─── Project CRUD ────────────────────────────────────────────────────────

    async def create_project(
        self, name: str, description: str, owner: str = "admin", tags: list[str] | None = None
    ) -> Project:
        await self._ensure_db()
        project = Project(name=name, description=description, owner=owner, tags=tags or [])
        self._projects[project.id] = project
        await self._save_project(project)
        logger.info("project_created", id=project.id, name=name)
        return project

    async def get_project(self, project_id: str) -> Project | None:
        await self._ensure_db()
        return self._projects.get(project_id)

    async def list_projects(self, owner: str | None = None) -> list[Project]:
        await self._ensure_db()
        projects = list(self._projects.values())
        if owner:
            projects = [p for p in projects if p.owner == owner]
        return sorted(projects, key=lambda p: p.created_at, reverse=True)

    async def delete_project(self, project_id: str) -> bool:
        if project_id in self._projects:
            del self._projects[project_id]
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
                await db.commit()
            return True
        return False

    # ─── Agent Assignment ────────────────────────────────────────────────────

    async def assign_agent(
        self, project_id: str, agent_name: str, role: str = "primary"
    ) -> AgentAssignment | None:
        project = await self.get_project(project_id)
        if not project:
            return None

        manifest = self.registry.get_agent(agent_name)
        if not manifest:
            return None

        assignment = AgentAssignment(agent_name=agent_name, role=role)
        project.agents.append(assignment)
        await self._save_project(project)
        logger.info("agent_assigned", project=project_id, agent=agent_name, role=role)
        return assignment

    async def remove_agent(self, project_id: str, agent_name: str) -> bool:
        project = await self.get_project(project_id)
        if not project:
            return False
        project.agents = [a for a in project.agents if a.agent_name != agent_name]
        await self._save_project(project)
        return True

    # ─── Task Management ─────────────────────────────────────────────────────

    async def create_task(
        self,
        project_id: str,
        title: str,
        description: str,
        assigned_agent: str,
        priority: int = 2,
    ) -> AgentTask | None:
        project = await self.get_project(project_id)
        if not project:
            return None

        task = AgentTask(
            project_id=project_id,
            title=title,
            description=description,
            assigned_agent=assigned_agent,
            priority=priority,
        )
        project.tasks.append(task)
        await self._save_project(project)
        logger.info("task_created", project=project_id, task=task.id, agent=assigned_agent)
        return task

    async def dispatch_task(self, project_id: str, task_id: str) -> AgentTask | None:
        """Execute a task by creating an agent and running it."""
        project = await self.get_project(project_id)
        if not project:
            return None

        task = next((t for t in project.tasks if t.id == task_id), None)
        if not task:
            return None

        manifest = self.registry.get_agent(task.assigned_agent)
        if not manifest:
            task.status = TaskStatus.FAILED
            task.error = f"Agent '{task.assigned_agent}' not found in registry"
            await self._save_project(project)
            return task

        task.status = TaskStatus.IN_PROGRESS
        task.started_at = datetime.now(timezone.utc)
        await self._save_project(project)

        try:
            start = time.perf_counter()
            agent = await create_agent_from_manifest(manifest)
            response = await agent.run(
                f"Project: {project.name}\nTask: {task.title}\n\n{task.description}"
            )

            task.status = TaskStatus.COMPLETED
            task.result = response.answer
            task.steps_taken = response.total_iterations
            task.duration_ms = (time.perf_counter() - start) * 1000
            task.completed_at = datetime.now(timezone.utc)

            logger.info("task_completed", task=task_id, duration_ms=task.duration_ms)

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.now(timezone.utc)
            logger.error("task_failed", task=task_id, error=str(e))

        await self._save_project(project)
        return task

    # ─── Reporting ───────────────────────────────────────────────────────────

    async def get_status_report(self, project_id: str) -> StatusReport | None:
        project = await self.get_project(project_id)
        if not project:
            return None

        return StatusReport(
            project_id=project.id,
            project_name=project.name,
            agents_assigned=len(project.agents),
            tasks_total=len(project.tasks),
            tasks_completed=sum(1 for t in project.tasks if t.status == TaskStatus.COMPLETED),
            tasks_pending=sum(1 for t in project.tasks if t.status in (TaskStatus.PENDING, TaskStatus.QUEUED)),
            tasks_failed=sum(1 for t in project.tasks if t.status == TaskStatus.FAILED),
        )
