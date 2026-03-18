"""Project management - assign agents to projects, track tasks."""

from agentforge.projects.models import Project, AgentAssignment, AgentTask
from agentforge.projects.manager import ProjectManager

__all__ = ["Project", "AgentAssignment", "AgentTask", "ProjectManager"]
