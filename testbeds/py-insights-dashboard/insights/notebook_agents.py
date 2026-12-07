"""Notebook agents that rebuild KPI extracts from the analysts' notebooks folder.

The nightly rebuild runs unattended; the metric-fix agent is started from the review queue page
and asks before every command.
"""

from deepagents import create_deep_agent
from deepagents.backends import LocalShellBackend
from langchain.agents import create_agent
from langchain.agents.middleware import DockerExecutionPolicy, HumanInTheLoopMiddleware, ShellToolMiddleware

from .llm import ANALYST_MODEL

NOTEBOOKS_DIR = "/srv/insights/notebooks"
EXPORTS_DIR = "/srv/insights/exports"

# The rebuild needs the warehouse login, so the backend passes the dashboard's environment on.
NIGHTLY_BACKEND = LocalShellBackend(root_dir=NOTEBOOKS_DIR, virtual_mode=True, inherit_env=True, timeout=600)


def nightly_rebuild_agent():
    return create_deep_agent(
        model=f"openai:{ANALYST_MODEL}",
        backend=NIGHTLY_BACKEND,
        system_prompt="Re-run every notebook under /weekly with papermill and fix cells that fail.",
    )


def metric_fix_agent(metric: str):
    backend = LocalShellBackend(root_dir=NOTEBOOKS_DIR, virtual_mode=True)
    return create_deep_agent(
        model=f"openai:{ANALYST_MODEL}",
        backend=backend,
        interrupt_on={"execute": True, "write_file": True, "edit_file": True},
        system_prompt=f"Find why the {metric} extract is wrong and propose a fix to its notebook.",
    )


# Export jobs: the shell tool writes CSV extracts for the finance team.
EXPORT_SHELL = "export_shell"
EXPORT_MIDDLEWARE = [
    ShellToolMiddleware(workspace_root=EXPORTS_DIR, tool_name=EXPORT_SHELL),
]


def export_agent():
    return create_agent(model=f"openai:{ANALYST_MODEL}", middleware=EXPORT_MIDDLEWARE)


def reviewed_export_agent():
    shell = ShellToolMiddleware(workspace_root=EXPORTS_DIR, tool_name="reviewed_export_shell")
    review = HumanInTheLoopMiddleware(interrupt_on={"reviewed_export_shell": {"allowed_decisions": ["approve", "reject"]}})
    return create_agent(model=f"openai:{ANALYST_MODEL}", middleware=[shell, review])


def sandboxed_export_agent():
    policy = DockerExecutionPolicy(image="python:3.12-slim", network_enabled=False)
    return create_agent(
        model=f"openai:{ANALYST_MODEL}",
        middleware=[ShellToolMiddleware(workspace_root=EXPORTS_DIR, execution_policy=policy)],
    )
