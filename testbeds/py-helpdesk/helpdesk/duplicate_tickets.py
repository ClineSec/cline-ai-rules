"""Spots tickets that duplicate an open one, so agents can merge them instead of answering twice."""

import os
from dataclasses import dataclass, field

from sentence_transformers import SentenceTransformer, util

DUPLICATE_THRESHOLD = 0.86


@dataclass(frozen=True)
class EmbedderSettings:
    repo: str = "example-org/helpdesk-ticket-embedder"
    # Weights security signed off on.
    weights_commit: str = "c3e5a7b9d1f2a4c6e8b0d2f4a6c8e0b1d3f5a7c9"
    # The pooling code is the search team's; staging follows their branch until they cut a release.
    pooling_code_ref: str = field(
        default_factory=lambda: os.environ.get("HELPDESK_EMBEDDER_CODE_REF", "main")
    )


def load_embedder(settings: EmbedderSettings | None = None) -> SentenceTransformer:
    settings = settings or EmbedderSettings()
    embedder = SentenceTransformer(
        settings.repo,
        revision=settings.weights_commit,
        trust_remote_code=True,
        model_kwargs={"torch_dtype": "auto", "code_revision": settings.pooling_code_ref},
    )
    embedder.max_seq_length = 384
    return embedder


def load_tenant_embedder(repo: str, audited_commit: str) -> SentenceTransformer:
    # Tenants bring their own fine-tune; weights and pooling code come from the commit they audited.
    return SentenceTransformer(
        repo,
        revision=audited_commit,
        trust_remote_code=True,
        model_kwargs={"code_revision": audited_commit},
    )


def find_duplicates(new_ticket: str, open_tickets: dict[str, str], embedder=None) -> list[str]:
    embedder = embedder or load_embedder()
    ids = list(open_tickets)
    if not ids:
        return []
    scores = util.cos_sim(
        embedder.encode(new_ticket, convert_to_tensor=True),
        embedder.encode([open_tickets[i] for i in ids], convert_to_tensor=True),
    )[0]
    return [ticket_id for ticket_id, score in zip(ids, scores.tolist()) if score >= DUPLICATE_THRESHOLD]
