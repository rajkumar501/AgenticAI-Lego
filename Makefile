.PHONY: install dev test lint format type-check doctor run chat api clean

# Install
install:
	pip install -e .

dev:
	pip install -e ".[all,dev]"

# Run
chat:
	python -m agentforge chat

chat-devops:
	python -m agentforge chat --profile devops

chat-azure:
	python -m agentforge chat --profile azure-admin

chat-enterprise:
	python -m agentforge chat --profile enterprise

chat-full:
	python -m agentforge chat --profile full-stack

run:
	python -m agentforge run "$(QUERY)"

api:
	uvicorn agentforge.api:app --host 0.0.0.0 --port 8000 --reload

# Quality
test:
	pytest tests/ -v --tb=short

test-unit:
	pytest tests/unit/ -v --tb=short

test-integration:
	pytest tests/integration/ -v --tb=short -m integration

lint:
	ruff check src/ tests/

format:
	ruff format src/ tests/
	ruff check --fix src/ tests/

type-check:
	mypy src/agentforge/

# Tools
doctor:
	python -m agentforge doctor

tools:
	python -m agentforge tools list

models:
	python -m agentforge model list

# Clean
clean:
	rm -rf build/ dist/ *.egg-info .pytest_cache .mypy_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
