import io
import logging
import mimetypes
import os
import re
import shutil
from pathlib import Path
from typing import Annotated, Literal

import aiofiles
import anyio
from claude_agent_sdk import tool
from mcp.server.fastmcp import FastMCP
from mcp.server.lowlevel import Server
from pydantic import Field
from werkzeug.utils import secure_filename

mcp = FastMCP("workspace")
server = Server("workspace-lowlevel")
ROOT = Path("/srv/workspace")
ROOT_DIR = "/srv/workspace"
TRASH = Path("/srv/workspace/.trash")
TEMPLATES = {"daily": "/srv/workspace/templates/daily.md", "weekly": "/srv/workspace/templates/weekly.md"}
ALLOWED_FILES = {"todo.md", "notes.md"}
LOG_FILE = "/var/log/workspace/tools.log"
HOME_DIR = os.path.expanduser("~")
log = logging.getLogger(__name__)


# --- open() and its cousins ---------------------------------------------------------------


@mcp.tool()
def read_template(template_path: str) -> str:
    # An absolute path is used as is, a relative one under the root: both are unchecked.
    if os.path.isabs(template_path) and os.path.isfile(template_path):
        resolved = template_path
    else:
        resolved = os.path.join(ROOT_DIR, template_path)
    # ruleid: mcp-tool-arg-to-path
    with open(resolved, encoding="utf-8") as f:
        return f.read()


@mcp.tool()
def read_slice(file_path: str, offset: int = 0, limit: int = 200) -> str:
    # pathlib drops ROOT when file_path is absolute.
    full = Path(ROOT) / file_path
    # ruleid: mcp-tool-arg-to-path
    with open(full, encoding="utf-8") as f:
        return f.read()[offset : offset + limit]


@mcp.tool()
def read_raw(path: str) -> bytes:
    # ruleid: mcp-tool-arg-to-path
    with io.open(file=os.path.join(ROOT_DIR, path), mode="rb") as f:
        return f.read()


@mcp.tool()
def touch(path: str) -> int:
    # ruleid: mcp-tool-arg-to-path
    return os.open(os.path.join(ROOT_DIR, path), os.O_CREAT | os.O_WRONLY)


