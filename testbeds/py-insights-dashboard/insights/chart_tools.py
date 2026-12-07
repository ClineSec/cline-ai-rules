"""AG2 tools for the chart editor agent: render Vega-Lite specs and run scratch analysis code.

Renders happen next to the chart files; scratch code runs wherever CHART_SCRATCH_BACKEND says.
"""

import os
from pathlib import Path

from ag2 import Agent
from ag2.extensions.docker import DockerEnvironment
from ag2.tools import LocalEnvironment, SandboxCodeTool, SandboxShellTool

CHARTS_DIR = Path(__file__).resolve().parent / "charts"
SCRATCH_DIR = Path(os.environ.get("CHART_SCRATCH_DIR", "/tmp/insights-scratch"))

charts_env = LocalEnvironment(CHARTS_DIR, timeout=30)

# The renderer only needs the Vega CLI and directory listings.
render_shell = SandboxShellTool(charts_env, allowed=["vl2svg", "vl2png", "ls"], name="render_chart")

# Analysts check a chart's numbers with quick one-liners before publishing it.
stats_shell = SandboxShellTool(charts_env, allowed=["ls", "head", "python3"], name="check_numbers")


def scratch_code_tool() -> SandboxCodeTool:
    if os.environ.get("CHART_SCRATCH_BACKEND") == "docker":
        return SandboxCodeTool(DockerEnvironment(image="python:3.12-slim", network_mode="none"), languages=("python",))
    return SandboxCodeTool(LocalEnvironment(SCRATCH_DIR, env_vars={"MPLBACKEND": "Agg"}), languages=("python",))


chart_editor = Agent(
    "chart-editor",
    "Edit the Vega-Lite spec the user names, render it, and check the numbers with pandas.",
    tools=[render_shell, stats_shell, scratch_code_tool()],
)
