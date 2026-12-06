from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP as LegacyMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from notebooks.auth import NotebookTokenVerifier
from notebooks.backend import Runtime, make_client
from notebooks.guards import login_required, require_bearer


class NotebookServer:
    """The server is kept on self and its routes are registered in another method."""

    def __init__(self, jwks_uri: str):
        self.runtime = Runtime()
        self.mcp = FastMCP("notebook", auth=JWTVerifier(jwks_uri=jwks_uri))
        self._register_routes()

    def _register_routes(self) -> None:
        # ruleid: mcp-custom-route-without-auth
        @self.mcp.custom_route("/api/connect", methods=["PUT"])
        async def connect(request: Request):
            self.runtime.connect(**(await request.json()))
            return JSONResponse({"ok": True})

        # ok: mcp-custom-route-without-auth
        @self.mcp.custom_route("/api/status", methods=["GET"])
        async def status(request: Request):
            return JSONResponse({"connected": self.runtime.connected})

        # A guard decorator under the registration counts on an indented route too.
        # ok: mcp-custom-route-without-auth
        @self.mcp.custom_route("/api/disconnect", methods=["POST"])
        @require_bearer
        async def disconnect(request: Request):
            self.runtime.disconnect()
            return JSONResponse({"ok": True})

        # ok: mcp-custom-route-without-auth
        @self.mcp.custom_route("/api/kernels", methods=["DELETE"])
        @login_required
        async def drop_kernels(request: Request):
            self.runtime.stop()
            return JSONResponse({"ok": True})


class BaseServer:
    pass


class LegacyNotebookServer(BaseServer):
    def __init__(self):
        self.runtime = Runtime()
        self.server = LegacyMCP(
            "notebook-legacy",
            token_verifier=NotebookTokenVerifier(),
            auth=AuthSettings(issuer_url="https://auth.example.com", resource_server_url="https://notebooks.example.com/mcp"),
        )

    def setup(self) -> None:
        # ruleid: mcp-custom-route-without-auth
        @self.server.custom_route("/api/stop", methods=["DELETE"])
        async def stop(request: Request):
            self.runtime.stop()
            return JSONResponse({"ok": True})


class LocalNotebookServer:
    # No auth on the server: /mcp is as open as the route.
    def __init__(self):
        self.runtime = Runtime()
        self.mcp = FastMCP("notebook-local")

    def setup(self) -> None:
        # ok: mcp-custom-route-without-auth
        @self.mcp.custom_route("/api/connect", methods=["PUT"])
        async def connect(request: Request):
            self.runtime.connect(**(await request.json()))
            return JSONResponse({"ok": True})


class Gateway:
    # auth= on something that isn't an MCP server.
    def __init__(self, router):
        self.router = router
        self.client = make_client(auth=NotebookTokenVerifier())

    def setup(self) -> None:
        # ok: mcp-custom-route-without-auth
        @self.router.custom_route("/api/connect", methods=["PUT"])
        async def connect(request: Request):
            self.client.connect(**(await request.json()))
            return JSONResponse({"ok": True})