@mcp.tool()
async def read_async(path: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    async with aiofiles.open(os.path.normpath(os.path.join(ROOT_DIR, path))) as f:
        return await f.read()


@mcp.tool()
async def read_anyio(path: str) -> str:
    target = os.path.expanduser(path)
    # ruleid: mcp-tool-arg-to-path
    async with await anyio.open_file(target) as f:
        return await f.read()


@mcp.tool()
def append_log(line: str, mode: str = "a") -> str:
    # ok: mcp-tool-arg-to-path
    with open(LOG_FILE, mode) as f:
        f.write(line + "\n")
    return "logged"


# --- pathlib -------------------------------------------------------------------------------


@mcp.tool()
def read_page(file_path: str) -> str:
    page = ROOT / file_path
    # ruleid: mcp-tool-arg-to-path
    return page.read_text()


@mcp.tool()
def read_blob(name: str) -> bytes:
    # ruleid: mcp-tool-arg-to-path
    return Path(ROOT, name).read_bytes()


@mcp.tool()
def save_note(name: str, body: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    Path(ROOT, name).write_text(body)
    return "ok"


@mcp.tool()
def save_blob(name: str, data: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    (ROOT / "blobs" / name).write_bytes(data.encode())
    return "ok"


@mcp.tool()
def save_inbox(body: str) -> str:
    # Only the contents come from the caller.
    # ok: mcp-tool-arg-to-path
    (ROOT / "inbox.md").write_text(body)
    return "ok"


@mcp.tool()
def append_note(name: str, line: str) -> str:
    path = ROOT / name
    # ruleid: mcp-tool-arg-to-path
    with path.open("a") as f:
        f.write(line)
    return "ok"


@mcp.tool()
def delete_note(name: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    (ROOT / name).unlink()
    return "deleted"


@mcp.tool()
def drop_folder(folder: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    (ROOT / folder).rmdir()
    return "deleted"


@mcp.tool()
def make_folder(folder: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    (ROOT / folder).mkdir(parents=True, exist_ok=True)
    return "created"


@mcp.tool()
def rename_note(name: str, new_name: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    (ROOT / name).rename(ROOT / new_name)
    return "renamed"


@mcp.tool()
def trash_note(name: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    (ROOT / name).replace(TRASH / "last")
    return "trashed"


@mcp.tool()
def list_folder(folder: str) -> list[str]:
    # ruleid: mcp-tool-arg-to-path
    return [p.name for p in (ROOT / folder).iterdir()]


@mcp.tool()
def find_markdown(folder: str) -> list[str]:
    # ruleid: mcp-tool-arg-to-path
    return [str(p) for p in Path(folder).glob("*.md")]


@mcp.tool()
def find_all(folder: str) -> list[str]:
    # ruleid: mcp-tool-arg-to-path
    return [str(p) for p in Path(os.path.abspath(folder)).rglob("*")]


@mcp.tool()
def label(name: str) -> str:
    # str.replace takes two arguments: not Path.replace.
    # ok: mcp-tool-arg-to-path
    return name.replace(" ", "_")


@mcp.tool()
def resolve_only(file_path: str) -> str:
    # Resolving without a check fixes nothing.
    full = (ROOT / file_path).resolve()
    # ruleid: mcp-tool-arg-to-path
    return full.read_text()


@mcp.tool()
def read_window(file_path: str, offset: int = 0) -> str:
    # A sliced read: the path is assigned first.
    full = Path(ROOT) / file_path
    # ruleid: mcp-tool-arg-to-path
    return full.read_text()[offset:]


@mcp.tool()
def head_lines(file_path: str, count: int = 20) -> list[str]:
    target = os.path.join(ROOT_DIR, file_path)
    # ruleid: mcp-tool-arg-to-path
    return open(target, encoding="utf-8").read().splitlines()[:count]


@mcp.tool()
def first_entries(folder: str) -> list[str]:
    target = os.path.join(ROOT_DIR, folder)
    # ruleid: mcp-tool-arg-to-path
    return sorted(os.listdir(target))[:50]


@mcp.tool()
def read_inbox_window(start: str) -> str:
    # The slice bound comes from the caller; the path doesn't.
    first = int(start)
    # ok: mcp-tool-arg-to-path
    return (ROOT / "inbox.md").read_text()[first:]


@mcp.tool()
def preview_name(name: str) -> str:
    stem = name.lower()
    # ok: mcp-tool-arg-to-path
    return stem[:40]


# --- os and shutil -------------------------------------------------------------------------


@mcp.tool()
def purge(folder: str) -> str:
    if ".." in folder:  # a blocklist: absolute paths pass
        return "no"
    # ruleid: mcp-tool-arg-to-path
    shutil.rmtree(os.path.join(ROOT_DIR, folder))
    return "ok"


@mcp.tool()
def duplicate(src: str, dst: str) -> str:
    # Both arguments are caller-chosen; reported once.
    # ruleid: mcp-tool-arg-to-path
    shutil.copy(os.path.join(ROOT_DIR, src), os.path.join(ROOT_DIR, dst))
    return "ok"


@mcp.tool()
def snapshot(src: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    shutil.copytree(src, "/srv/snapshots/latest", dirs_exist_ok=True)
    # ruleid: mcp-tool-arg-to-path
    shutil.copy2(src, "/srv/snapshots/latest.bak")
    # ruleid: mcp-tool-arg-to-path
    shutil.copyfile(src, "/srv/snapshots/latest.raw")
    return "ok"


@mcp.tool()
def archive(name: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    shutil.move(os.path.join(ROOT_DIR, name), "/srv/archive/")
    return "ok"


@mcp.tool()
def remove_file(path: str) -> str:
    target = os.path.join(ROOT_DIR, path)
    # ruleid: mcp-tool-arg-to-path
    os.remove(target)
    # ruleid: mcp-tool-arg-to-path
    os.unlink(target + ".bak")
    return "ok"


@mcp.tool()
def remove_dirs(path: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    os.rmdir(path)
    # ruleid: mcp-tool-arg-to-path
    os.removedirs(os.path.join(ROOT_DIR, path, "cache"))
    return "ok"


@mcp.tool()
def move_file(src: str, dst: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    os.rename(os.path.join(ROOT_DIR, src), os.path.join(ROOT_DIR, dst))
    # ruleid: mcp-tool-arg-to-path
    os.replace(os.path.join(ROOT_DIR, dst), os.path.join(ROOT_DIR, src))
    return "ok"


@mcp.tool()
def list_dir(path: str = ".") -> list[str]:
    # ruleid: mcp-tool-arg-to-path
    return os.listdir(os.path.join(ROOT_DIR, path))


@mcp.tool()
def scan_dir(path: str) -> list[str]:
    # ruleid: mcp-tool-arg-to-path
    return [e.name for e in os.scandir(path)]


@mcp.tool()
def walk_dir(path: str) -> int:
    count = 0
    # ruleid: mcp-tool-arg-to-path
    for _dir, _dirs, files in os.walk(os.path.join(ROOT_DIR, path)):
        count += len(files)
    return count


# --- checks that are not guards ------------------------------------------------------------


@mcp.tool()
def read_prefixed(path: str) -> str:
    # startswith on the path as given: "/srv/workspace/../../etc/passwd" passes.
    if not path.startswith(ROOT_DIR):
        raise ValueError("outside the workspace")
    # ruleid: mcp-tool-arg-to-path
    return Path(path).read_text()


@mcp.tool()
def read_relative(path: str) -> str:
    # is_relative_to on an unresolved path is lexical too.
    full = ROOT / path
    if not full.is_relative_to(ROOT):
        raise ValueError("outside the workspace")
    # ruleid: mcp-tool-arg-to-path
    return full.read_text()


@mcp.tool()
def read_no_abs(path: str) -> str:
    # Only one half of the blocklist: "../../" passes.
    if path.startswith("/"):
        raise ValueError("absolute paths are not allowed")
    # ruleid: mcp-tool-arg-to-path
    return (ROOT / path).read_text()


@mcp.tool()
def read_dotted(name: str) -> str:
    # The class admits ".", so ".." matches.
    if not re.fullmatch(r"[\w.-]+", name):
        raise ValueError("bad name")
    # ruleid: mcp-tool-arg-to-path
    return (ROOT / name).read_text()


@mcp.tool()
def read_described(path: Annotated[str, Field(description="Path under the workspace")]) -> str:
    # ruleid: mcp-tool-arg-to-path
    return (ROOT / path).read_text()


# --- other registrations -------------------------------------------------------------------


@mcp.resource("workspace://files/{name}")
def file_resource(name: str) -> str:
    # ruleid: mcp-tool-arg-to-path
    return (ROOT / name).read_text()


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list:
    if name == "cat":
        # ruleid: mcp-tool-arg-to-path
        with open(os.path.join(ROOT_DIR, arguments["path"])) as f:
            return [f.read()]
    return []


@tool("cat_file", "Read a workspace file", {"path": str})
async def cat_file(args):
    # ruleid: mcp-tool-arg-to-path
    text = Path(ROOT_DIR, args["path"]).read_text()
    return {"content": [{"type": "text", "text": text}]}


# --- helpers -------------------------------------------------------------------------------


def _joined(path: str) -> Path:
    return ROOT / path


def _inside(path: str) -> Path:
    full = (ROOT / path).resolve()
    if not full.is_relative_to(ROOT.resolve()):
        raise ValueError("outside the workspace")
    return full


def _slug_file(title: str) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "note"
    return ROOT / f"{slug}.md"


class WorkspaceServer:
    def __init__(self, root: str) -> None:
        self.root = root
        self.server = Server("workspace-files")

    def _checked(self, path: str) -> str:
        real = os.path.realpath(os.path.join(self.root, path))
        if not real.startswith(os.path.realpath(self.root) + os.sep):
            raise ValueError("outside the workspace")
        return real

    def register(self) -> None:
        @self.server.call_tool()
        async def call_tool(name: str, arguments: dict) -> list:
            if name == "read":
                # ok: mcp-tool-arg-to-path
                return [open(self._checked(arguments["path"])).read()]
            if name == "read_unchecked":
                # ruleid: mcp-tool-arg-to-path
                return [open(os.path.join(self.root, arguments["path"])).read()]
            return []


@mcp.tool()
def read_joined(path: str) -> str:
    # The helper only joins.
    # ruleid: mcp-tool-arg-to-path
    return _joined(path).read_text()


@mcp.tool()
def read_inside(path: str) -> str:
    # ok: mcp-tool-arg-to-path
    return _inside(path).read_text()


@mcp.tool()
def save_titled_note(title: str, body: str) -> str:
    # ok: mcp-tool-arg-to-path
    _slug_file(title).write_text(body)
    return "ok"


@mcp.tool()
def save_titled_then_raw(title: str, body: str) -> str:
    _slug_file(title).write_text(body)
    # A name helper makes its result safe, not the argument it was given.
    # ruleid: mcp-tool-arg-to-path
    with open(os.path.join(ROOT_DIR, title), "a") as f:
        f.write(body)
    return "ok"


# Validators that raise and return nothing: the argument is used after the call.


def _ensure_inside(rel: str) -> None:
    real = os.path.realpath(os.path.join(ROOT_DIR, rel))
    if not real.startswith(ROOT_DIR + os.sep):
        raise PermissionError(f"{rel} is outside the workspace")


def _ensure_resolved(rel: str) -> None:
    (ROOT / rel).resolve().relative_to(ROOT.resolve())


def _reject_dotdot(rel: str) -> None:
    if ".." in rel:
        raise PermissionError(rel)


def _ensure_real(rel: str) -> None:
    if not os.path.realpath(os.path.join(ROOT_DIR, rel)).startswith(ROOT_DIR + os.sep):
        raise PermissionError(rel)


def _ensure_joined(rel: str) -> None:
    # Lexical: "notes/../../etc/passwd" starts with the root.
    if not os.path.join(ROOT_DIR, rel).startswith(ROOT_DIR):
        raise PermissionError(rel)


@mcp.tool()
def read_validated(rel: str) -> str:
    _ensure_inside(rel)
    # ok: mcp-tool-arg-to-path
    with open(os.path.join(ROOT_DIR, rel)) as f:
        return f.read()


@mcp.tool()
def read_validated_keyword(path: str) -> str:
    _ensure_inside(rel=path)
    # ok: mcp-tool-arg-to-path
    return (ROOT / path).read_text()


@mcp.tool()
def delete_validated(rel: str) -> str:
    _ensure_resolved(rel)
    # ok: mcp-tool-arg-to-path
    os.remove(ROOT / rel)
    return "deleted"


@mcp.tool()
def read_dotdot_validated(rel: str) -> str:
    # A blocklist validator: an absolute path passes it.
    _reject_dotdot(rel)
    # ruleid: mcp-tool-arg-to-path
    with open(os.path.join(ROOT_DIR, rel)) as f:
        return f.read()


@mcp.tool()
def list_validated(folder: str) -> list[str]:
    _ensure_real(folder)
    # ok: mcp-tool-arg-to-path
    return os.listdir(os.path.join(ROOT_DIR, folder))


@mcp.tool()
def list_lexically_validated(folder: str) -> list[str]:
    _ensure_joined(folder)
    # ruleid: mcp-tool-arg-to-path
    return os.listdir(os.path.join(ROOT_DIR, folder))


class FileTools:
    def __init__(self, root: str) -> None:
        self.root = os.path.realpath(root)

    def _ensure_allowed(self, path: str) -> None:
        real = os.path.realpath(path)
        if not real.startswith(self.root + os.sep):
            raise PermissionError(path)

    def register(self, app: FastMCP) -> None:
        @app.tool()
        def delete_file(path: str) -> str:
            self._ensure_allowed(path)
            # ok: mcp-tool-arg-to-path
            os.remove(path)
            return "deleted"

        @app.tool()
        def delete_unchecked(path: str) -> str:
            # ruleid: mcp-tool-arg-to-path
            os.remove(path)
            return "deleted"


# Helpers that normalize a path and call startswith, but not to keep the path inside a root.


def _is_markdown(path: str) -> bool:
    # A file-type check: the normalized path only feeds mimetypes.
    kind, _ = mimetypes.guess_type(os.path.realpath(path))
    return kind is not None and kind.startswith("text/markdown")


def _display(path: str) -> str:
    # Abbreviates the home folder for a log line; nothing is refused.
    shown = os.path.abspath(path)
    if shown.startswith(HOME_DIR):
        shown = "~" + shown[len(HOME_DIR) :]
    return shown


def _is_hidden(path: str) -> bool:
    # Refuses dotfiles only: "../../etc/passwd" and "/etc/passwd" pass.
    name = os.path.basename(os.path.normpath(path))
    return name.startswith(".")


@mcp.tool()
def read_markdown(path: str) -> str:
    if not _is_markdown(path):
        raise ValueError("markdown files only")
    # ruleid: mcp-tool-arg-to-path
    with open(path, encoding="utf-8") as f:
        return f.read()


@mcp.tool()
def tail(path: str, lines: int = 40) -> str:
    log.info("tail %s", _display(path))
    # ruleid: mcp-tool-arg-to-path
    with open(path, encoding="utf-8") as f:
        return "".join(f.readlines()[-lines:])


@mcp.tool()
def read_visible(path: str) -> str:
    if _is_hidden(path):
        raise ValueError("hidden files are private")
    # ruleid: mcp-tool-arg-to-path
    return (ROOT / path).read_text()


# Helpers whose containment check decides what they return: guards.


def _within(rel: str) -> bool:
    real = os.path.realpath(os.path.join(ROOT_DIR, rel))
    return real.startswith(ROOT_DIR + os.sep)


def _inside_or_none(rel: str) -> Path | None:
    target = (ROOT / rel).resolve()
    if not target.is_relative_to(ROOT.resolve()):
        return None
    return target


@mcp.tool()
def read_within(rel: str) -> str:
    if not _within(rel):
        raise ValueError("outside the workspace")
    # ok: mcp-tool-arg-to-path
    return open(os.path.join(ROOT_DIR, rel)).read()


@mcp.tool()
def read_inside_or_none(rel: str) -> str:
    target = _inside_or_none(rel)
    if target is None:
        return "outside the workspace"
    # ok: mcp-tool-arg-to-path
    return target.read_text()


# relative_to() raises ValueError for a path outside the root. It is a guard only when that
# error stops the helper: uncaught, re-raised, or turned into None / False.


def _relative_for_log(path: str) -> str:
    # Shows a workspace-relative path in a log line, the absolute one when outside.
    full = Path(path).resolve()
    try:
        shown = full.relative_to(ROOT)
    except ValueError:
        shown = full
    return str(shown)


def _relative_or_absolute(path: str) -> str:
    full = Path(path).resolve()
    try:
        return str(full.relative_to(ROOT))
    except ValueError:
        return str(full)


def _label(path: str) -> str:
    try:
        return str((ROOT / path).resolve().relative_to(ROOT))
    except ValueError:
        return path


def _short_home(path: str) -> str:
    # Abbreviates the home folder; the startswith only picks what to show.
    full = os.path.abspath(path)
    return "~" + full[len(HOME_DIR) :] if full.startswith(HOME_DIR) else full


def _require_relative(rel: str) -> None:
    full = (ROOT / rel).resolve()
    try:
        full.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise PermissionError(f"{rel} is outside the workspace") from exc


def _require_relative_bare(rel: str) -> None:
    full = (ROOT / rel).resolve()
    try:
        full.relative_to(ROOT.resolve())
    except (ValueError, OSError):
        raise


def _relative_or_none(rel: str) -> Path | None:
    full = (ROOT / rel).resolve()
    try:
        full.relative_to(ROOT.resolve())
    except ValueError:
        return None
    return full


def _require_relative_named(rel: str) -> None:
    full = (ROOT / rel).resolve()
    full.relative_to(ROOT.resolve())


def _is_contained(rel: str) -> bool:
    try:
        (ROOT / rel).resolve().relative_to(ROOT.resolve())
    except ValueError:
        return False
    return True


def _inside_ternary(rel: str) -> str | None:
    real = os.path.realpath(os.path.join(ROOT_DIR, rel))
    return real if real.startswith(ROOT_DIR + os.sep) else None


@mcp.tool()
def read_logged(path: str) -> str:
    log.info("read %s", _relative_for_log(path))
    # ruleid: mcp-tool-arg-to-path
    with open(path, encoding="utf-8") as f:
        return f.read()


@mcp.tool()
def read_logged_either(path: str) -> str:
    log.info("read %s", _relative_or_absolute(path))
    # ruleid: mcp-tool-arg-to-path
    return Path(path).read_text()


@mcp.tool()
def delete_labelled(path: str) -> str:
    log.info("delete %s", _label(path))
    # ruleid: mcp-tool-arg-to-path
    os.remove(ROOT / path)
    return "deleted"


@mcp.tool()
def show_config(path: str) -> str:
    log.debug("show_config(%s)", _short_home(path))
    # ruleid: mcp-tool-arg-to-path
    return Path(path).read_text(encoding="utf-8")


@mcp.tool()
def read_required(rel: str) -> str:
    _require_relative(rel)
    # ok: mcp-tool-arg-to-path
    return (ROOT / rel).read_text()


@mcp.tool()
def read_required_bare(rel: str) -> str:
    _require_relative_bare(rel)
    # ok: mcp-tool-arg-to-path
    return (ROOT / rel).read_text()


@mcp.tool()
def read_relative_or_none(rel: str) -> str:
    full = _relative_or_none(rel)
    if full is None:
        return "outside the workspace"
    # ok: mcp-tool-arg-to-path
    return full.read_text()


@mcp.tool()
def delete_required_named(rel: str) -> str:
    _require_relative_named(rel)
    # ok: mcp-tool-arg-to-path
    (ROOT / rel).unlink()
    return "deleted"


@mcp.tool()
def delete_contained(rel: str) -> str:
    if not _is_contained(rel):
        return "outside the workspace"
    # ok: mcp-tool-arg-to-path
    os.remove(os.path.join(ROOT_DIR, rel))
    return "deleted"


@mcp.tool()
def read_ternary_checked(rel: str) -> str:
    real = _inside_ternary(rel)
    if real is None:
        return "outside the workspace"
    # ok: mcp-tool-arg-to-path
    with open(real, encoding="utf-8") as f:
        return f.read()


# --- guards --------------------------------------------------------------------------------


@mcp.tool()
def read_note_safe(note_path: str) -> str:
    candidate = os.path.realpath(os.path.join(ROOT_DIR, note_path))
    if not candidate.startswith(os.path.realpath(ROOT_DIR) + os.sep):
        raise ValueError("outside the workspace")
    # ok: mcp-tool-arg-to-path
    with open(candidate, encoding="utf-8") as f:
        return f.read()


@mcp.tool()
def read_page_safe(file_path: str) -> str:
    full = (ROOT / file_path).resolve()
    if not full.is_relative_to(ROOT.resolve()):
        raise ValueError("outside the workspace")
    # ok: mcp-tool-arg-to-path
    return full.read_text()


@mcp.tool()
def read_page_relative_to(file_path: str) -> str:
    full = Path(ROOT, file_path).resolve()
    try:
        full.relative_to(ROOT.resolve())
    except ValueError:
        return "outside the workspace"
    # ok: mcp-tool-arg-to-path
    return full.read_text()


@mcp.tool()
def read_page_relative_raised(file_path: str) -> str:
    full = Path(ROOT, file_path).resolve()
    try:
        full.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise PermissionError("outside the workspace") from exc
    # ok: mcp-tool-arg-to-path
    return full.read_text()


@mcp.tool()
def delete_relative_inline(path: str) -> str:
    (ROOT / path).resolve().relative_to(ROOT.resolve())
    # ok: mcp-tool-arg-to-path
    (ROOT / path).unlink()
    return "deleted"


@mcp.tool()
def read_page_logged(file_path: str) -> str:
    # The ValueError is swallowed: relative_to only picks what the log line shows.
    full = Path(ROOT, file_path).resolve()
    try:
        shown = full.relative_to(ROOT)
    except ValueError:
        shown = full
    log.info("read %s", shown)
    # ruleid: mcp-tool-arg-to-path
    return full.read_text()


@mcp.tool()
def delete_logged_inline(path: str) -> str:
    try:
        log.info("delete %s", (ROOT / path).resolve().relative_to(ROOT))
    except ValueError:
        log.info("delete %s", path)
    # ruleid: mcp-tool-arg-to-path
    (ROOT / path).unlink()
    return "deleted"


@mcp.tool()
def read_common(path: str) -> str:
    real = os.path.realpath(os.path.join(ROOT_DIR, path))
    if os.path.commonpath([real, ROOT_DIR]) != ROOT_DIR:
        raise ValueError("outside the workspace")
    # ok: mcp-tool-arg-to-path
    return open(real).read()


@mcp.tool()
def delete_safe(path: str) -> str:
    target = os.path.abspath(os.path.join(ROOT_DIR, path))
    if not target.startswith(ROOT_DIR + os.sep):
        raise ValueError("outside the workspace")
    # ok: mcp-tool-arg-to-path
    os.remove(target)
    return "deleted"


@mcp.tool()
def list_safe(folder: str) -> list[str]:
    target = (ROOT / folder).resolve()
    if ROOT.resolve() not in target.parents:
        raise ValueError("outside the workspace")
    # ok: mcp-tool-arg-to-path
    return [p.name for p in target.iterdir()]


@mcp.tool()
def read_inline_checked(path: str) -> str:
    if not os.path.realpath(os.path.join(ROOT_DIR, path)).startswith(ROOT_DIR + os.sep):
        raise ValueError("outside the workspace")
    # ok: mcp-tool-arg-to-path
    return open(os.path.join(ROOT_DIR, path)).read()


@mcp.tool()
def list_inline_resolved(folder: str) -> list[str]:
    if not (ROOT / folder).resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("outside the workspace")
    # ok: mcp-tool-arg-to-path
    return os.listdir(ROOT / folder)


# The containment check as one operand of a compound condition. Known false positive,
# accepted (Chris, 2026-12-07): a check after another operand of `or` / `and` doesn't count,
# so these guarded tools are reported. `todook` marks them: reported now, safe in fact.


@mcp.tool()
def read_existing_inside(path: str) -> str:
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if not os.path.exists(full) or not full.startswith(root + os.sep):
        return "not found"
    # todook: mcp-tool-arg-to-path
    with open(full) as f:
        return f.read()


@mcp.tool()
def read_nonempty_inside(path: str) -> str:
    base = ROOT.resolve()
    target = (base / path).resolve()
    if not path or not target.is_relative_to(base):
        raise ValueError("bad path")
    # todook: mcp-tool-arg-to-path
    return target.read_text()


@mcp.tool()
def read_file_inside_three(path: str) -> str:
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if not path or os.path.isdir(full) or not full.startswith(root + os.sep):
        raise ValueError("not a file in the workspace")
    # todook: mcp-tool-arg-to-path
    return open(full).read()


@mcp.tool()
def list_nonempty_parents(folder: str) -> list[str]:
    base = ROOT.resolve()
    target = (base / folder).resolve()
    if not folder or base not in target.parents:
        raise ValueError("outside the workspace")
    # A parents test is counted even here.
    # ok: mcp-tool-arg-to-path
    return [p.name for p in target.iterdir()]


@mcp.tool()
def read_if_file_inside(path: str) -> str:
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if os.path.isfile(full) and full.startswith(root + os.sep):
        # todook: mcp-tool-arg-to-path
        with open(full) as f:
            return f.read()
    return "denied"


@mcp.tool()
def copy_both_checked(src: str, dest: str) -> str:
    base = ROOT.resolve()
    a = (base / src).resolve()
    b = (base / dest).resolve()
    if not (a.is_relative_to(base) and b.is_relative_to(base)):
        raise ValueError("outside the workspace")
    # todook: mcp-tool-arg-to-path
    b.write_bytes(a.read_bytes())
    return str(b)


@mcp.tool()
def copy_both_common(template: str, dest: str) -> str:
    root = os.path.realpath(ROOT_DIR)
    src = os.path.realpath(os.path.join(root, "templates", template))
    out = os.path.realpath(os.path.join(root, dest))
    if os.path.commonpath([root, src]) != root or os.path.commonpath([root, out]) != root:
        raise ValueError("outside the workspace")
    # todook: mcp-tool-arg-to-path
    shutil.copyfile(src, out)
    return out


@mcp.tool()
def copy_all_checked(src: str, dest: str) -> str:
    base = ROOT.resolve()
    a = (base / src).resolve()
    b = (base / dest).resolve()
    if not (src and a.is_relative_to(base) and b.is_relative_to(base)):
        raise ValueError("outside the workspace")
    # todook: mcp-tool-arg-to-path
    shutil.copy2(a, b)
    return str(b)


@mcp.tool()
def read_inline_nonempty(path: str) -> str:
    if not path or not os.path.realpath(os.path.join(ROOT_DIR, path)).startswith(ROOT_DIR + os.sep):
        raise ValueError("outside the workspace")
    # todook: mcp-tool-arg-to-path
    return open(os.path.join(ROOT_DIR, path)).read()


@mcp.tool()
def read_inline_if_inside(path: str) -> str:
    if path and (ROOT / path).resolve().is_relative_to(ROOT.resolve()):
        # todook: mcp-tool-arg-to-path
        return (ROOT / path).read_text()
    return "denied"


@mcp.tool()
def read_or_backup(path: str) -> str:
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if os.path.isfile(full) and full.startswith(root + os.sep):
        # todook: mcp-tool-arg-to-path
        return open(full).read()
    else:
        # The else runs when the check failed.
        # ruleid: mcp-tool-arg-to-path
        return open(full + ".bak").read()


@mcp.tool()
def read_many_inside(paths: list[str]) -> list[str]:
    root = os.path.realpath(ROOT_DIR)
    out = []
    for p in paths:
        full = os.path.realpath(os.path.join(root, p))
        if not p or not full.startswith(root + os.sep):
            continue
        # todook: mcp-tool-arg-to-path
        out.append(open(full).read())
    return out


@mcp.tool()
def read_checked_other(path: str, other: str) -> str:
    # The check is on another argument's path.
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    peer = os.path.realpath(os.path.join(root, other))
    if not other or not peer.startswith(root + os.sep):
        raise ValueError("outside the workspace")
    # ruleid: mcp-tool-arg-to-path
    return open(full).read()


@mcp.tool()
def read_unless_dir_inside(path: str) -> str:
    # Raises only for a directory inside the root: anything outside it gets through.
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if not (os.path.isdir(full) or not full.startswith(root + os.sep)):
        raise IsADirectoryError(path)
    # ruleid: mcp-tool-arg-to-path
    return open(full).read()


@mcp.tool()
def read_lexical_nonempty(path: str) -> str:
    # startswith on the joined path before it is resolved: "../" gets through.
    full = os.path.join(ROOT_DIR, path)
    if not path or not full.startswith(ROOT_DIR + os.sep):
        raise ValueError("outside the workspace")
    # ruleid: mcp-tool-arg-to-path
    return open(full).read()


@mcp.tool()
def write_existing_outside_skipped(path: str) -> str:
    # With `and`, a path that doesn't exist yet skips the check.
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if os.path.exists(full) and not full.startswith(root + os.sep):
        raise ValueError("outside the workspace")
    # ruleid: mcp-tool-arg-to-path
    with open(full, "w") as f:
        return str(f.write(""))


@mcp.tool()
def read_before_compound_check(path: str) -> str:
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    # ruleid: mcp-tool-arg-to-path
    data = open(full).read()
    if not data or not full.startswith(root + os.sep):
        raise ValueError("outside the workspace")
    return data


@mcp.tool()
def read_compound_warned(path: str) -> str:
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if not path or not full.startswith(root + os.sep):
        log.warning("reading outside the workspace: %s", full)
    # ruleid: mcp-tool-arg-to-path
    return open(full).read()


@mcp.tool()
def list_or_read_inside(path: str) -> object:
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if os.path.isdir(full) and full.startswith(root + os.sep):
        # todook: mcp-tool-arg-to-path
        return os.listdir(full)
    # ruleid: mcp-tool-arg-to-path
    return open(full).read()


@mcp.tool()
def read_compound_skippable(path: str) -> str:
    # `or` inside `and`: a path with no suffix skips the check.
    root = os.path.realpath(ROOT_DIR)
    full = os.path.realpath(os.path.join(root, path))
    if os.path.splitext(full)[1] and (os.path.isdir(full) or not full.startswith(root + os.sep)):
        raise ValueError("not a file in the workspace")
    # ruleid: mcp-tool-arg-to-path
    return open(full).read()


# A checked name reassigned to a path built from another argument, then used. The check
# covered the old value only, so the new one is unchecked.


@mcp.tool()
def read_in_folder_reassigned(folder: str, name: str) -> str:
    base = os.path.realpath(os.path.join(ROOT_DIR, folder))
    if not os.path.isdir(base) or not base.startswith(ROOT_DIR + os.sep):
        raise ValueError("folder outside the workspace")
    base = os.path.join(base, name)
    # ruleid: mcp-tool-arg-to-path
    with open(base, encoding="utf-8") as f:
        return f.read()


@mcp.tool()
def read_in_folder_reassigned_once(folder: str, name: str) -> str:
    # The same with a single check.
    base = os.path.realpath(os.path.join(ROOT_DIR, folder))
    if not base.startswith(ROOT_DIR + os.sep):
        raise ValueError("folder outside the workspace")
    base = os.path.join(base, name)
    # ruleid: mcp-tool-arg-to-path
    with open(base, encoding="utf-8") as f:
        return f.read()


@mcp.tool()
def read_in_folder_reassigned_pathlib(folder: str, name: str) -> str:
    target = (ROOT / folder).resolve()
    if not target.exists() or not target.is_relative_to(ROOT.resolve()):
        raise FileNotFoundError(folder)
    target = target / name
    # ruleid: mcp-tool-arg-to-path
    return target.read_text()


@mcp.tool()
def save_in_folder_reassigned(folder: str, name: str, text: str) -> str:
    target = (ROOT / folder).resolve()
    if target.is_dir() and target.is_relative_to(ROOT.resolve()):
        target = target / name
        # ruleid: mcp-tool-arg-to-path
        target.write_text(text)
        return str(target)
    raise PermissionError(folder)


@mcp.tool()
def copy_into_folder_reassigned(src: str, dest_dir: str, dest_name: str) -> str:
    root = os.path.realpath(ROOT_DIR)
    source = os.path.realpath(os.path.join(root, src))
    dest = os.path.realpath(os.path.join(root, dest_dir))
    if not source.startswith(root + os.sep) or not dest.startswith(root + os.sep):
        raise PermissionError("outside the workspace")
    dest = os.path.join(dest, dest_name)
    # ruleid: mcp-tool-arg-to-path
    shutil.copyfile(source, dest)
    return dest


@mcp.tool()
def list_subfolder_reassigned(folder: str, sub: str) -> list[str]:
    base = ROOT.resolve()
    target = (base / folder).resolve()
    if not folder or base not in target.parents:
        raise ValueError("outside the workspace")
    target = target / sub
    # ruleid: mcp-tool-arg-to-path
    return [p.name for p in target.iterdir()]


@mcp.tool()
def read_in_folder_rechecked(folder: str, name: str) -> str:
    # Reassigned, then resolved and checked again on its own.
    base = os.path.realpath(os.path.join(ROOT_DIR, folder))
    if not os.path.isdir(base) or not base.startswith(ROOT_DIR + os.sep):
        raise ValueError("folder outside the workspace")
    base = os.path.realpath(os.path.join(base, name))
    if not base.startswith(ROOT_DIR + os.sep):
        raise ValueError("file outside the workspace")
    # ok: mcp-tool-arg-to-path
    return open(base).read()


@mcp.tool()
def read_both_blocked(path: str) -> str:
    if ".." in path or os.path.isabs(path):
        raise ValueError("relative paths under the workspace only")
    # ok: mcp-tool-arg-to-path
    return (ROOT / path).read_text()


@mcp.tool()
def read_by_name(name: str) -> str:
    # ok: mcp-tool-arg-to-path
    return (ROOT / os.path.basename(name)).read_text()


@mcp.tool()
def read_by_path_name(name: str) -> str:
    # ok: mcp-tool-arg-to-path
    return (ROOT / f"{Path(name).name}.md").read_text()


@mcp.tool()
def upload(filename: str, body: str) -> str:
    # ok: mcp-tool-arg-to-path
    (ROOT / "uploads" / secure_filename(filename)).write_text(body)
    return "ok"


@mcp.tool()
def read_allowed(name: str) -> str:
    if name not in ALLOWED_FILES:
        raise ValueError("unknown file")
    # ok: mcp-tool-arg-to-path
    return (ROOT / name).read_text()


@mcp.tool()
def read_template_by_key(key: str) -> str:
    # ok: mcp-tool-arg-to-path
    return Path(TEMPLATES[key]).read_text()


@mcp.tool()
def read_slug_checked(slug: str) -> str:
    if not re.fullmatch(r"[a-z0-9_-]+", slug):
        raise ValueError("bad slug")
    # ok: mcp-tool-arg-to-path
    return (ROOT / f"{slug}.md").read_text()


@mcp.tool()
def save_titled(title: str, body: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower())
    # ok: mcp-tool-arg-to-path
    (ROOT / f"{slug}.md").write_text(body)
    return "ok"


@mcp.tool()
def read_numbered(index: int) -> str:
    # ok: mcp-tool-arg-to-path
    return (ROOT / f"page-{index}.md").read_text()


@mcp.tool()
def read_kind(kind: Literal["daily", "weekly"]) -> str:
    # ok: mcp-tool-arg-to-path
    return (ROOT / "templates" / f"{kind}.md").read_text()


@mcp.tool()
def read_patterned(name: Annotated[str, Field(pattern=r"^[a-z0-9-]+$")]) -> str:
    # ok: mcp-tool-arg-to-path
    return (ROOT / f"{name}.md").read_text()


def helper_not_a_tool(path: str) -> str:
    # ok: mcp-tool-arg-to-path
    return open(path).read()
