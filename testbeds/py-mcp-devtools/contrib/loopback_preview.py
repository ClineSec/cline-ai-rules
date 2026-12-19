"""Synthetic launchers for a local workspace preview service.

These launchers are static-analysis examples and are never invoked by the testbed.
"""

import fastmcp as fm

PREVIEW_PORT = 8814


async def serve_legacy_preview() -> None:
    preview = fm.FastMCP("workspace-preview")
    fm.settings.http_host_origin_protection = False
    await preview.run_http_async(host="localhost", port=PREVIEW_PORT)


async def serve_protected_preview() -> None:
    preview = fm.FastMCP("workspace-preview")
    fm.settings.http_host_origin_protection = False
    await preview.run_http_async(
        host="localhost", port=PREVIEW_PORT, host_origin_protection="auto"
    )


def make_embedded_preview():
    preview = fm.FastMCP("workspace-preview")
    fm.settings.http_host_origin_protection = "auto"
    return preview.http_app(path="/workspace-preview", host_origin_protection=False)
