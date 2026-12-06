import hmac
import os
import secrets

from fastapi import FastAPI
from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier
from fastmcp.server.dependencies import get_access_token
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from notebooks.backend import set_backend, stop_backend
from notebooks.auth import NotebookTokenVerifier, require_admin, require_api_key
from notebooks.errors import json_errors
from notebooks.keys import create_api_key, issue_token
from notebooks.llm import count_tokens, embed_and_store, num_tokens_from_string, tokenize
from notebooks.posts import save_post, set_author, update_authority_score
from notebooks.auth import authorize_request
from notebooks import guards
from notebooks.guards import jwt_required, require_bearer, require_json, require_role, verify_signature
from notebooks.llm import track_token_usage

LOCAL_NAMES = ("localhost", "127.0.0.1", "::1")
ADMIN_METHODS = ["POST", "DELETE"]

verifier = JWTVerifier(
    jwks_uri="https://auth.example.com/.well-known/jwks.json",
    issuer="https://auth.example.com",
    audience="notebook-tools",
)
mcp = FastMCP("notebook-tools", auth=verifier)


# --- State-changing routes next to an authenticated /mcp endpoint ---

# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/connect", methods=["PUT"])
async def connect(request: Request):
    data = await request.json()
    set_backend(url=data["runtime_url"], token=data["runtime_token"])
    return JSONResponse({"ok": True})


# Methods passed positionally, lower case (Starlette upper-cases them).
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/kernel", ["get", "delete"])
async def kernel(request: Request):
    if request.method == "DELETE":
        stop_backend()
    return JSONResponse({"ok": True})


# Methods from a module constant.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/cache", methods=ADMIN_METHODS)
async def flush_cache(request: Request):
    stop_backend()
    return JSONResponse({"flushed": True})


