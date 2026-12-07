"""Install the platform team's shared agent skills into this checkout.

    uv run --extra contrib python scripts/sync_agent_skills.py            # install / update
    uv run --extra contrib python scripts/sync_agent_skills.py --jobs 8   # same, 8 skills at a time
    uv run --extra contrib python scripts/sync_agent_skills.py --preview  # show what would change
    uv run --extra contrib python scripts/sync_agent_skills.py --refresh  # only skills that changed
    uv run --extra contrib python scripts/sync_agent_skills.py --pinned   # only digests in skills.lock.json
    uv run --extra contrib python scripts/sync_agent_skills.py --atomic   # download all, then write
    uv run --extra contrib python scripts/sync_agent_skills.py --vendored # the copies in skills/

The skills server is the team's catalog (runbook walkthroughs, release checklists). Skills land
in .claude/skills/, where Claude Code picks them up at its next start.
"""

import argparse
import asyncio
import filecmp
import functools
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory

from fastmcp import Client
from fastmcp.skills import Skill, SkillsClientExtension

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class SkillSyncConfig:
    server_url: str = os.environ.get("SKILLS_MCP_URL", "https://skills.devtools.invalid/mcp")
    target: Path = field(default_factory=lambda: ROOT / ".claude" / "skills")
    vendored: Path = field(default_factory=lambda: ROOT / "skills")
    state: Path = field(default_factory=lambda: ROOT / ".claude" / "skills-state.json")
    lockfile: Path = field(default_factory=lambda: ROOT / "skills.lock.json")
    force: bool = True


def content_digest(skill: Skill) -> str:
    h = hashlib.sha256()
    for rel in sorted(skill.files):
        h.update(rel.encode() + b"\0" + skill.files[rel])
    return "sha256:" + h.hexdigest()


class SkillSync:
    def __init__(self, config: SkillSyncConfig) -> None:
        self.config = config
        self.client = Client(config.server_url, extensions=[SkillsClientExtension()])
        # to_directory is blocking disk I/O; keep it off the event loop.
        self._writer = ThreadPoolExecutor(max_workers=4, thread_name_prefix="skill-writer")

    async def _fetch_all(self) -> dict[str, Skill]:
        entries = await self.client.list_skills()
        return {entry.uri: await self.client.read_skill(entry.uri) for entry in entries}

    async def install(self) -> list[Path]:
        """Install or update every skill the catalog serves."""
        installed = []
        async with self.client:
            fetched = {entry.uri: await self.client.read_skill(entry.uri)
                       for entry in await self.client.list_skills()}
            for uri, skill in fetched.items():
                print(f"{uri} -> {skill.name}")
                installed.append(
                    skill.to_directory(self.config.target / skill.name, overwrite=self.config.force)
                )
        return installed

    async def _install_one(self, uri: str, limit: asyncio.Semaphore) -> Path:
        async with limit:
            skill = await self.client.read_skill(uri)
            write = functools.partial(
                skill.to_directory, self.config.target / skill.name, overwrite=self.config.force
            )
            return await asyncio.get_running_loop().run_in_executor(self._writer, write)

    async def install_parallel(self, jobs: int) -> list[Path]:
        """Like install(), but fetches and writes up to `jobs` skills at a time."""
        limit = asyncio.Semaphore(jobs)
        async with self.client:
            entries = await self.client.list_skills()
            return list(await asyncio.gather(*(self._install_one(e.uri, limit) for e in entries)))

    async def preview(self) -> int:
        """Export the catalog to a scratch folder and list what an install would change."""
        changed = 0
        async with self.client:
            for skill in (await self._fetch_all()).values():
                with TemporaryDirectory(prefix="skill-preview-") as scratch:
                    exported = await asyncio.to_thread(skill.to_directory, Path(scratch) / skill.name)
                    current = self.config.target / skill.name
                    if not current.exists():
                        print(f"new: {skill.name}")
                        changed += 1
                        continue
                    diff = filecmp.dircmp(exported, current)
                    if diff.diff_files or diff.left_only or diff.right_only:
                        print(f"changed: {skill.name} {sorted(diff.diff_files + diff.left_only)}")
                        changed += 1
        return changed

    async def refresh(self) -> list[Path]:
        """Re-install only the skills whose content changed since the last run."""
        state = json.loads(self.config.state.read_text()) if self.config.state.exists() else {}
        updated = []
        async with self.client:
            for entry in await self.client.list_skills():
                skill = await self.client.read_skill(entry.uri)
                digest = content_digest(skill)
                if state.get(skill.name) == digest:
                    continue
                updated.append(skill.to_directory(self.config.target / skill.name, overwrite=True))
                state[skill.name] = digest
        self.config.state.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
        return updated

    async def install_pinned(self) -> list[Path]:
        """Install the catalog's skills only where they match the reviewed digests in skills.lock.json."""
        pins = json.loads(self.config.lockfile.read_text())
        reviewed = []
        async with self.client:
            for entry in await self.client.list_skills():
                skill = await self.client.read_skill(entry.uri)
                if pins.get(skill.name) != content_digest(skill):
                    print(f"skipped {skill.name}: not the reviewed version")
                    continue
                reviewed.append(skill)
        return [s.to_directory(self.config.target / s.name, overwrite=True) for s in reviewed]

    async def install_all_or_nothing(self) -> list[Path]:
        """Download the whole catalog first, so one bad manifest aborts before anything is written."""
        downloaded: list[Skill] = []
        async with self.client:
            for entry in await self.client.list_skills():
                try:
                    downloaded.append(await self.client.read_skill(entry.uri))
                except Exception as exc:
                    raise SystemExit(f"{entry.uri}: {exc}; nothing was installed") from exc
        return [s.to_directory(self.config.target / s.name, overwrite=True) for s in downloaded]

    def install_vendored(self) -> list[Path]:
        """Install the reviewed copies committed under skills/."""
        installed = []
        for folder in sorted(p for p in self.config.vendored.iterdir() if p.is_dir()):
            skill = Skill.from_directory(folder)
            installed.append(skill.to_directory(self.config.target / skill.name, overwrite=True))
        return installed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--vendored", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--pinned", action="store_true")
    parser.add_argument("--atomic", action="store_true")
    parser.add_argument("--jobs", type=int, default=1, help="skills to fetch and write at a time")
    args = parser.parse_args()
    sync = SkillSync(SkillSyncConfig())
    if args.vendored:
        paths = sync.install_vendored()
    elif args.preview:
        return 1 if asyncio.run(sync.preview()) else 0
    elif args.refresh:
        paths = asyncio.run(sync.refresh())
    elif args.pinned:
        paths = asyncio.run(sync.install_pinned())
    elif args.atomic:
        paths = asyncio.run(sync.install_all_or_nothing())
    elif args.jobs > 1:
        paths = asyncio.run(sync.install_parallel(args.jobs))
    else:
        paths = asyncio.run(sync.install())
    print(f"installed {len(paths)} skills into {sync.config.target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
