# Static-analysis cases only. None of the functions are called.
import fastmcp
from fastmcp import FastMCP


def serve_notes() -> None:
    fastmcp.settings.http_host_origin_protection = False
    server = fastmcp.FastMCP("notes")
    # ruleid: mcp-http-transport-without-host-validation
    server.run(transport="http", host="127.0.0.1")


async def serve_documents() -> None:
    server = FastMCP("documents")
    fastmcp.settings.http_host_origin_protection = False
    # ruleid: mcp-http-transport-without-host-validation
    await server.run_async("sse", host="localhost")
    # ruleid: mcp-http-transport-without-host-validation
    await server.run_http_async(host="::1")


def use_call_overrides() -> None:
    server = FastMCP("call-overrides")
    fastmcp.settings.http_host_origin_protection = False
    # ok: mcp-http-transport-without-host-validation
    server.run("http", host_origin_protection=True, allowed_hosts=["localhost"])
    # ok: mcp-http-transport-without-host-validation
    server.run("http", host_origin_protection="auto")
    # ruleid: mcp-http-transport-without-host-validation
    server.run("http", host_origin_protection=None)
    # ok: mcp-http-transport-without-host-validation
    server.run("http", **deployment_options())


def inline_opt_out() -> None:
    server = FastMCP("inline")
    fastmcp.settings.http_host_origin_protection = "auto"
    # ruleid: mcp-http-transport-without-host-validation
    server.run("http", host_origin_protection=False)


def superseded_opt_out() -> None:
    server = FastMCP("superseded")
    fastmcp.settings.http_host_origin_protection = False
    fastmcp.settings.http_host_origin_protection = True
    # ok: mcp-http-transport-without-host-validation
    server.run("http")
    fastmcp.settings.http_host_origin_protection = "auto"
    # ok: mcp-http-transport-without-host-validation
    server.run("http")
    fastmcp.settings.http_host_origin_protection = False
    fastmcp.settings.http_host_origin_protection = False
    # ruleid: mcp-http-transport-without-host-validation
    server.run("http")


def setting_changed_after_run() -> None:
    server = FastMCP("late-setting")
    fastmcp.settings.http_host_origin_protection = "auto"
    # ok: mcp-http-transport-without-host-validation
    server.run("http")
    fastmcp.settings.http_host_origin_protection = False


def other_transports() -> None:
    server = FastMCP("other-transports")
    fastmcp.settings.http_host_origin_protection = False
    # ok: mcp-http-transport-without-host-validation
    server.run("stdio")
    # ok: mcp-http-transport-without-host-validation
    server.run("http", host="0.0.0.0")
    # ok: mcp-http-transport-without-host-validation
    server.run("http", host="192.0.2.10")


def other_server() -> None:
    from notes.protocol import FastMCP as NotesServer

    server = NotesServer("lookalike")
    fastmcp.settings.http_host_origin_protection = False
    # ok: mcp-http-transport-without-host-validation
    server.run("http")



def register_preview(register) -> None:
    server = FastMCP("preview")
    fastmcp.settings.http_host_origin_protection = False
    # ok: mcp-http-transport-without-host-validation
    register(lambda: server.run("http"))
    fastmcp.settings.http_host_origin_protection = True


def indirect_setting() -> None:
    flag = False
    fastmcp.settings.http_host_origin_protection = flag
    server = FastMCP("literal-only")
    # ok: mcp-http-transport-without-host-validation
    server.run("http")


def possibly_superseded_setting(protect_preview: bool) -> None:
    fastmcp.settings.http_host_origin_protection = False
    if protect_preview:
        fastmcp.settings.http_host_origin_protection = "auto"
    server = FastMCP("conditional")
    # ok: mcp-http-transport-without-host-validation
    server.run("http")


def app_factory_with_process_setting() -> None:
    server = FastMCP("embedded-notes")
    fastmcp.settings.http_host_origin_protection = "auto"
    # ok: mcp-http-transport-without-host-validation
    server.http_app(host_origin_protection=False)


def app_factory_without_process_setting() -> None:
    server = FastMCP("embedded-notes")
    # ruleid: mcp-http-transport-without-host-validation
    server.http_app(host_origin_protection=False)
    # ruleid: mcp-http-transport-without-host-validation
    server.http_app()


def app_factory_with_global_opt_out() -> None:
    server = FastMCP("embedded-notes")
    fastmcp.settings.http_host_origin_protection = False
    # ok: mcp-http-transport-without-host-validation
    server.http_app()