# A synchronous handler (Starlette runs it in a thread).
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/settings", methods=["PATCH"], name="settings")
def patch_settings(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# --- "Local only" gates on the Host header, which the client sets ---

# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/stop", methods=["DELETE"])
async def stop(request: Request):
    if request.url.hostname not in ("localhost", "127.0.0.1"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/rotate", methods=["POST"])
async def rotate(request: Request):
    host = request.headers.get("host", "").split(":")[0]
    if host not in LOCAL_NAMES:
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# --- Quiet ---

# ok: mcp-custom-route-without-auth
@mcp.custom_route("/health", methods=["GET"])
async def health(request: Request):
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/status", methods=["GET", "HEAD", "OPTIONS"])
async def status(request: Request):
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/reset", methods=["POST"])
async def reset(request: Request):
    if request.headers.get("authorization") != f"Bearer {os.environ['MCP_TOKEN']}":
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/import", methods=["POST"])
async def import_notebook(request: Request):
    supplied = request.headers.get("X-Api-Key", "")
    if not hmac.compare_digest(supplied, os.environ["NOTEBOOK_ADMIN_KEY"]):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    stop_backend()
    return JSONResponse({"ok": True})


# The peer address can't be set by the client.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/restart", methods=["POST"])
async def restart(request: Request):
    if request.client.host != "127.0.0.1":
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# Host check for DNS rebinding plus the peer check, as the jupyter-mcp-server fix does.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/shutdown", methods=["POST"])
async def shutdown(request: Request):
    if request.url.hostname not in LOCAL_NAMES or request.client is None or request.client.host not in ("127.0.0.1", "::1"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# fastmcp's auth middleware still fills in the token for custom routes.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/upload", methods=["POST"])
async def upload(request: Request):
    token = get_access_token()
    if token is None:
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/purge", methods=["DELETE"])
async def purge(request: Request):
    if not request.user.is_authenticated:
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    stop_backend()
    return JSONResponse({"ok": True})


# A guard decorator under the registration.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/users", methods=["POST"])
@require_admin
async def add_user(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# Part of the OAuth flow, public by design.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/oauth/callback", methods=["POST"])
async def oauth_callback(request: Request):
    form = await request.form()
    set_backend(url=form["state"], token=form["code"])
    return JSONResponse({"ok": True})


# A Host check on a read-only route.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/kernels", methods=["GET"])
async def kernels(request: Request):
    if request.url.hostname != "localhost":
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({"kernels": []})


# Reading the Host header to build a link doesn't make a POST authenticated.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/share", methods=["POST"])
async def share(request: Request):
    link = f"{request.url.scheme}://{request.url.hostname}/notebooks/shared"
    stop_backend()
    return JSONResponse({"link": link})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/sync", methods=["POST"])
async def sync(request: Request):
    bearer = request.headers.get("authorization", "").removeprefix("Bearer ")
    if await verifier.verify_token(bearer) is None:
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    stop_backend()
    return JSONResponse({"ok": True})


# --- Comments and docstrings are not checks ---

# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/workspaces/{ws}", methods=["DELETE"])
async def remove_workspace(request: Request):
    # TODO: require auth (tracked in #41); only the UI calls this today
    stop_backend()
    return JSONResponse({"deleted": True})


# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/internal/refresh", methods=["POST"])
async def refresh(request: Request):
    """Refresh the cached upstream token (called by the cron job)."""
    stop_backend()
    return JSONResponse({"ok": True})


# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/rebuild", methods=["POST"])
async def rebuild(request: Request):
    # The proxy checks request.client.host and calls verify_token() before forwarding.
    stop_backend()
    return JSONResponse({"ok": True})


# Making a token is not checking one.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/invites", methods=["POST"])
async def invite(request: Request):
    code = secrets.token_urlsafe(16)
    set_backend(url="https://notebooks.example.com", token=code)
    return JSONResponse({"code": code})


# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/models/{model_id}", methods=["DELETE"])
# auth is handled by check_auth() at the gateway
@json_errors
async def delete_model(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# The guard decorator can sit under another decorator.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/groups", methods=["POST"])
@json_errors
@require_api_key
async def add_group(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# A credential header read from a copy of the headers.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/export", methods=["POST"])
async def export(request: Request):
    headers = request.headers
    if not hmac.compare_digest(headers.get("x-api-key", ""), os.environ["NOTEBOOK_ADMIN_KEY"]):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    stop_backend()
    return JSONResponse({"ok": True})


# The peer address read through a local variable or getattr, as the jupyter-mcp-server fix does.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/halt", methods=["DELETE"])
async def halt(request: Request):
    client = request.client
    if client is None or client.host not in ("127.0.0.1", "::1"):
        return JSONResponse({"error": "local only"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/pause", methods=["POST"])
async def pause(request: Request):
    client = request.client
    if not (client and client.host in LOCAL_NAMES):
        return JSONResponse({"error": "local only"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/resume", methods=["POST"])
async def resume(request: Request):
    peer = getattr(request.client, "host", None)
    if peer not in ("127.0.0.1", "::1"):
        return JSONResponse({"error": "local only"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# --- Calls and headers that only sound like credentials ---

# Minting a key or a token is not checking one.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/keys", methods=["POST"])
async def new_key(request: Request):
    body = await request.json()
    return JSONResponse({"key": create_api_key(owner=body["owner"])})


# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/share-links", methods=["POST"])
async def share_link(request: Request):
    return JSONResponse({"token": issue_token(scope="read")})


# LLM token counting and tokenizing.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/ingest", methods=["POST"])
async def ingest(request: Request):
    body = await request.json()
    if count_tokens(body["text"]) > 8000:
        return JSONResponse({"error": "too long"}, status_code=413)
    return JSONResponse({"id": await embed_and_store(body["text"])})


# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/summarize", methods=["POST"])
async def summarize(request: Request):
    body = await request.json()
    if num_tokens_from_string(body["text"], "cl100k_base") > 4000:
        return JSONResponse({"error": "too long"}, status_code=413)
    return JSONResponse({"ok": True})


# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/chunk", methods=["POST"])
async def chunk(request: Request):
    body = await request.json()
    return JSONResponse({"n": len(tokenize(body["text"]))})


# "author" and "authority" are not auth.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/posts", methods=["POST"])
async def create_post(request: Request):
    body = await request.json()
    post = save_post(body["title"], body["content"])
    set_author(post, body["author"])
    update_authority_score(post)
    return JSONResponse({"id": post.id})


# An idempotency key or an LLM token limit is not a credential header.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/jobs", methods=["POST"])
async def submit_job(request: Request):
    idem = request.headers.get("idempotency-key")
    limit = request.headers.get("x-max-tokens", "1024")
    body = await request.json()
    return JSONResponse({"job": await embed_and_store(body["text"], dedupe=idem, limit=limit)})


# A check named for authorizing still counts.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/members", methods=["POST"])
async def add_member(request: Request):
    await authorize_request(request, scope="admin")
    stop_backend()
    return JSONResponse({"ok": True})


# An admin key header still counts.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/quota", methods=["PATCH"])
async def set_quota(request: Request):
    if request.headers.get("x-admin-key") != os.environ["NOTEBOOK_ADMIN_KEY"]:
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    stop_backend()
    return JSONResponse({"ok": True})


# Guard decorators use the same words as guard calls: bearer, JWT, verify, signature, scope, role.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/plugins", methods=["POST"])
@require_bearer
async def add_plugin(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/backends", methods=["PUT"])
@jwt_required
async def put_backend(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/hooks/github", methods=["POST"])
@verify_signature
async def github_hook(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/notebooks", methods=["DELETE"])
@guards.require_scope("notebooks:write")
async def drop_notebooks(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/kernels/restart", methods=["POST"])
@require_role("operator")
async def restart_kernels(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# A decorator that counts LLM tokens, or checks the body's type, guards nothing.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/complete", methods=["POST"])
@track_token_usage
async def complete(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/annotations", methods=["POST"])
@require_json
async def annotate(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# A guard decorator above the registration wraps the function after custom_route has already
# registered the bare handler, so the route is still open.
@require_bearer
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/datasets", methods=["DELETE"])
async def drop_datasets(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# A commented-out guard decorator guards nothing.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/api/exports", methods=["DELETE"])
# @require_bearer
async def drop_exports(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# The guard can follow a decorator written over several lines, and a call spread over lines.
# ok: mcp-custom-route-without-auth
@mcp.custom_route(
    "/api/snapshots",
    methods=["POST"],
)
@json_errors(
    status_code=500,
)
@require_role("operator")
async def snapshot(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# --- A server built in a factory function: the routes are indented, and the same guard rules
# apply as at the top of the module ---


def create_server(settings):
    server = FastMCP("notebook-factory", auth=JWTVerifier(jwks_uri=settings.jwks_uri))

    # ok: mcp-custom-route-without-auth
    @server.custom_route("/api/factory/plugins", methods=["POST"])
    @require_bearer
    async def add_factory_plugin(request: Request):
        stop_backend()
        return JSONResponse({"ok": True})

    # ok: mcp-custom-route-without-auth
    @server.custom_route(
        "/api/factory/snapshots",
        methods=["PUT"],
    )
    @json_errors(status_code=500)
    @require_role("operator")
    async def factory_snapshot(request: Request):
        stop_backend()
        return JSONResponse({"ok": True})

    # ruleid: mcp-custom-route-without-auth
    @server.custom_route("/api/factory/backends", methods=["PUT"])
    async def put_factory_backend(request: Request):
        set_backend(**(await request.json()))
        return JSONResponse({"ok": True})

    @require_bearer
    # ruleid: mcp-custom-route-without-auth
    @server.custom_route("/api/factory/datasets", methods=["DELETE"])
    async def drop_factory_datasets(request: Request):
        stop_backend()
        return JSONResponse({"ok": True})

    # ruleid: mcp-custom-route-without-auth
    @server.custom_route("/api/factory/exports", methods=["DELETE"])
    # @require_bearer
    async def drop_factory_exports(request: Request):
        stop_backend()
        return JSONResponse({"ok": True})

    # ruleid: mcp-custom-route-without-auth
    @server.custom_route("/api/factory/annotations", methods=["POST"])
    @require_json
    async def factory_annotate(request: Request):
        stop_backend()
        return JSONResponse({"ok": True})

    return server


# --- Ordinary Starlette routes aren't custom routes ---

async def webhook(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# ok: mcp-custom-route-without-auth
site = Starlette(routes=[Route("/hooks/build", webhook, methods=["POST"])])

api = FastAPI()


# ok: mcp-custom-route-without-auth
@api.post("/api/connect")
async def api_connect(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# --- MCP Python SDK 2.x MCPServer with token_verifier= and auth= ---

hosted = MCPServer(
    "notebook-hosted",
    token_verifier=NotebookTokenVerifier(),
    auth=AuthSettings(issuer_url="https://auth.example.com", resource_server_url="https://notebooks.example.com/mcp"),
)


# ruleid: mcp-custom-route-without-auth
@hosted.custom_route("/admin/reindex", methods=["POST"])
async def reindex(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})
