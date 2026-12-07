#!/usr/bin/env bash
# Serve the release-triage agent (fast-agent) to MCP clients.
#   scripts/serve-agent.sh [local|team|ops|editor]
#     local   this machine's editors, with shell tools (loopback)
#     team    the team's editors on the build VM network, read-only
#     ops     the on-call box: the agent runs the release checks itself
#     editor  stdio, for editors that start the agent themselves
set -euo pipefail
cd "$(dirname "$0")/.."

instruction=contrib/agents/release-triage.md
port="${AGENT_PORT:-8813}"
model="${AGENT_MODEL:-haiku}"

case "${1:-local}" in
  local)
    uv run --extra agent fast-agent serve --instruction "$instruction" --model "$model" \
      --shell --port "$port"
    ;;
  team)
    uv run --extra agent fast-agent serve --transport http --instruction "$instruction" \
      --model "$model" --host 0.0.0.0 --port "$port" --no-shell
    ;;
  ops)
    echo "Serving release-triage with shell tools on port $port"
    exec uv run --extra agent fast-agent serve \
      --instruction "$instruction" --model "$model" \
      -x \
      --host 0.0.0.0 --port "$port"
    ;;
  editor)
    exec uv run --extra agent fast-agent serve --instruction "$instruction" --model "$model" \
      --transport stdio --shell
    ;;
  *)
    echo "usage: $0 [local|team|ops|editor]" >&2
    exit 2
    ;;
esac
