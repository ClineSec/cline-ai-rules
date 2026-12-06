from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from notebooks.backend import stop_backend
from notebooks.middleware import ApiKeyMiddleware

mcp = FastMCP(
    "notebook-gated",
    auth=JWTVerifier(jwks_uri="https://auth.example.com/.well-known/jwks.json", issuer="https://auth.example.com", audience="notebook-gated"),
)


# The whole HTTP app, custom routes included, sits behind an API-key middleware.
# ok: mcp-custom-route-without-auth
@mcp.custom_route("/api/stop", methods=["DELETE"])
async def stop(request: Request):
    stop_backend()
    return JSONResponse({"ok": True})


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=4040, middleware=[Middleware(ApiKeyMiddleware, header="x-api-key")])
