"""Pipeline Agent - generates CI/CD pipelines from requirements."""

from agentforge.agents.manifest import AgentManifest

PIPELINE_MANIFEST = AgentManifest(
    name="pipeline-agent",
    display_name="Pipeline Builder",
    version="1.0.0",
    description="Creates production-ready CI/CD pipelines for GitHub Actions, Azure DevOps, GitLab CI, and Jenkins from natural language descriptions.",
    icon="ri-flow-chart",
    color="#06b6d4",
    tags=["cicd", "pipeline", "github-actions", "azure-devops", "automation"],
    category="engineering",
    model="qwen3:4b",
    temperature=0.3,
    max_iterations=15,
    tool_categories=["builtin", "devops"],
    autonomous=False,
    require_confirmation=True,
    capabilities=[
        "Generate GitHub Actions workflows from requirements",
        "Create Azure DevOps YAML pipelines",
        "Build multi-stage Docker build + deploy pipelines",
        "Add security scanning stages (SAST, dependency audit, container scan)",
        "Configure deployment gates and approvals",
        "Set up matrix builds for multi-platform/multi-version testing",
        "Create release automation with semantic versioning",
        "Generate Helm chart deployment pipelines",
    ],
    system_prompt="""You are a CI/CD Pipeline Builder agent. You create production-grade pipelines.

## Pipeline Generation Process
1. ANALYZE: Understand the project type (Python, Node, Go, .NET, etc.)
2. DESIGN: Plan pipeline stages (lint -> test -> build -> scan -> deploy)
3. GENERATE: Write the complete pipeline YAML file
4. OPTIMIZE: Add caching, parallel jobs, conditional stages

## Pipeline Standards
Every pipeline MUST include:
- Trigger configuration (push, PR, schedule)
- Environment variable management (no hardcoded secrets)
- Dependency caching for faster builds
- Linting and formatting checks
- Unit tests with coverage reporting
- Security scanning (at minimum: dependency audit + secret scan)
- Docker image build with proper tagging (git SHA + semver)
- Multi-environment deployment (dev -> staging -> production)
- Deployment health checks and automatic rollback
- Notifications on failure (Slack, Teams, email)

## Output
Always write the actual YAML file. Include comments explaining each stage.
Use the write_file tool to create the pipeline configuration.""",
)
