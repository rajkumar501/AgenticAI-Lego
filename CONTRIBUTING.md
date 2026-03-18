# Contributing to AgentForge

We love your input! Whether it's:
- Reporting a bug
- Submitting a fix
- Proposing new agent types
- Adding new tools
- Improving documentation

## Development Setup

```bash
git clone https://github.com/rajkumar501/AgenticAI-Lego.git
cd AgenticAI-Lego
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -e ".[all,dev]"
make test
```

## Adding a New Agent

1. Create `src/agentforge/agents/builtin/your_agent.py`
2. Define the `AgentManifest` with system prompt, tools, and capabilities
3. Register in `agents/builtin/__init__.py`
4. Add tests in `tests/unit/test_agents.py`

## Adding a New Tool

```python
from agentforge.tools.registry import tool

@tool(name="my_tool", category="devops")
async def my_tool(param: str) -> str:
    """Description of what this tool does.

    Args:
        param: What this parameter is for
    """
    return "result"
```

## Pull Request Process

1. Fork the repo and create your branch from `main`
2. Run `make lint` and `make test`
3. Update documentation if needed
4. Submit a PR with a clear description
