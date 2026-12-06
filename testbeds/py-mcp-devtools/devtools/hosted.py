"""The shared-cluster deployment: the same tools behind the company's OAuth server.

Every request carries a bearer token that the cluster's identity provider issued for this
server; ClusterTokenVerifier checks it against the provider's introspection endpoint.
"""

import functools
import hashlib
import hmac
import os

import httpx
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from devtools.cache import clear_result_caches, count_tokens, pin_note, rebuild_search_index, warm_caches

ISSUER = os.environ.get("DEVTOOLS_ISSUER", "https://auth.example.com")
RESOURCE = os.environ.get("DEVTOOLS_RESOURCE", "https://devtools.example.com/mcp")

# The cluster's deploy hook calls these after a force-push.
CACHE_ADMIN_METHODS = ("POST", "DELETE")
NOTE_TOKEN_BUDGET = 2000


class ClusterTokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.post(f"{ISSUER}/oauth/introspect", data={"token": token})
        claims = resp.json()
        if not claims.get("active") or claims.get("aud") != RESOURCE:
            return None
        return AccessToken(token=token, client_id=claims["client_id"], scopes=claims.get("scope", "").split())


hosted = MCPServer(
    "devtools-hosted",
    token_verifier=ClusterTokenVerifier(),
    auth=AuthSettings(issuer_url=ISSUER, resource_server_url=RESOURCE, required_scopes=["devtools:read"]),
)


@hosted.custom_route("/healthz", methods=["GET"])
async def healthz(request: Request) -> Response:
    return JSONResponse({"status": "ok"})


@hosted.custom_route("/admin/cache", methods=CACHE_ADMIN_METHODS)
async def flush_cache(request: Request) -> Response:
    """Drop cached ripgrep and git-log results so agents see the rewritten history."""
    scope = request.query_params.get("scope", "all")
    return JSONResponse({"cleared": clear_result_caches(scope)})


@hosted.custom_route("/admin/reindex", methods=["POST"])
async def reindex(request: Request) -> Response:
    supplied = request.headers.get("x-devtools-admin-key", "")
    if not hmac.compare_digest(supplied, os.environ.get("DEVTOOLS_ADMIN_KEY", "")):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    return JSONResponse({"indexed": rebuild_search_index()})


def github_signature_required(handler):
    """Reject deliveries whose X-Hub-Signature-256 doesn't match the repository's webhook secret."""

    @functools.wraps(handler)
    async def checked(request: Request) -> Response:
        body = await request.body()
        expected = "sha256=" + hmac.new(
            os.environ.get("DEVTOOLS_WEBHOOK_SECRET", "").encode(), body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(request.headers.get("x-hub-signature-256", ""), expected):
            return JSONResponse({"error": "bad signature"}, status_code=401)
        return await handler(request)

    return checked


@hosted.custom_route("/hooks/github", methods=["POST"])
@github_signature_required
async def github_push(request: Request) -> Response:
    """GitHub push webhook: warm the caches for the pushed branch."""
    event = await request.json()
    return JSONResponse({"warmed": warm_caches(event["ref"])})


@hosted.custom_route("/admin/notes", methods=["POST"])
async def pin_release_note(request: Request) -> Response:
    """The deploy hook pins the release notes into every agent's context."""
    body = await request.json()
    if count_tokens(body["text"]) > NOTE_TOKEN_BUDGET:
        return JSONResponse({"error": "note is over the context budget"}, status_code=413)
    delivery = request.headers.get("idempotency-key")
    return JSONResponse({"pinned": pin_note(body["text"], delivery)})


if __name__ == "__main__":
    hosted.run("streamable-http", host="0.0.0.0", port=8443)
