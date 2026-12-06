import os

from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP as LegacyMCP
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from notebooks.backend import set_backend, stop_backend
from notebooks.auth import NotebookTokenVerifier

# No auth on the server: /mcp is as open as the route, which mcp-server-exposed-without-auth
# and mcp-http-transport-without-host-validation report where the server is started.
local = FastMCP("notebook-local")


# ok: mcp-custom-route-without-auth
@local.custom_route("/api/connect", methods=["PUT"])
async def connect(request: Request):
    data = await request.json()
    set_backend(url=data["runtime_url"], token=data["runtime_token"])
    return JSONResponse({"ok": True})


# A "local only" gate is still reported without server auth: it is the route's only guard.
# ruleid: mcp-custom-route-without-auth
@local.custom_route("/api/stop", methods=["DELETE"])
async def stop(request: Request):
    if request.url.hostname not in ("localhost", "127.0.0.1"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# ruleid: mcp-custom-route-without-auth
@local.custom_route("/api/restart", methods=["POST"])
async def restart(request: Request):
    if request.headers["Host"] != "localhost:4040":
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


LOCAL_HOSTNAMES = {"localhost", "127.0.0.1", "::1"}


def _is_local_hostname(hostname: str | None) -> bool:
    return bool(hostname and hostname.lower() in LOCAL_HOSTNAMES)


# ruleid: mcp-custom-route-without-auth
@local.custom_route("/api/swap", methods=["PUT"])
async def swap(request: Request):
    if not _is_local_hostname(request.url.hostname):
        return JSONResponse({"error": "Invalid Host header"}, status_code=421)
    data = await request.json()
    set_backend(url=data["runtime_url"], token=data["runtime_token"])
    return JSONResponse({"ok": True})


# Reading the Host header to build a link is not a gate.
# ok: mcp-custom-route-without-auth
@local.custom_route("/api/share", methods=["POST"])
async def share(request: Request):
    link = f"{request.url.scheme}://{request.url.hostname}/notebooks/shared"
    return JSONResponse({"link": link})


# ok: mcp-custom-route-without-auth
@local.custom_route("/api/reload", methods=["POST"])
async def reload(request: Request):
    if request.client is None or request.client.host not in ("127.0.0.1", "::1"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


ALLOWED_HOSTS = {"localhost", "127.0.0.1", "::1"}
TRUSTED_NAMES = frozenset(["localhost", "127.0.0.1"])
PUBLIC_HOSTS = {"notebooks.example.com"}


# A set of local names under a name that doesn't say "local".
# ruleid: mcp-custom-route-without-auth
@local.custom_route("/api/attach", methods=["PUT"])
async def attach(request: Request):
    if request.url.hostname not in ALLOWED_HOSTS:
        return JSONResponse({"error": "Invalid Host header"}, status_code=421)
    data = await request.json()
    set_backend(url=data["runtime_url"], token=data["runtime_token"])
    return JSONResponse({"ok": True})


# ruleid: mcp-custom-route-without-auth
@local.custom_route("/api/detach", methods=["DELETE"])
async def detach(request: Request):
    host = request.headers.get("host", "").split(":")[0]
    if host not in TRUSTED_NAMES:
        return JSONResponse({"error": "Invalid Host header"}, status_code=421)
    stop_backend()
    return JSONResponse({"ok": True})


# A public host allowlist is not a "local only" gate.
# ok: mcp-custom-route-without-auth
@local.custom_route("/api/publish", methods=["POST"])
async def publish(request: Request):
    if request.url.hostname not in PUBLIC_HOSTS:
        return JSONResponse({"error": "Invalid Host header"}, status_code=421)
    stop_backend()
    return JSONResponse({"ok": True})


# The constant plus the peer address.
# ok: mcp-custom-route-without-auth
@local.custom_route("/api/evict", methods=["POST"])
async def evict(request: Request):
    if request.url.hostname not in ALLOWED_HOSTS or request.client is None or request.client.host not in ("127.0.0.1", "::1"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# A prefix test on the Host header: weaker still, since localhost.attacker.example passes.
# ruleid: mcp-custom-route-without-auth
@local.custom_route("/api/shutdown", methods=["POST"])
async def shutdown(request: Request):
    if not request.headers.get("host", "").startswith(("localhost", "127.0.0.1")):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# ruleid: mcp-custom-route-without-auth
@local.custom_route("/api/reset", methods=["POST"])
async def reset(request: Request):
    if not (request.url.hostname or "").startswith("127."):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# ruleid: mcp-custom-route-without-auth
@local.custom_route("/api/kernels/{kid}", methods=["DELETE"])
async def drop_kernel(request: Request):
    host = request.url.hostname or ""
    if not host.startswith(tuple(ALLOWED_HOSTS)):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# A prefix test on a public name is not a "local only" gate.
# ok: mcp-custom-route-without-auth
@local.custom_route("/api/announce", methods=["POST"])
async def announce(request: Request):
    if not (request.url.hostname or "").startswith("notebooks."):
        return JSONResponse({"error": "Invalid Host header"}, status_code=421)
    stop_backend()
    return JSONResponse({"ok": True})


# The Host check plus the peer address read through a local variable.
# ok: mcp-custom-route-without-auth
@local.custom_route("/api/compact", methods=["POST"])
async def compact(request: Request):
    client = request.client
    if request.url.hostname not in ALLOWED_HOSTS or not (client and client.host in ("127.0.0.1", "::1")):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    stop_backend()
    return JSONResponse({"ok": True})


# auth=None is no auth.
explicit = FastMCP("notebook-explicit", auth=None)


# ok: mcp-custom-route-without-auth
@explicit.custom_route("/api/clear", methods=["POST"])
async def clear(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


# fastmcp: auth assigned after construction.
late = FastMCP("notebook-late")
late.auth = JWTVerifier(jwks_uri="https://auth.example.com/.well-known/jwks.json", issuer="https://auth.example.com", audience="notebook-late")


# ruleid: mcp-custom-route-without-auth
@late.custom_route("/api/connect", methods=["PUT"])
async def late_connect(request: Request):
    data = await request.json()
    set_backend(url=data["runtime_url"], token=data["runtime_token"])
    return JSONResponse({"ok": True})


# MCP SDK 1.x FastMCP with token_verifier= and auth=.
legacy = LegacyMCP(
    "notebook-legacy",
    token_verifier=NotebookTokenVerifier(),
    auth=AuthSettings(issuer_url="https://auth.example.com", resource_server_url="https://notebooks.example.com/mcp"),
)


# ruleid: mcp-custom-route-without-auth
@legacy.custom_route("/api/connect", methods=["PUT", "POST"])
async def legacy_connect(request: Request):
    data = await request.json()
    set_backend(url=data["runtime_url"], token=data["runtime_token"])
    return JSONResponse({"ok": True})


# A server built in a factory.
def build_server() -> FastMCP:
    server = FastMCP("notebook-factory", auth=JWTVerifier(jwks_uri="https://auth.example.com/.well-known/jwks.json", issuer="https://auth.example.com", audience="notebook-factory"))

    # ruleid: mcp-custom-route-without-auth
    @server.custom_route("/api/connect", methods=["PUT"])
    async def factory_connect(request: Request):
        data = await request.json()
        set_backend(url=data["runtime_url"], token=data["runtime_token"])
        return JSONResponse({"ok": True})

    return server


if __name__ == "__main__":
    local.run(transport="http", host="127.0.0.1", port=4040)
