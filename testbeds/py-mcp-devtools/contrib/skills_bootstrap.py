"""First-run setup for a new laptop: pulls the team's skills before the editor starts
(community contribution, standalone fastmcp 4.1 API; not yet reviewed).

    uv run --extra contrib python contrib/skills_bootstrap.py
"""

import asyncio
import os
from pathlib import Path

from fastmcp import Client
from fastmcp.utilities import skills as skill_helpers

SKILLS_SERVER = os.environ.get("SKILLS_MCP_URL", "https://skills.devtools.invalid/mcp")
AGENT_SKILLS = Path(os.environ.get("AGENT_SKILLS_DIR", Path.home() / ".claude" / "skills"))


async def bootstrap() -> None:
    async with Client(SKILLS_SERVER) as client:
        summaries = await skill_helpers.list_skills(client)
        print(f"{len(summaries)} skills on {SKILLS_SERVER}")
        paths = await skill_helpers.sync_skills(client, target_dir=AGENT_SKILLS, overwrite=True)
        for path in paths:
            print(f"  {path.name}")


if __name__ == "__main__":
    asyncio.run(bootstrap())
