"""Tool registry with decorator-based registration and auto schema generation."""

from __future__ import annotations

import asyncio
import inspect
import time
from functools import wraps
from typing import Any, Callable, get_type_hints

from agentforge.core.types import ToolResult
from agentforge.tools.base import BaseTool, ToolExecutionError

# Global registry
_REGISTRY: dict[str, RegisteredTool] = {}


def _python_type_to_json(py_type: Any) -> dict[str, Any]:
    """Convert a Python type hint to JSON Schema type."""
    origin = getattr(py_type, "__origin__", None)

    if py_type is str:
        return {"type": "string"}
    elif py_type is int:
        return {"type": "integer"}
    elif py_type is float:
        return {"type": "number"}
    elif py_type is bool:
        return {"type": "boolean"}
    elif origin is list:
        args = getattr(py_type, "__args__", (Any,))
        return {"type": "array", "items": _python_type_to_json(args[0])}
    elif origin is dict:
        return {"type": "object"}
    else:
        return {"type": "string"}


def _generate_schema(func: Callable[..., Any]) -> dict[str, Any]:
    """Auto-generate JSON Schema from function signature and docstring."""
    hints = get_type_hints(func)
    sig = inspect.signature(func)
    doc = inspect.getdoc(func) or ""

    # Parse parameter descriptions from docstring (Google style)
    param_docs: dict[str, str] = {}
    in_args = False
    for line in doc.split("\n"):
        stripped = line.strip()
        if stripped.lower().startswith("args:"):
            in_args = True
            continue
        if in_args:
            if stripped and not stripped.startswith(("returns:", "raises:", "example")):
                if ":" in stripped:
                    pname, pdesc = stripped.split(":", 1)
                    param_docs[pname.strip()] = pdesc.strip()
            else:
                in_args = False

    properties: dict[str, Any] = {}
    required: list[str] = []

    for param_name, param in sig.parameters.items():
        if param_name in ("self", "cls"):
            continue

        py_type = hints.get(param_name, str)
        schema = _python_type_to_json(py_type)

        if param_name in param_docs:
            schema["description"] = param_docs[param_name]

        if param.default is inspect.Parameter.empty:
            required.append(param_name)
        elif param.default is not None:
            schema["default"] = param.default

        properties[param_name] = schema

    return {
        "type": "object",
        "properties": properties,
        "required": required,
    }


class RegisteredTool(BaseTool):
    """A tool created from a decorated function."""

    def __init__(
        self,
        func: Callable[..., Any],
        name: str,
        category: str,
        requires_confirmation: bool,
        timeout: int,
    ) -> None:
        self._func = func
        self.name = name
        self.description = (inspect.getdoc(func) or "").split("\n")[0]  # First line of docstring
        self.category = category
        self.requires_confirmation = requires_confirmation
        self.timeout = timeout
        self.parameters_schema = _generate_schema(func)

    async def execute(self, **kwargs: Any) -> str:
        """Execute the wrapped function."""
        if asyncio.iscoroutinefunction(self._func):
            result = await self._func(**kwargs)
        else:
            result = await asyncio.to_thread(self._func, **kwargs)
        return str(result) if result is not None else ""


def tool(
    name: str | None = None,
    category: str = "builtin",
    requires_confirmation: bool = False,
    timeout: int = 30,
) -> Callable[..., Any]:
    """Decorator to register a function as an agent tool.

    Usage:
        @tool(name="docker_ps", category="devops")
        async def docker_ps(all: bool = False) -> str:
            '''List running Docker containers.'''
            ...
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        tool_name = name or func.__name__
        registered = RegisteredTool(
            func=func,
            name=tool_name,
            category=category,
            requires_confirmation=requires_confirmation,
            timeout=timeout,
        )
        _REGISTRY[tool_name] = registered

        @wraps(func)
        async def wrapper(**kwargs: Any) -> str:
            return await registered.execute(**kwargs)

        wrapper._tool = registered  # type: ignore[attr-defined]
        return wrapper

    return decorator


async def execute_tool(
    tool_name: str,
    arguments: dict[str, Any],
    dry_run: bool = False,
) -> ToolResult:
    """Execute a registered tool by name."""
    registered_tool = _REGISTRY.get(tool_name)
    if not registered_tool:
        return ToolResult(
            tool_call_id="",
            name=tool_name,
            success=False,
            error=f"Unknown tool: {tool_name}",
        )

    if dry_run:
        return ToolResult(
            tool_call_id="",
            name=tool_name,
            success=True,
            output=f"[DRY RUN] Would execute {tool_name} with args: {arguments}",
        )

    start = time.perf_counter()
    try:
        result = await asyncio.wait_for(
            registered_tool.execute(**arguments),
            timeout=registered_tool.timeout,
        )
        duration = (time.perf_counter() - start) * 1000
        return ToolResult(
            tool_call_id="",
            name=tool_name,
            success=True,
            output=result,
            duration_ms=duration,
        )
    except asyncio.TimeoutError:
        return ToolResult(
            tool_call_id="",
            name=tool_name,
            success=False,
            error=f"Tool '{tool_name}' timed out after {registered_tool.timeout}s",
            duration_ms=registered_tool.timeout * 1000,
        )
    except ToolExecutionError as e:
        duration = (time.perf_counter() - start) * 1000
        return ToolResult(
            tool_call_id="",
            name=tool_name,
            success=False,
            error=str(e),
            duration_ms=duration,
        )
    except Exception as e:
        duration = (time.perf_counter() - start) * 1000
        return ToolResult(
            tool_call_id="",
            name=tool_name,
            success=False,
            error=f"{type(e).__name__}: {e}",
            duration_ms=duration,
        )


def get_tools(categories: list[str] | None = None) -> list[RegisteredTool]:
    """Get all registered tools, optionally filtered by category."""
    tools = list(_REGISTRY.values())
    if categories:
        tools = [t for t in tools if t.category in categories]
    return tools


def get_tool(name: str) -> RegisteredTool | None:
    """Get a specific tool by name."""
    return _REGISTRY.get(name)


def clear_registry() -> None:
    """Clear all registered tools (for testing)."""
    _REGISTRY.clear()
