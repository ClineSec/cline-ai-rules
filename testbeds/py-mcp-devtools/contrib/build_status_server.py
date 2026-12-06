"""Build status for the coding agents in the CI containers (standalone fastmcp).

Runs on the build VM as `python contrib/build_status_server.py`, so the agents in the job
containers can reach it over the bridge network. fastmcp reads its settings once, when it is
first imported, so the bind address and port are set before the import.
"""

import os
import subprocess

os.environ.setdefault("FASTMCP_HOST", "0.0.0.0")
os.environ.setdefault("FASTMCP_PORT", "8044")

from fastmcp import FastMCP  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

BUILDS_DIR = "/srv/builds"
VM_NAMES = ("localhost", "127.0.0.1", "build-vm.internal.invalid")
VM_ADDRESSES = ("127.0.0.1", "::1")
RETRY_QUEUE: list[str] = []

status = FastMCP("build-status", instructions="Recent builds and their logs on the build VM.")


@status.tool
def recent_builds(branch: str, limit: int = 10) -> str:
    """List the newest builds of a branch."""
    out = subprocess.run(
        args=f"ls -1t {BUILDS_DIR}/{branch} | head -n {limit}",
        shell=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return out.stdout


@status.tool
def build_log(build_id: str, lines: int = 100) -> str:
    """Tail one build's log."""
    out = subprocess.run(
        args=["tail", "-n", str(lines), "--", f"{BUILDS_DIR}/logs/{build_id}.log"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    return out.stdout


def _is_loopback_name(hostname: str | None) -> bool:
    return (hostname or "").lower() in VM_NAMES


# The VM's cron job retries flaky builds through this route; job containers must not.
@status.custom_route("/builds/retry", methods=["POST"])
async def retry_build(request: Request) -> JSONResponse:
    if not _is_loopback_name(request.url.hostname):
        return JSONResponse({"error": "retries are only accepted from the build VM"}, status_code=403)
    body = await request.json()
    RETRY_QUEUE.append(str(body["build_id"]))
    return JSONResponse({"queued": len(RETRY_QUEUE)})


# Cancelling also checks where the request came from, which a job container can't fake.
@status.custom_route("/builds/cancel", methods=["POST"])
async def cancel_build(request: Request) -> JSONResponse:
    client = request.client
    if not _is_loopback_name(request.url.hostname) or not (client and client.host in VM_ADDRESSES):
        return JSONResponse({"error": "cancels are only accepted from the build VM"}, status_code=403)
    body = await request.json()
    if str(body["build_id"]) in RETRY_QUEUE:
        RETRY_QUEUE.remove(str(body["build_id"]))
    return JSONResponse({"queued": len(RETRY_QUEUE)})


if __name__ == "__main__":
    status.run(transport="http")
