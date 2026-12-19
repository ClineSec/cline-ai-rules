from pathlib import Path

from pydantic_ai import Agent
from pydantic_ai_harness import Shell
from pydantic_ai_harness.docker_container import DockerContainer
from pydantic_ai_harness.permissions import Permissions

REPORT_STAGING_DIR = Path('./scratch/report-export')


def build_report_agent():
    return Agent(
        'example-org/report-model',
        capabilities=(
            Shell(REPORT_STAGING_DIR, working_dir=REPORT_STAGING_DIR, default_timeout=10),
        ),
    )


def build_review_agent():
    return Agent(
        'example-org/report-model',
        capabilities=[
            Shell(allowed_commands=['echo']),
            DockerContainer(image='example-org/report-review'),
        ],
    )


def build_interactive_export_agent():
    return Agent(
        'example-org/report-model',
        capabilities=[
            Permissions(mode='read-only', ask_commands=[]),
            Shell(working_dir=REPORT_STAGING_DIR, default_timeout=20),
        ],
    )
