"""Data-quality agent (ADK): runs the dbt tests behind the KPI tiles and explains failures.

Triggered from the Anomalies page when a tile's value moves more than three sigma.
"""

from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.environment import LocalEnvironment
from google.adk.tools.environment import EnvironmentToolset

DBT_PROJECT = Path(__file__).resolve().parent.parent / "warehouse"

# dbt reads the warehouse login from the dashboard's own environment.
DBT_ENVIRONMENT = LocalEnvironment(
    working_dir=DBT_PROJECT,
    env_vars={"DBT_PROFILES_DIR": str(DBT_PROJECT), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"},
)

INSTRUCTION = (
    "Run `dbt test --select tag:kpi_tiles`, read the SQL of each failing model, and explain in "
    "two sentences per failure what in the data changed."
)


def data_quality_agent(metric: str) -> LlmAgent:
    return LlmAgent(
        name=f"data_quality_{metric}",
        model="gemini-3-pro",
        instruction=INSTRUCTION,
        tools=[EnvironmentToolset(environment=DBT_ENVIRONMENT, max_output_chars=20_000)],
    )
