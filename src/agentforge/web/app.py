"""FastAPI web application with full UI dashboard."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agentforge import __version__
from agentforge.config.settings import Settings
from agentforge.core.agent import Agent
from agentforge.core.llm import OllamaProvider
from agentforge.core.memory import BufferMemory
from agentforge.core.types import AgentConfig, ToolCall
from agentforge.ollama import OllamaManager
from agentforge.tools.registry import get_tools

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="AgentForge", version=__version__)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Mount API v2 router
from agentforge.web.api_v2 import router as api_v2_router
app.include_router(api_v2_router)

settings = Settings()
_sessions: dict[str, Agent] = {}


# ─── API Models ──────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class ChatResponse(BaseModel):
    answer: str
    steps: list[dict[str, Any]]
    total_iterations: int
    duration_ms: float
    model: str


class ModelAction(BaseModel):
    name: str


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _get_or_create_agent(session_id: str) -> Agent:
    if session_id in _sessions:
        return _sessions[session_id]

    tool_cats = settings.agent_tool_categories
    if "devops" in tool_cats:
        import agentforge.tools.devops  # noqa: F401
    if "azure" in tool_cats:
        import agentforge.tools.azure  # noqa: F401
    if "enterprise" in tool_cats:
        import agentforge.tools.enterprise  # noqa: F401
    import agentforge.tools.builtin  # noqa: F401

    tools = get_tools(tool_cats)
    llm = OllamaProvider(
        model=settings.ollama_model,
        base_url=settings.ollama_host,
        context_length=settings.ollama_context_length,
    )
    config = AgentConfig(
        model=settings.ollama_model,
        temperature=settings.ollama_temperature,
        max_iterations=settings.agent_max_iterations,
        require_confirmation=False,  # Web UI handles confirmation differently
    )

    agent = Agent(llm=llm, tools=tools, memory=BufferMemory(), config=config)
    _sessions[session_id] = agent
    return agent


# ─── HTML Pages ──────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    return (STATIC_DIR / "index.html").read_text()


@app.get("/learn", response_class=HTMLResponse)
async def docs_page():
    return (STATIC_DIR / "docs.html").read_text()


# ─── REST API ────────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    manager = OllamaManager(settings.ollama_host)
    health = await manager.health_check()
    return {
        "status": "ok",
        "version": __version__,
        "ollama": health,
        "settings": {
            "model": settings.ollama_model,
            "tool_categories": settings.agent_tool_categories,
        },
    }


@app.get("/api/models")
async def list_models():
    manager = OllamaManager(settings.ollama_host)
    models = await manager.list_models()
    return [m.model_dump() for m in models]


@app.post("/api/models/pull")
async def pull_model(req: ModelAction):
    manager = OllamaManager(settings.ollama_host)
    await manager.pull_model(req.name)
    return {"status": "success", "model": req.name}


@app.delete("/api/models/{name}")
async def delete_model(name: str):
    manager = OllamaManager(settings.ollama_host)
    await manager.remove_model(name)
    return {"status": "deleted"}


@app.get("/api/tools")
async def list_tools_api():
    import agentforge.tools.builtin  # noqa: F401
    try:
        import agentforge.tools.devops  # noqa: F401
    except Exception:
        pass
    try:
        import agentforge.tools.azure  # noqa: F401
    except Exception:
        pass
    try:
        import agentforge.tools.enterprise  # noqa: F401
    except Exception:
        pass

    tools = get_tools()
    return [
        {
            "name": t.name,
            "category": t.category,
            "description": t.description,
            "requires_confirmation": t.requires_confirmation,
            "timeout": t.timeout,
            "parameters": t.parameters_schema,
        }
        for t in sorted(tools, key=lambda x: (x.category, x.name))
    ]


@app.post("/api/chat", response_model=ChatResponse)
async def chat_api(req: ChatRequest):
    agent = _get_or_create_agent(req.session_id)
    response = await agent.run(req.message)

    steps_data = []
    for step in response.steps:
        step_info: dict[str, Any] = {}
        if step.thought:
            step_info["thought"] = step.thought
        if step.tool_calls:
            step_info["tools"] = [
                {"name": tc.name, "arguments": tc.arguments}
                for tc in step.tool_calls
            ]
        if step.tool_results:
            step_info["results"] = [
                {"name": r.name, "success": r.success, "output": r.output[:500], "duration_ms": r.duration_ms}
                for r in step.tool_results
            ]
        if step.final_answer:
            step_info["final_answer"] = True
        steps_data.append(step_info)

    return ChatResponse(
        answer=response.answer,
        steps=steps_data,
        total_iterations=response.total_iterations,
        duration_ms=response.duration_ms,
        model=response.model,
    )


@app.delete("/api/sessions/{session_id}")
async def clear_session(session_id: str):
    if session_id in _sessions:
        del _sessions[session_id]
    return {"status": "cleared"}


# ─── WebSocket for real-time chat ────────────────────────────────────────────

@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    await websocket.accept()
    session_id = uuid4().hex[:8]

    try:
        while True:
            data = await websocket.receive_json()
            message = data.get("message", "")

            if not message:
                continue

            agent = _get_or_create_agent(session_id)

            # Set up callbacks for real-time updates
            async def on_tool_start(tc: ToolCall):
                await websocket.send_json({
                    "type": "tool_start",
                    "name": tc.name,
                    "arguments": tc.arguments,
                })

            async def on_tool_end(result):
                await websocket.send_json({
                    "type": "tool_end",
                    "name": result.name,
                    "success": result.success,
                    "output": result.output[:500] if result.output else "",
                    "error": result.error,
                    "duration_ms": result.duration_ms,
                })

            agent.on_tool_start = on_tool_start
            agent.on_tool_end = on_tool_end

            await websocket.send_json({"type": "thinking"})

            response = await agent.run(message)

            await websocket.send_json({
                "type": "answer",
                "content": response.answer,
                "iterations": response.total_iterations,
                "duration_ms": response.duration_ms,
                "model": response.model,
            })

    except WebSocketDisconnect:
        if session_id in _sessions:
            del _sessions[session_id]
