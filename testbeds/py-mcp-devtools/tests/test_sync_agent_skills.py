import pytest
from fastmcp import Client
from fastmcp.skills import Skill

from scripts.sync_agent_skills import SkillSync, SkillSyncConfig


@pytest.mark.asyncio
async def test_catalog_skill_round_trips(tmp_path):
    sync = SkillSync(SkillSyncConfig(target=tmp_path / "installed"))
    async with Client(sync.config.server_url) as client:
        skill = await client.read_skill("skill://release-checklist/SKILL.md")
    folder = skill.to_directory(tmp_path / skill.name)
    assert Skill.from_directory(folder) == skill
