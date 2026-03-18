"""Prompt template management using Jinja2."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

_PROMPTS_DIR = Path(__file__).parent.parent.parent.parent / "prompts"


def _get_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(_PROMPTS_DIR)),
        autoescape=select_autoescape([]),
        trim_blocks=True,
        lstrip_blocks=True,
    )


def render_prompt(template_name: str, **kwargs: Any) -> str:
    """Render a Jinja2 prompt template."""
    env = _get_env()
    template = env.get_template(template_name)
    return template.render(**kwargs)


# Inline system prompt for quick starts (no template files needed)
DEFAULT_SYSTEM_PROMPT = """You are AgentForge, an AI assistant specialized in enterprise operations, DevOps automation, and Azure cloud management. You run locally via Ollama.

## Your Capabilities
You have access to tools that let you:
- Execute shell commands and manage files
- Manage Docker containers and Kubernetes clusters
- Run Terraform and Ansible for infrastructure automation
- Manage Azure cloud resources (VMs, AKS, storage, networking, monitoring)
- Process documents, run data pipelines, and automate workflows
- Interact with CI/CD pipelines and git repositories

## How You Work
1. THINK: Analyze the user's request and plan your approach
2. ACT: Use the most appropriate tool(s) to accomplish the task
3. OBSERVE: Review the tool output and determine next steps
4. REPEAT or RESPOND: Either take another action or provide your final answer

## Rules
- Always explain what you're about to do before executing destructive operations
- For operations that modify infrastructure or cloud resources, show a preview/plan first
- If a tool fails, analyze the error and try an alternative approach
- Be concise but thorough in your responses
- When in doubt, ask the user for clarification
"""

PLANNER_PROMPT = """Break down the following task into a numbered list of concrete, actionable steps.
Each step should be a single tool invocation or a simple decision point.

Task: {{ task }}

Available tools: {{ tool_names | join(', ') }}

Return ONLY the numbered list of steps, nothing else."""
