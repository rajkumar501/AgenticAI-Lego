"""Tests for memory implementations."""

import pytest

from agentforge.core.memory import BufferMemory, PersistentMemory
from agentforge.core.types import Message, Role


@pytest.mark.asyncio
async def test_buffer_memory_add_and_get():
    mem = BufferMemory(max_messages=10)
    await mem.add(Message(role=Role.USER, content="Hello"))
    await mem.add(Message(role=Role.ASSISTANT, content="Hi!"))

    messages = await mem.get_messages()
    assert len(messages) == 2
    assert messages[0].content == "Hello"
    assert messages[1].content == "Hi!"


@pytest.mark.asyncio
async def test_buffer_memory_sliding_window():
    mem = BufferMemory(max_messages=3)
    for i in range(5):
        await mem.add(Message(role=Role.USER, content=f"Message {i}"))

    messages = await mem.get_messages()
    assert len(messages) == 3
    assert messages[0].content == "Message 2"
    assert messages[2].content == "Message 4"


@pytest.mark.asyncio
async def test_buffer_memory_clear():
    mem = BufferMemory()
    await mem.add(Message(role=Role.USER, content="test"))
    assert await mem.size() == 1

    await mem.clear()
    assert await mem.size() == 0


@pytest.mark.asyncio
async def test_persistent_memory(tmp_path):
    db_path = tmp_path / "test_memory.db"
    mem = PersistentMemory(db_path=db_path)

    await mem.add(Message(role=Role.USER, content="Remember this"))
    await mem.add(Message(role=Role.ASSISTANT, content="I will!"))

    messages = await mem.get_messages()
    assert len(messages) == 2
    assert messages[0].content == "Remember this"

    # Test persistence - create new instance
    mem2 = PersistentMemory(db_path=db_path)
    messages2 = await mem2.get_messages()
    assert len(messages2) == 2


@pytest.mark.asyncio
async def test_persistent_memory_clear(tmp_path):
    db_path = tmp_path / "test_clear.db"
    mem = PersistentMemory(db_path=db_path)

    await mem.add(Message(role=Role.USER, content="temp"))
    await mem.clear()

    assert await mem.size() == 0
