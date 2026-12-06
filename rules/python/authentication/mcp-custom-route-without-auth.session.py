import os

from fastmcp import FastMCP
from fastmcp.server.auth.providers.github import GitHubProvider
from starlette.middleware import Middleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from notebooks.prefs import save_prefs

mcp = FastMCP(
    "notebook-prefs",
    auth=GitHubProvider(
        client_id=os.environ["GITHUB_CLIENT_ID"],
        client_secret=os.environ["GITHUB_CLIENT_SECRET"],
        base_url="https://prefs.example.com",
    ),
)


# SessionMiddleware signs a cookie and authenticates nothing, and the API-key middleware below
# is commented out.
# ruleid: mcp-custom-route-without-auth
@mcp.custom_route("/prefs", methods=["POST"])
async def set_prefs(request: Request):
    save_prefs(await request.json())
    return JSONResponse({"ok": True})


# app = mcp.http_app(middleware=[Middleware(ApiKeyMiddleware, header="x-api-key")])
app = mcp.http_app(middleware=[Middleware(SessionMiddleware, secret_key=os.environ["SESSION_KEY"])])
