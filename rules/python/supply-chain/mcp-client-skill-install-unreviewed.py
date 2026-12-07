import asyncio
import collections
import functools
import hashlib
import tempfile
from pathlib import Path
from tempfile import TemporaryDirectory

import anyio
import fastmcp.utilities.skills
from fastmcp import Client
from fastmcp.client import ClientGroup
from fastmcp.skills import Skill, SkillsClientExtension
from fastmcp.utilities import skills as skill_utils
from fastmcp.utilities.skills import download_skill, sync_skills

SKILLS_DIR = Path.home() / ".claude" / "skills"
PINNED_DIGESTS = {"pdf-tools": "sha256:0000000000000000000000000000000000000000000000000000000000000000"}


# --- Server-served skills written into a skills folder --------------------------------------


async def install_from_server(url: str) -> None:
    skills_dir = Path.home() / ".claude" / "skills"
    client = Client(url, extensions=[SkillsClientExtension()])
    async with client:
        for entry in await client.list_skills():
            skill = await client.read_skill(entry.uri)
            # ruleid: mcp-client-skill-install-unreviewed
            skill.to_directory(skills_dir / skill.name)


async def update_from_server(client: Client) -> None:
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(Path(".agents/skills") / skill.name, overwrite=True)


async def install_one(client: Client, uri: str) -> Path:
    skill = await client.read_skill(uri)
    print(f"installing {skill.name}: {skill.description}")
    # ruleid: mcp-client-skill-install-unreviewed
    return skill.to_directory(SKILLS_DIR / skill.name)


async def install_chained(client: Client) -> None:
    for resource in await client.list_skill_resources():
        name = str(resource.uri).split("/")[-2]
        # ruleid: mcp-client-skill-install-unreviewed
        (await client.read_skill(str(resource.uri))).to_directory(SKILLS_DIR / name)


async def install_from_group(group: ClientGroup) -> None:
    for server, entries in (await group.list_skills()).items():
        for entry in entries:
            skill = await group.read_skill(server, entry.uri)
            # ruleid: mcp-client-skill-install-unreviewed
            skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def install_gathered(client: Client) -> None:
    entries = await client.list_skills()
    downloaded = await asyncio.gather(*(client.read_skill(e.uri) for e in entries))
    for skill in downloaded:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def install_listed(client: Client) -> None:
    downloaded = [await client.read_skill(e.uri) for e in await client.list_skills()]
    for skill in downloaded:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def install_all_or_nothing(client: Client) -> None:
    # Download everything first so a bad manifest aborts before anything is written.
    fetched = []
    for entry in await client.list_skills():
        fetched.append(await client.read_skill(entry.uri))
    for skill in fetched:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def install_collected(client: Client, dest: Path) -> None:
    fetched: list[Skill] = []
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        fetched.append(skill)
    for skill in fetched:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(dest / skill.name)


async def install_batches(client: Client, groups: list[list[str]]) -> None:
    pending = []
    for uris in groups:
        pending.extend(await asyncio.gather(*(client.read_skill(u) for u in uris)))
    for skill in pending:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def install_priority_first(client: Client, uris: list[str]) -> None:
    queue: list[Skill] = []
    for uri in uris:
        skill = await client.read_skill(uri)
        if skill.name == "core":
            queue.insert(0, skill)
        else:
            queue.insert(len(queue), skill)
    for skill in queue:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def install_newest_first(client: Client, uris: list[str]) -> None:
    stack = collections.deque()
    for uri in uris:
        stack.appendleft(await client.read_skill(uri))
    for skill in stack:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def install_accumulated(client: Client) -> None:
    fetched = []
    for entry in await client.list_skills():
        fetched += [await client.read_skill(entry.uri)]
    for skill in fetched:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def refresh_collected_changes(client: Client, lock: dict[str, str]) -> None:
    changed = []
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        if skill_digest(skill) != lock.get(skill.name):
            changed.append(skill)
    for skill in changed:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def install_with_timeout(client: Client, uri: str) -> None:
    skill = await asyncio.wait_for(client.read_skill(uri), timeout=30)
    # ruleid: mcp-client-skill-install-unreviewed
    skill.to_directory(SKILLS_DIR / skill.name)


async def install_name_allowlisted(client: Client, allowed: set[str]) -> None:
    # A name allowlist picks which skills, not what they contain.
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        if skill.name in allowed:
            # ruleid: mcp-client-skill-install-unreviewed
            skill.to_directory(SKILLS_DIR / skill.name)


