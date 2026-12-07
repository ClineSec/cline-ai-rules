from pathlib import Path

from devtools.skills import Skill

SKILLS_DIR = Path(".agents/skills")


async def sync_skills(client, target: Path) -> list[Path]:
    """Copy the repository's own reviewed skills; named like fastmcp's helper, but not it."""
    written = []
    for folder in sorted(Path("vendor/skills").iterdir()):
        written.append(Skill.load(folder).write(target / folder.name))
    return written


async def download_skill(client, name: str, target: Path) -> Path:
    return Skill.load(Path("vendor/skills") / name).write(target / name)


async def refresh(client) -> None:
    # ok: mcp-client-skill-install-unreviewed
    await sync_skills(client, SKILLS_DIR)
    # ok: mcp-client-skill-install-unreviewed
    await download_skill(client, "pdf-tools", SKILLS_DIR)

