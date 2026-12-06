"""Result caches for the slow tools (ripgrep searches and git log walks)."""

from functools import lru_cache

from devtools.tools.search import search_code


@lru_cache(maxsize=256)
def cached_search(query: str, glob: str = "*") -> tuple[dict, ...]:
    return tuple(search_code(query, glob))


def clear_result_caches(scope: str = "all") -> list[str]:
    cleared = []
    if scope in ("all", "search"):
        cached_search.cache_clear()
        cleared.append("search")
    return cleared


def rebuild_search_index() -> int:
    cached_search.cache_clear()
    return 0


# Notes the deploy hook pins into every agent's context, keyed by the hook's idempotency key so
# a retried delivery doesn't pin the same note twice.
PINNED_NOTES: dict[str, str] = {}


def count_tokens(text: str) -> int:
    """Rough token count (about four characters a token) for the context budget."""
    return len(text) // 4 + 1


def pin_note(text: str, delivery_id: str | None = None) -> int:
    PINNED_NOTES[delivery_id or str(len(PINNED_NOTES))] = text
    return len(PINNED_NOTES)


def warm_caches(ref: str) -> int:
    """Re-run the common searches after a push so the first agent query on the branch is fast."""
    branch = ref.removeprefix("refs/heads/")
    return sum(len(cached_search(query, glob)) for query, glob in (("TODO", "*"), (branch, "*.md")))