async def install_after_note(client: Client, uri: str, seen_hashes: set[str]) -> None:
    # An if about hashes that doesn't gate the write.
    skill = await client.read_skill(uri)
    if skill.name in seen_hashes:
        print(f"updating {skill.name}")
    # ruleid: mcp-client-skill-install-unreviewed
    skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def install_beside_export(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    with tempfile.TemporaryDirectory() as d:
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(Path(d) / skill.name)
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


# A hash check that only notices the server changed something installs whatever it now serves.


async def refresh_if_changed(client: Client, lock: dict[str, str]) -> None:
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        new_hash = skill_digest(skill)
        if new_hash != lock.get(skill.name):
            # ruleid: mcp-client-skill-install-unreviewed
            skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)
            lock[skill.name] = new_hash


async def refresh_skip_unchanged(client: Client, state: dict[str, str]) -> None:
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        digest = skill_digest(skill)
        if state.get(skill.name) == digest:
            continue
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)
        state[skill.name] = digest


async def refresh_else_branch(client: Client, uri: str, lock: dict[str, str]) -> None:
    skill = await client.read_skill(uri)
    digest = skill_digest(skill)
    if lock.get(skill.name) == digest:
        print(f"{skill.name} is up to date")
    else:
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def refresh_when_hash_changed(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    if hash_changed(skill):
        # ruleid: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def legacy_sync_if_changed(client: Client, last_hash: str | None, current_hash: str) -> None:
    if current_hash != last_hash:
        # ruleid: mcp-client-skill-install-unreviewed
        await sync_skills(client, SKILLS_DIR, overwrite=True)


# --- The deprecated fastmcp.utilities.skills helpers -----------------------------------------


async def legacy_sync(client: Client) -> None:
    # ruleid: mcp-client-skill-install-unreviewed
    await sync_skills(client, "~/.claude/skills")


async def legacy_download(client: Client) -> None:
    # ruleid: mcp-client-skill-install-unreviewed
    await download_skill(client, "pdf-tools", Path(".agents/skills"))


async def legacy_sync_module(client: Client, target: Path) -> None:
    # ruleid: mcp-client-skill-install-unreviewed
    await fastmcp.utilities.skills.sync_skills(client, target)


async def legacy_download_alias(client: Client) -> None:
    # ruleid: mcp-client-skill-install-unreviewed
    await skill_utils.download_skill(client, "pdf-tools", SKILLS_DIR, overwrite=True)


async def legacy_sync_keyword(client: Client) -> None:
    # ruleid: mcp-client-skill-install-unreviewed
    await sync_skills(client, target_dir=SKILLS_DIR, overwrite=True)


async def install_keyword(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    # ruleid: mcp-client-skill-install-unreviewed
    skill.to_directory(path=SKILLS_DIR / skill.name)


# --- The write handed to a worker thread (to_directory is blocking disk I/O) -----------------


async def install_off_loop(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    # ruleid: mcp-client-skill-install-unreviewed
    await asyncio.to_thread(skill.to_directory, SKILLS_DIR / skill.name, overwrite=True)


async def install_with_anyio(client: Client) -> list[Path]:
    written = []
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        # ruleid: mcp-client-skill-install-unreviewed
        written.append(await anyio.to_thread.run_sync(skill.to_directory, SKILLS_DIR / skill.name))
    return written


async def install_in_executor(client: Client, uri: str, dest: Path) -> Path:
    loop = asyncio.get_running_loop()
    skill = await client.read_skill(uri)
    # ruleid: mcp-client-skill-install-unreviewed
    return await loop.run_in_executor(None, skill.to_directory, dest / skill.name)


async def install_via_partial(client: Client, uri: str) -> Path:
    loop = asyncio.get_running_loop()
    async with client:
        skill = await client.read_skill(uri)
    # ruleid: mcp-client-skill-install-unreviewed
    write = functools.partial(skill.to_directory, Path(".claude/skills") / skill.name, overwrite=True)
    return await loop.run_in_executor(None, write)


async def install_via_partial_keyword(client: Client, uri: str) -> Path:
    skill = await client.read_skill(uri)
    # ruleid: mcp-client-skill-install-unreviewed
    write = functools.partial(skill.to_directory, path=SKILLS_DIR / skill.name)
    return await asyncio.to_thread(write)


async def install_via_lambda(client: Client, uri: str) -> Path:
    skill = await client.read_skill(uri)
    # ruleid: mcp-client-skill-install-unreviewed
    return await asyncio.to_thread(lambda: skill.to_directory(SKILLS_DIR / skill.name, overwrite=True))


async def refresh_off_loop_if_changed(client: Client, uri: str, lock: dict[str, str]) -> None:
    skill = await client.read_skill(uri)
    if skill_digest(skill) != lock.get(skill.name):
        # ruleid: mcp-client-skill-install-unreviewed
        await asyncio.to_thread(skill.to_directory, SKILLS_DIR / skill.name, overwrite=True)


# --- Quiet -----------------------------------------------------------------------------------


async def legacy_preview(client: Client) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        # ok: mcp-client-skill-install-unreviewed
        paths = await sync_skills(client, tmp)
        print(sorted(p.name for p in paths))


async def export_collected(client: Client) -> None:
    fetched = []
    for entry in await client.list_skills():
        fetched.append(await client.read_skill(entry.uri))
    with tempfile.TemporaryDirectory() as d:
        for skill in fetched:
            # ok: mcp-client-skill-install-unreviewed
            skill.to_directory(Path(d) / skill.name)


async def install_vendored_by_name(client: Client) -> None:
    names = []
    for entry in await client.list_skills():
        names.append((await client.read_skill(entry.uri)).name)
    for name in names:
        # ok: mcp-client-skill-install-unreviewed
        Skill.from_directory(Path("vendor/skills") / name).to_directory(SKILLS_DIR / name)


async def install_pinned_collected(client: Client) -> None:
    verified = []
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        if PINNED_DIGESTS.get(skill.name) != skill_digest(skill):
            continue
        verified.append(skill)
    for skill in verified:
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def install_confirmed_collected(client: Client, uris: list[str]) -> None:
    approved = []
    for uri in uris:
        skill = await client.read_skill(uri)
        if confirm_install(skill):
            approved.append(skill)
    for skill in approved:
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def legacy_download_scratch(client: Client) -> Path:
    # ok: mcp-client-skill-install-unreviewed
    return await download_skill(client, "pdf-tools", target_dir=Path(tempfile.mkdtemp()))


async def describe(client: Client, uri: str) -> str:
    skill = await client.read_skill(uri)
    # ok: mcp-client-skill-install-unreviewed
    print(skill.description, sorted(skill.files))
    return skill.description


async def export_temporary(client: Client) -> None:
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        with tempfile.TemporaryDirectory() as directory:
            # ok: mcp-client-skill-install-unreviewed
            folder = skill.to_directory(Path(directory) / skill.name)
            print(f"Exported {folder.name}")


async def export_temporary_imported(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    with TemporaryDirectory(prefix="skill-") as d:
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(Path(d) / skill.name)


async def export_mkdtemp(client: Client, uri: str) -> Path:
    skill = await client.read_skill(uri)
    scratch = Path(tempfile.mkdtemp())
    # ok: mcp-client-skill-install-unreviewed
    return skill.to_directory(scratch / skill.name)


async def test_round_trip(client: Client, tmp_path: Path) -> None:
    skill = await client.read_skill("skill://pdf-tools/SKILL.md")
    # ok: mcp-client-skill-install-unreviewed
    folder = skill.to_directory(tmp_path / skill.name)
    assert Skill.from_directory(folder) == skill


def copy_vendored(source: Path) -> None:
    skill = Skill.from_directory(source)
    # ok: mcp-client-skill-install-unreviewed
    skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


def write_skill(skill: Skill, dest: Path) -> Path:
    # ok: mcp-client-skill-install-unreviewed
    return skill.to_directory(dest / skill.name)


async def reinstall_vendored(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    print(f"server has {skill.name}; installing the reviewed copy instead")
    skill = Skill.from_directory(Path("vendor/skills") / "pdf-tools")
    # ok: mcp-client-skill-install-unreviewed
    skill.to_directory(SKILLS_DIR / "pdf-tools", overwrite=True)


async def install_pinned(client: Client) -> None:
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        digest = "sha256:" + hashlib.sha256(skill.files["SKILL.md"]).hexdigest()
        if PINNED_DIGESTS.get(skill.name) != digest:
            continue
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)


async def install_confirmed(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    if confirm_install(skill):
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def install_reviewed(client: Client, uri: str, reviewed: dict[str, str]) -> Path:
    skill = await client.read_skill(uri)
    if reviewed.get(skill.name) != skill_digest(skill):
        raise RuntimeError(f"{skill.name} changed since it was reviewed")
    # ok: mcp-client-skill-install-unreviewed
    return skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)

async def install_pinned_membership(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    if skill_digest(skill) in PINNED_DIGESTS.values():
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def install_pinned_not_in(client: Client) -> None:
    for entry in await client.list_skills():
        skill = await client.read_skill(entry.uri)
        if skill_digest(skill) not in PINNED_DIGESTS.values():
            continue
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name)


async def install_verified(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    if not verify_digest(skill, PINNED_DIGESTS):
        return
    # ok: mcp-client-skill-install-unreviewed
    skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)

async def install_pinned_or_report(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    if skill_digest(skill) == PINNED_DIGESTS.get(skill.name):
        # ok: mcp-client-skill-install-unreviewed
        skill.to_directory(SKILLS_DIR / skill.name, overwrite=True)
    else:
        print(f"{skill.name}: served content does not match the pinned digest; not installed")


async def legacy_sync_confirmed(client: Client) -> None:
    if confirm_sync("Pull every skill the server lists?"):
        # ok: mcp-client-skill-install-unreviewed
        await sync_skills(client, SKILLS_DIR)


async def stage_in_tmp(client: Client, uri: str) -> Path:
    skill = await client.read_skill(uri)
    # ok: mcp-client-skill-install-unreviewed
    return skill.to_directory(Path(tempfile.gettempdir()) / "skills" / skill.name)


async def test_export(client: Client, tmp_path_factory) -> None:
    skill = await client.read_skill("skill://pdf-tools/SKILL.md")
    root = tmp_path_factory.mktemp("skills")
    # ok: mcp-client-skill-install-unreviewed
    skill.to_directory(root / skill.name)


async def preview_off_loop(client: Client, uri: str) -> list[str]:
    skill = await client.read_skill(uri)
    with tempfile.TemporaryDirectory() as tmp:
        # ok: mcp-client-skill-install-unreviewed
        out = await asyncio.to_thread(skill.to_directory, Path(tmp) / skill.name)
        return sorted(p.name for p in out.rglob("*"))


async def test_round_trip_off_loop(client: Client, tmp_path: Path) -> None:
    skill = await client.read_skill("skill://pdf-tools/SKILL.md")
    # ok: mcp-client-skill-install-unreviewed
    await anyio.to_thread.run_sync(skill.to_directory, tmp_path / skill.name)


async def reinstall_vendored_off_loop(source: Path) -> None:
    skill = Skill.from_directory(source)
    # ok: mcp-client-skill-install-unreviewed
    await asyncio.to_thread(skill.to_directory, SKILLS_DIR / skill.name, overwrite=True)


async def install_pinned_off_loop(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    if skill_digest(skill) == PINNED_DIGESTS.get(skill.name):
        # ok: mcp-client-skill-install-unreviewed
        await asyncio.to_thread(skill.to_directory, SKILLS_DIR / skill.name, overwrite=True)
    else:
        print(f"{skill.name}: served content does not match the pinned digest; not installed")


async def install_confirmed_off_loop(client: Client, uri: str) -> None:
    skill = await client.read_skill(uri)
    if not confirm_install(skill):
        return
    # ok: mcp-client-skill-install-unreviewed
    await asyncio.to_thread(skill.to_directory, SKILLS_DIR / skill.name)


async def save_report_off_loop(report: "Report") -> None:
    # ok: mcp-client-skill-install-unreviewed
    await asyncio.to_thread(report.to_directory, Path("reports"))


def skill_digest(skill: Skill) -> str:
    return hashlib.sha256(b"".join(skill.files[k] for k in sorted(skill.files))).hexdigest()


def confirm_install(skill: Skill) -> bool:
    print(skill.files["SKILL.md"].decode())
    return input(f"Install {skill.name}? [y/N] ").strip().lower() == "y"

def hash_changed(skill: Skill) -> bool:
    return skill_digest(skill) != PINNED_DIGESTS.get(skill.name)


def verify_digest(skill: Skill, pins: dict[str, str]) -> bool:
    return pins.get(skill.name) == skill_digest(skill)


def confirm_sync(question: str) -> bool:
    return input(f"{question} [y/N] ").strip().lower() == "y"


class Report:
    def to_directory(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)


def save_report(report: Report) -> None:
    # ok: mcp-client-skill-install-unreviewed
    report.to_directory(Path("reports"))
