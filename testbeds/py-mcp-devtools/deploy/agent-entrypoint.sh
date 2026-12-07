#!/bin/sh
# Container entrypoint for the release-triage agent image. The port is published on
# 127.0.0.1 by compose; inside the container the agent has to listen on every interface.
set -eu
exec fast-agent serve --instruction /app/release-triage.md --host 0.0.0.0 --port 8813
