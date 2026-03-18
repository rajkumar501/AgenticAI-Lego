"""Agent Evaluator - automated quality assessment (LangSmith Eval alternative).

Run evaluation datasets against agents and score their performance.
100% local, no cloud dependency.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class EvalCase(BaseModel):
    """A single test case for evaluation."""

    id: str = ""
    input: str
    expected_output: str = ""
    expected_tool_calls: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvalResult(BaseModel):
    """Result of evaluating a single case."""

    case_id: str
    input: str
    expected: str
    actual: str
    score: float = 0.0  # 0-1
    passed: bool = False
    latency_ms: float = 0
    tokens_used: int = 0
    tool_calls_made: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class EvalReport(BaseModel):
    """Aggregate evaluation report."""

    name: str
    agent_name: str
    model: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    total_cases: int = 0
    passed: int = 0
    failed: int = 0
    avg_score: float = 0
    avg_latency_ms: float = 0
    total_tokens: int = 0
    results: list[EvalResult] = Field(default_factory=list)

    @property
    def pass_rate(self) -> float:
        return (self.passed / self.total_cases * 100) if self.total_cases else 0


class Evaluator:
    """Run evaluation suites against agents.

    Usage:
        evaluator = Evaluator()
        cases = [
            EvalCase(input="List Docker containers", expected_tool_calls=["docker_ps"]),
            EvalCase(input="What is 2+2?", expected_output="4"),
        ]
        report = await evaluator.run(agent, cases, name="devops-eval")
    """

    async def run(
        self,
        agent: Any,  # Agent instance
        cases: list[EvalCase],
        name: str = "evaluation",
        score_fn: Any | None = None,
    ) -> EvalReport:
        """Run all eval cases against an agent."""
        report = EvalReport(
            name=name,
            agent_name=getattr(agent, "config", None) and agent.config.model or "",
            model=getattr(agent, "llm", None) and getattr(agent.llm, "model", "") or "",
            total_cases=len(cases),
        )

        for case in cases:
            result = await self._run_case(agent, case, score_fn)
            report.results.append(result)
            if result.passed:
                report.passed += 1
            else:
                report.failed += 1
            report.total_tokens += result.tokens_used

        report.avg_score = (
            sum(r.score for r in report.results) / len(report.results)
            if report.results
            else 0
        )
        report.avg_latency_ms = (
            sum(r.latency_ms for r in report.results) / len(report.results)
            if report.results
            else 0
        )

        return report

    async def _run_case(
        self,
        agent: Any,
        case: EvalCase,
        score_fn: Any | None = None,
    ) -> EvalResult:
        """Evaluate a single case."""
        start = time.perf_counter()
        result = EvalResult(case_id=case.id, input=case.input, expected=case.expected_output)

        try:
            response = await agent.run(case.input)
            result.actual = response.answer
            result.latency_ms = (time.perf_counter() - start) * 1000
            result.tokens_used = response.total_tokens

            # Collect tool calls made
            for step in response.steps:
                for tc in step.tool_calls:
                    result.tool_calls_made.append(tc.name)

            # Score the result
            if score_fn:
                result.score = await score_fn(case, response)
            else:
                result.score = self._default_score(case, result)

            result.passed = result.score >= 0.5

        except Exception as e:
            result.errors.append(str(e))
            result.latency_ms = (time.perf_counter() - start) * 1000
            result.score = 0
            result.passed = False

        return result

    def _default_score(self, case: EvalCase, result: EvalResult) -> float:
        """Default scoring: check expected output and expected tool calls."""
        score = 0.0
        checks = 0

        # Check expected output (fuzzy match)
        if case.expected_output:
            checks += 1
            expected_lower = case.expected_output.lower()
            actual_lower = result.actual.lower()
            if expected_lower in actual_lower:
                score += 1.0
            elif any(word in actual_lower for word in expected_lower.split()):
                score += 0.5

        # Check expected tool calls
        if case.expected_tool_calls:
            checks += 1
            matched = sum(1 for tc in case.expected_tool_calls if tc in result.tool_calls_made)
            if case.expected_tool_calls:
                score += matched / len(case.expected_tool_calls)

        # If no checks defined, score based on getting any output
        if checks == 0:
            return 1.0 if result.actual else 0.0

        return score / checks
