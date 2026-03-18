"""API v2 - Agent Pool, Projects, Auto-Heal, Observability, LLM Studio."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from agentforge.agents.registry import AgentRegistry
from agentforge.enterprise.audit import AuditEntry, AuditLog
from agentforge.enterprise.metrics import MetricsCollector
from agentforge.observability.tracer import Tracer
from agentforge.projects.manager import ProjectManager
from agentforge.studio.manager import ModelRecipe, ModelStudio

router = APIRouter(prefix="/api/v2", tags=["v2"])

# Singletons (initialized on first access)
_registry: AgentRegistry | None = None
_project_mgr: ProjectManager | None = None
_tracer: Tracer | None = None
_audit: AuditLog | None = None
_metrics: MetricsCollector | None = None
_studio: ModelStudio | None = None


def _get_registry() -> AgentRegistry:
    global _registry
    if not _registry:
        import agentforge.agents.builtin  # noqa: F401
        _registry = AgentRegistry()
        _registry.discover()
    return _registry


def _get_project_mgr() -> ProjectManager:
    global _project_mgr
    if not _project_mgr:
        _project_mgr = ProjectManager(_get_registry())
    return _project_mgr


def _get_tracer() -> Tracer:
    global _tracer
    if not _tracer:
        _tracer = Tracer()
    return _tracer


def _get_audit() -> AuditLog:
    global _audit
    if not _audit:
        _audit = AuditLog()
    return _audit


def _get_metrics() -> MetricsCollector:
    global _metrics
    if not _metrics:
        _metrics = MetricsCollector()
    return _metrics


def _get_studio() -> ModelStudio:
    global _studio
    if not _studio:
        _studio = ModelStudio()
    return _studio


# ─── Request Models ──────────────────────────────────────────────────────────

class CreateProjectRequest(BaseModel):
    name: str
    description: str
    owner: str = "admin"
    tags: list[str] = []


class AssignAgentRequest(BaseModel):
    agent_name: str
    role: str = "primary"


class CreateTaskRequest(BaseModel):
    title: str
    description: str
    assigned_agent: str
    priority: int = 2


class CreateModelRequest(BaseModel):
    name: str
    base_model: str = "llama3.1:8b"
    system_prompt: str = ""
    temperature: float = 0.7
    context_length: int = 8192
    parameters: dict[str, Any] = {}


class BenchmarkRequest(BaseModel):
    model: str
    prompts: list[str]


class FeedbackRequest(BaseModel):
    score: float
    comment: str = ""


# ─── Agent Pool Endpoints ────────────────────────────────────────────────────

@router.get("/agents")
async def list_agents(category: str | None = None, tag: str | None = None):
    """List all agents in the registry."""
    registry = _get_registry()
    tags = [tag] if tag else None
    agents = registry.list_agents(tags=tags, category=category)
    return [a.model_dump() for a in agents]


@router.get("/agents/{name}")
async def get_agent(name: str):
    """Get a specific agent manifest."""
    registry = _get_registry()
    agent = registry.get_agent(name)
    if not agent:
        raise HTTPException(404, f"Agent '{name}' not found")
    return agent.model_dump()


@router.get("/agents/search/{query}")
async def search_agents(query: str):
    """Search agents by name, description, or tags."""
    registry = _get_registry()
    results = registry.search(query)
    return [a.model_dump() for a in results]


# ─── Project Endpoints ───────────────────────────────────────────────────────

@router.post("/projects")
async def create_project(req: CreateProjectRequest):
    mgr = _get_project_mgr()
    project = await mgr.create_project(req.name, req.description, req.owner, req.tags)
    return project.model_dump()


@router.get("/projects")
async def list_projects(owner: str | None = None):
    mgr = _get_project_mgr()
    projects = await mgr.list_projects(owner)
    return [p.model_dump() for p in projects]


@router.get("/projects/{project_id}")
async def get_project(project_id: str):
    mgr = _get_project_mgr()
    project = await mgr.get_project(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project.model_dump()


@router.delete("/projects/{project_id}")
async def delete_project(project_id: str):
    mgr = _get_project_mgr()
    if not await mgr.delete_project(project_id):
        raise HTTPException(404, "Project not found")
    return {"status": "deleted"}


@router.post("/projects/{project_id}/agents")
async def assign_agent(project_id: str, req: AssignAgentRequest):
    mgr = _get_project_mgr()
    assignment = await mgr.assign_agent(project_id, req.agent_name, req.role)
    if not assignment:
        raise HTTPException(400, "Failed to assign agent")
    return assignment.model_dump()


@router.post("/projects/{project_id}/tasks")
async def create_task(project_id: str, req: CreateTaskRequest):
    mgr = _get_project_mgr()
    task = await mgr.create_task(project_id, req.title, req.description, req.assigned_agent, req.priority)
    if not task:
        raise HTTPException(400, "Failed to create task")
    return task.model_dump()


@router.post("/projects/{project_id}/tasks/{task_id}/dispatch")
async def dispatch_task(project_id: str, task_id: str):
    mgr = _get_project_mgr()
    task = await mgr.dispatch_task(project_id, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    return task.model_dump()


@router.get("/projects/{project_id}/report")
async def project_report(project_id: str):
    mgr = _get_project_mgr()
    report = await mgr.get_status_report(project_id)
    if not report:
        raise HTTPException(404, "Project not found")
    return report.model_dump()


# ─── Observability Endpoints (LangSmith replacement) ─────────────────────────

@router.get("/traces")
async def list_traces(limit: int = 50, agent_name: str | None = None):
    tracer = _get_tracer()
    traces = await tracer.list_traces(limit=limit, agent_name=agent_name)
    return [t.model_dump() for t in traces]


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: str):
    tracer = _get_tracer()
    trace = await tracer.get_trace(trace_id)
    if not trace:
        raise HTTPException(404, "Trace not found")
    return trace.model_dump()


@router.post("/traces/{trace_id}/feedback")
async def add_feedback(trace_id: str, req: FeedbackRequest):
    tracer = _get_tracer()
    await tracer.add_feedback(trace_id, req.score, req.comment)
    return {"status": "ok"}


@router.get("/traces/stats/overview")
async def trace_stats(agent_name: str | None = None):
    tracer = _get_tracer()
    return await tracer.get_stats(agent_name)


@router.get("/traces/stats/token-usage")
async def token_usage():
    tracer = _get_tracer()
    return await tracer.get_token_usage_by_agent()


# ─── Audit Endpoints ─────────────────────────────────────────────────────────

@router.get("/audit")
async def query_audit(agent_name: str | None = None, action: str | None = None, limit: int = 100):
    audit = _get_audit()
    entries = await audit.query(agent_name=agent_name, action=action, limit=limit)
    return [e.model_dump() for e in entries]


# ─── Dashboard Endpoint ──────────────────────────────────────────────────────

@router.get("/dashboard")
async def dashboard_data():
    registry = _get_registry()
    metrics = _get_metrics()
    tracer = _get_tracer()
    mgr = _get_project_mgr()

    projects = await mgr.list_projects()
    trace_stats = await tracer.get_stats()

    return {
        "agents": {
            "total": registry.count,
            "list": [{"name": a.name, "display_name": a.display_name, "category": a.category, "icon": a.icon, "color": a.color} for a in registry.list_agents()],
        },
        "projects": {
            "total": len(projects),
            "active": sum(1 for p in projects if p.status == "active"),
            "list": [{"id": p.id, "name": p.name, "agents": p.active_agents, "tasks_done": p.completed_tasks, "tasks_pending": p.pending_tasks} for p in projects[:10]],
        },
        "traces": trace_stats,
        "metrics": metrics.get_dashboard_data(),
    }


# ─── LLM Studio Endpoints ───────────────────────────────────────────────────

@router.get("/studio/models")
async def list_studio_models():
    studio = _get_studio()
    models = await studio.list_models()
    return [m.model_dump() for m in models]


@router.get("/studio/recipes")
async def list_recipes():
    studio = _get_studio()
    return studio.list_recipes()


@router.post("/studio/models/create")
async def create_custom_model(req: CreateModelRequest):
    studio = _get_studio()
    recipe = ModelRecipe(
        name=req.name,
        base_model=req.base_model,
        system_prompt=req.system_prompt,
        temperature=req.temperature,
        context_length=req.context_length,
        parameters=req.parameters,
    )
    try:
        result = await studio.create_model(recipe)
        return {"status": "created", "model": req.name, "output": result}
    except RuntimeError as e:
        raise HTTPException(500, str(e))


@router.post("/studio/models/benchmark")
async def benchmark_model(req: BenchmarkRequest):
    studio = _get_studio()
    return await studio.benchmark_model(req.model, req.prompts)


@router.get("/studio/recipes/{name}/export")
async def export_recipe(name: str):
    studio = _get_studio()
    try:
        modelfile = studio.export_recipe(name)
        return {"name": name, "modelfile": modelfile}
    except FileNotFoundError:
        raise HTTPException(404, f"Recipe '{name}' not found")
