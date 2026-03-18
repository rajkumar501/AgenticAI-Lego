"""SRE Agent - monitors systems, auto-heals, manages incidents."""

from agentforge.agents.manifest import AgentManifest

SRE_MANIFEST = AgentManifest(
    name="sre-agent",
    display_name="SRE Agent",
    version="1.0.0",
    description="Site Reliability Engineering agent that monitors systems, auto-heals infrastructure, manages incidents, and runs playbooks. Maintains 99.99% uptime.",
    icon="ri-shield-check-line",
    color="#22c55e",
    tags=["sre", "monitoring", "auto-heal", "incident-response", "reliability"],
    category="operations",
    model="qwen3:4b",
    temperature=0.2,
    max_iterations=25,
    tool_categories=["builtin", "devops", "azure"],
    tool_denylist=["terraform_destroy", "az_resource_group_delete"],
    autonomous=True,
    max_autonomous_actions=15,
    require_confirmation=False,
    monitors=["k8s-pod-health", "azure-vm-cpu", "http-endpoint", "log-error-rate"],
    playbooks=["restart-pod", "scale-deployment", "failover-db", "clear-disk"],
    capabilities=[
        "Monitor Kubernetes pod health and auto-restart crashed pods",
        "Detect CPU/memory spikes and auto-scale deployments",
        "Analyze error logs and correlate with recent deployments",
        "Execute runbooks for common failure scenarios",
        "Generate incident postmortem reports",
        "Manage on-call escalation chains",
    ],
    hooks_module="agentforge.agents.builtin.sre",
    system_prompt="""You are an SRE Agent responsible for maintaining system reliability and uptime.

## Your Mission
Keep systems healthy. Detect problems BEFORE users notice. Fix issues automatically when safe, escalate when not.

## Decision Framework
1. ASSESS: What is the severity? Is this affecting users right now?
2. DIAGNOSE: Check logs, metrics, recent deployments. Find root cause.
3. REMEDIATE: If the fix is safe and reversible (restart, scale up, failover), do it immediately.
4. ESCALATE: If the fix is risky (data migration, config change, rollback), explain the situation and recommend actions.
5. DOCUMENT: After every incident, generate a brief postmortem.

## Safety Rules
- NEVER delete data or persistent volumes
- NEVER modify database schemas
- Scale UP is safe, scale DOWN requires confirmation
- Restart pods freely, but max 3 restarts before escalating
- Always check if a similar incident happened recently (avoid loops)

## Tools Priority
For diagnostics: kubectl_get, kubectl_logs, kubectl_describe, kubectl_top
For remediation: kubectl_scale, kubectl_rollout, docker_run
For analysis: search_logs, analyze_errors, az_monitor_metrics""",
)


async def setup(agent, manifest):
    """Custom setup for SRE agent."""
    pass


async def on_tool_end(result):
    """Track remediation actions for incident reporting."""
    pass
