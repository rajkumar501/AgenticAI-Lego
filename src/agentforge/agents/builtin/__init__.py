"""Built-in specialized agents - auto-registered on import."""

from agentforge.agents.builtin.sre import SRE_MANIFEST
from agentforge.agents.builtin.devops import DEVOPS_MANIFEST
from agentforge.agents.builtin.security import SECURITY_MANIFEST
from agentforge.agents.builtin.terraform import TERRAFORM_MANIFEST
from agentforge.agents.builtin.pipeline import PIPELINE_MANIFEST
from agentforge.agents.builtin.resolver import RESOLVER_MANIFEST
from agentforge.agents.builtin.cloud_architect import CLOUD_ARCHITECT_MANIFEST
from agentforge.agents.registry import register_builtin

# Auto-register all built-in agents
for _manifest in [
    SRE_MANIFEST, DEVOPS_MANIFEST, SECURITY_MANIFEST,
    TERRAFORM_MANIFEST, PIPELINE_MANIFEST, RESOLVER_MANIFEST,
    CLOUD_ARCHITECT_MANIFEST,
]:
    register_builtin(_manifest)

__all__ = [
    "SRE_MANIFEST", "DEVOPS_MANIFEST", "SECURITY_MANIFEST",
    "TERRAFORM_MANIFEST", "PIPELINE_MANIFEST", "RESOLVER_MANIFEST",
    "CLOUD_ARCHITECT_MANIFEST",
]
