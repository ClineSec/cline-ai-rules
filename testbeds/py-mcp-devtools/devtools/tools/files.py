"""Read files and list folders in the checkout.

Agents asked for a cheaper way to look at a file than search_code with a catch-all pattern.
Paths are relative to the checkout root.
"""

import logging
import os
from pathlib import Path

from devtools.app import mcp
from devtools.settings import settings

MAX_LINES = 400

log = logging.getLogger(__name__)


def _checkout_path(path: str) -> Path:
    # Clients sometimes send "/src/app.py" for a checkout-relative path.
    return settings.repo_root / path.lstrip("/")


def _resolve_in_checkout(path: str) -> Path:
    root = settings.repo_root.resolve()
    target = (root / path).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        raise ValueError(f"{path} is outside the checkout") from None
    return target


def _shown(path: str) -> str:
    # Audit lines use checkout-relative paths; anything else is logged in full.
    full = (settings.repo_root / path).resolve()
    try:
        return str(full.relative_to(settings.repo_root.resolve()))
    except ValueError:
        return str(full)


def _pattern_lines(path: str) -> list[str]:
    full = os.path.abspath(os.path.join(settings.repo_root, path))
    with open(full, encoding="utf-8") as fh:
        return [line.rstrip("\n") for line in fh if line.strip() and not line.startswith("#")]


@mcp.tool()
def read_file(path: str, start: int = 1, end: int = MAX_LINES) -> str:
    """Read lines start..end (1-based, inclusive) of a file in the checkout."""
    target = _checkout_path(path)
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    end = min(end, start + MAX_LINES - 1)
    return "\n".join(f"{n:>5}  {line}" for n, line in enumerate(lines[start - 1 : end], start))


@mcp.tool()
def list_folder(path: str = ".") -> list[str]:
    """List a folder in the checkout; folders end with "/"."""
    folder = _resolve_in_checkout(path)
    return sorted(f"{p.name}/" if p.is_dir() else p.name for p in folder.iterdir())


@mcp.tool()
def read_ignore_patterns(path: str = ".gitignore") -> list[str]:
    """Return the patterns in an ignore file (.gitignore, .dockerignore), comments left out."""
    return _pattern_lines(path)


@mcp.tool()
def count_lines(path: str) -> int:
    """Count the lines of a file in the checkout, to size a read_file window."""
    log.info("count_lines %s", _shown(path))
    with open(settings.repo_root / path, "rb") as fh:
        return sum(1 for _ in fh)
