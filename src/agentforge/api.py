"""FastAPI server for programmatic access to AgentForge."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from agentforge import __version__
from agentforge.config.settings import Settings
from agentforge.core.agent import Agent
from agentforge.core.llm import OllamaProvider
from agentforge.core.memory import BufferMemory
from agentforge.core.types import AgentConfig
from agentforge.ollama import OllamaManager
from agentforge.tools.registry import get_tools

app = FastAPI(
    title="AgentForge API",
    version=__version__,
    description="Agentic AI for Enterprise, DevOps & Azure Cloud Automation",
)

settings = Settings()
_sessions: dict[str, Agent] = {}


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    model: str | None = None
    tool_categories: list[str] | None = None
    temperature: float = 0.7
    dry_run: bool = False


class ChatResponse(BaseModel):
    answer: str
    steps: int
    duration_ms: float
    model: str


class ModelPullRequest(BaseModel):
    name: str


def _get_or_create_agent(
    session_id: str,
    model_name: str | None = None,
    tool_categories: list[str] | None = None,
    temperature: float = 0.7,
    dry_run: bool = False,
) -> Agent:
    """Get existing agent session or create new one."""
    if session_id in _sessions:
        return _sessions[session_id]

    model = model_name or settings.ollama_model
    cats = tool_categories or settings.agent_tool_categories

    # Import tool packs
    if "devops" in cats:
        import agentforge.tools.devops  # noqa: F401
    if "azure" in cats:
        import agentforge.tools.azure  # noqa: F401
    if "enterprise" in cats:
        import agentforge.tools.enterprise  # noqa: F401
    import agentforge.tools.builtin  # noqa: F401

    tools = get_tools(cats)
    llm = OllamaProvider(model=model, base_url=settings.ollama_host)
    config = AgentConfig(
        model=model,
        temperature=temperature,
        dry_run=dry_run,
        require_confirmation=False,  # API mode = no interactive confirmation
    )

    agent = Agent(llm=llm, tools=tools, memory=BufferMemory(), config=config)
    _sessions[session_id] = agent
    return agent


@app.get("/api/v1/health")
async def health() -> dict[str, Any]:
    """Health check endpoint."""
    manager = OllamaManager(settings.ollama_host)
    return {
        "status": "ok",
        "version": __version__,
        "ollama": await manager.health_check(),
    }


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    """Send a message and get an agent response."""
    agent = _get_or_create_agent(
        req.session_id,
        req.model,
        req.tool_categories,
        req.temperature,
        req.dry_run,
    )

    try:
        response = await agent.run(req.message)
        return ChatResponse(
            answer=response.answer,
            steps=response.total_iterations,
            duration_ms=response.duration_ms,
            model=response.model,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/chat/stream")
async def chat_stream(req: ChatRequest):
    """Stream chat responses via Server-Sent Events."""

    async def event_generator():
        agent = _get_or_create_agent(req.session_id, req.model, req.tool_categories)
        response = await agent.run(req.message)
        yield {"event": "message", "data": response.answer}
        yield {"event": "done", "data": f"{response.total_iterations} steps, {response.duration_ms:.0f}ms"}

    return EventSourceResponse(event_generator())


@app.get("/api/v1/models")
async def list_models() -> list[dict[str, Any]]:
    """List available Ollama models."""
    manager = OllamaManager(settings.ollama_host)
    models = await manager.list_models()
    return [m.model_dump() for m in models]


@app.post("/api/v1/models/pull")
async def pull_model(req: ModelPullRequest) -> dict[str, str]:
    """Pull a new model from Ollama registry."""
    manager = OllamaManager(settings.ollama_host)
    try:
        await manager.pull_model(req.name)
        return {"status": "success", "model": req.name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/tools")
async def list_tools(category: str | None = None) -> list[dict[str, Any]]:
    """List registered tools."""
    import agentforge.tools.builtin  # noqa: F401

    cats = [category] if category else None
    tools = get_tools(cats)
    return [
        {
            "name": t.name,
            "category": t.category,
            "description": t.description,
            "requires_confirmation": t.requires_confirmation,
            "timeout": t.timeout,
            "parameters": t.parameters_schema,
        }
        for t in tools
    ]


@app.delete("/api/v1/sessions/{session_id}")
async def delete_session(session_id: str) -> dict[str, str]:
    """Delete an agent session."""
    if session_id in _sessions:
        del _sessions[session_id]
        return {"status": "deleted"}
    raise HTTPException(status_code=404, detail="Session not found")
