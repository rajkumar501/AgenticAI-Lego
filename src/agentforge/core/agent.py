"""The ReAct Agent - the heart of the framework."""

from __future__ import annotations

import time
from typing import Any

import structlog

from agentforge.core.llm import LLMProvider, LLMResponse
from agentforge.core.memory import BufferMemory, Memory
from agentforge.core.prompt import DEFAULT_SYSTEM_PROMPT
from agentforge.core.types import (
    AgentConfig,
    AgentResponse,
    Message,
    Role,
    StepResult,
    ToolCall,
)
from agentforge.tools.registry import RegisteredTool, execute_tool

logger = structlog.get_logger()


class Agent:
    """ReAct agent that reasons and acts using tools via Ollama."""

    def __init__(
        self,
        llm: LLMProvider,
        tools: list[RegisteredTool] | None = None,
        memory: Memory | None = None,
        config: AgentConfig | None = None,
    ) -> None:
        self.llm = llm
        self.tools = tools or []
        self.memory = memory or BufferMemory()
        self.config = config or AgentConfig()
        self._tool_map: dict[str, RegisteredTool] = {t.name: t for t in self.tools}

        # Confirmation callback (CLI sets this to prompt the user)
        self.on_confirm: Any = None
        # Stream callback for real-time output
        self.on_stream: Any = None
        # Tool execution callback for UI
        self.on_tool_start: Any = None
        self.on_tool_end: Any = None

    def _build_system_message(self) -> Message:
        prompt = self.config.system_prompt or DEFAULT_SYSTEM_PROMPT
        return Message(role=Role.SYSTEM, content=prompt)

    def _tool_schemas(self) -> list[dict[str, Any]]:
        return [t.to_ollama_schema() for t in self.tools]

    async def run(self, user_input: str) -> AgentResponse:
        """Execute the full ReAct loop for a user query."""
        start = time.perf_counter()

        # Add user message to memory
        user_msg = Message(role=Role.USER, content=user_input)
        await self.memory.add(user_msg)

        steps: list[StepResult] = []
        total_tokens = 0

        for iteration in range(self.config.max_iterations):
            step = await self._step()
            steps.append(step)
            total_tokens += 0  # TODO: track from LLM response

            # If the LLM gave a final answer (no tool calls), we're done
            if step.final_answer is not None:
                duration = (time.perf_counter() - start) * 1000
                return AgentResponse(
                    answer=step.final_answer,
                    steps=steps,
                    total_iterations=iteration + 1,
                    total_tokens=total_tokens,
                    duration_ms=duration,
                    model=self.llm.model if hasattr(self.llm, "model") else "",
                )

            # Execute tool calls
            for tc in step.tool_calls:
                # Check if confirmation is needed
                tool_obj = self._tool_map.get(tc.name)
                if tool_obj and tool_obj.requires_confirmation and self.on_confirm:
                    confirmed = await self.on_confirm(tc)
                    if not confirmed:
                        result_msg = Message(
                            role=Role.TOOL,
                            content=f"User denied execution of {tc.name}",
                        )
                        await self.memory.add(result_msg)
                        continue

                # Notify UI
                if self.on_tool_start:
                    await self.on_tool_start(tc)

                # Execute
                result = await execute_tool(
                    tc.name, tc.arguments, dry_run=self.config.dry_run
                )
                result.tool_call_id = tc.id

                if self.on_tool_end:
                    await self.on_tool_end(result)

                step.tool_results.append(result)

                # Add tool result to memory
                tool_msg = Message(role=Role.TOOL, tool_result=result)
                await self.memory.add(tool_msg)

                logger.info(
                    "tool_executed",
                    tool=tc.name,
                    success=result.success,
                    duration_ms=result.duration_ms,
                )

        # Max iterations reached
        duration = (time.perf_counter() - start) * 1000
        return AgentResponse(
            answer="I reached the maximum number of iterations without a final answer. Here's what I've done so far — please refine your request.",
            steps=steps,
            total_iterations=self.config.max_iterations,
            total_tokens=total_tokens,
            duration_ms=duration,
            model=self.llm.model if hasattr(self.llm, "model") else "",
        )

    async def _step(self) -> StepResult:
        """Single think-act-observe cycle."""
        messages = [self._build_system_message()]
        messages.extend(await self.memory.get_messages())

        schemas = self._tool_schemas() if self.tools else None

        response: LLMResponse = await self.llm.chat(
            messages=messages,
            tools=schemas,
            temperature=self.config.temperature,
        )

        # Add assistant response to memory
        assistant_msg = Message(
            role=Role.ASSISTANT,
            content=response.content,
            tool_calls=response.tool_calls,
        )
        await self.memory.add(assistant_msg)

        # If there are tool calls, return them for execution
        if response.tool_calls:
            return StepResult(
                thought=response.content,
                tool_calls=response.tool_calls,
                raw_response=response.content,
            )

        # No tool calls = final answer
        return StepResult(
            final_answer=response.content,
            raw_response=response.content,
        )

    async def chat(self, user_input: str) -> str:
        """Convenience method — returns just the answer string."""
        response = await self.run(user_input)
        return response.answer
