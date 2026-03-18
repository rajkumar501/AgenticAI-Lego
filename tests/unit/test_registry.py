"""Tests for the tool registry and @tool decorator."""

import pytest

from agentforge.tools.registry import (
    clear_registry,
    execute_tool,
    get_tool,
    get_tools,
    tool,
)


def test_register_sync_tool():
    @tool(name="test_sync", category="test")
    def my_tool(name: str, count: int = 5) -> str:
        """A test tool that does something.

        Args:
            name: The name to process
            count: How many times to repeat
        """
        return f"{name} x {count}"

    t = get_tool("test_sync")
    assert t is not None
    assert t.name == "test_sync"
    assert t.category == "test"
    assert t.description == "A test tool that does something."


def test_register_async_tool():
    @tool(name="test_async", category="test")
    async def my_async_tool(query: str) -> str:
        """Search for something."""
        return f"results for {query}"

    t = get_tool("test_async")
    assert t is not None
    assert t.name == "test_async"


def test_tool_schema_generation():
    @tool(name="schema_test", category="test")
    def typed_tool(name: str, count: int = 5, verbose: bool = False) -> str:
        """A tool with typed params.

        Args:
            name: The name
            count: The count
            verbose: Enable verbose output
        """
        return "ok"

    t = get_tool("schema_test")
    schema = t.parameters_schema
    assert schema["type"] == "object"
    assert "name" in schema["properties"]
    assert schema["properties"]["name"]["type"] == "string"
    assert schema["properties"]["count"]["type"] == "integer"
    assert schema["properties"]["verbose"]["type"] == "boolean"
    assert "name" in schema["required"]
    assert "count" not in schema["required"]


def test_get_tools_by_category():
    @tool(name="cat_a_1", category="cat_a")
    def tool_a1() -> str:
        """Tool in cat A."""
        return ""

    @tool(name="cat_b_1", category="cat_b")
    def tool_b1() -> str:
        """Tool in cat B."""
        return ""

    @tool(name="cat_a_2", category="cat_a")
    def tool_a2() -> str:
        """Another tool in cat A."""
        return ""

    cat_a_tools = get_tools(["cat_a"])
    assert len(cat_a_tools) == 2

    all_tools = get_tools()
    assert len(all_tools) == 3


@pytest.mark.asyncio
async def test_execute_tool():
    @tool(name="exec_test", category="test")
    async def exec_tool(msg: str) -> str:
        """Echo a message."""
        return f"echo: {msg}"

    result = await execute_tool("exec_test", {"msg": "hello"})
    assert result.success
    assert result.output == "echo: hello"
    assert result.duration_ms > 0


@pytest.mark.asyncio
async def test_execute_unknown_tool():
    result = await execute_tool("nonexistent", {})
    assert not result.success
    assert "Unknown tool" in result.error


@pytest.mark.asyncio
async def test_execute_tool_dry_run():
    @tool(name="dry_test", category="test")
    async def destructive_tool() -> str:
        """Do something destructive."""
        return "destroyed"

    result = await execute_tool("dry_test", {}, dry_run=True)
    assert result.success
    assert "DRY RUN" in result.output


def test_tool_ollama_schema():
    @tool(name="ollama_schema_test", category="test")
    def test_tool(x: str) -> str:
        """A tool for Ollama."""
        return x

    t = get_tool("ollama_schema_test")
    schema = t.to_ollama_schema()
    assert schema["type"] == "function"
    assert schema["function"]["name"] == "ollama_schema_test"
    assert "parameters" in schema["function"]
