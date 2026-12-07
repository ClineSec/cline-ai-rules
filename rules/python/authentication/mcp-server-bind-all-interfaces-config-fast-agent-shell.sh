#!/usr/bin/env bash
# Serve the triage agent over MCP so the team's editors can call it.
set -euo pipefail

# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
uvx fast-agent-mcp@0.10.80 serve --model haiku --shell --host 0.0.0.0 --port 8000
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve -x --host 0.0.0.0
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --transport a2a --host=0.0.0.0 --shell
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --transport=http --shell --host "::"
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
uvx --from fast-agent-mcp==0.10.80 fast-agent serve --host '[::]' -x --instruction ./triage.md
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
exec "$HOME/.local/bin/fast-agent" serve --shell --host "${BIND:-0.0.0.0}" --port "$PORT"
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
uv run --with fast-agent-mcp fast-agent serve --shell \
  --host 0.0.0.0
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
bash -c "fast-agent serve --host 0.0.0.0 --shell"
case "$MODE" in
  # ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
  team) fast-agent serve --shell --host 0.0.0.0 ;;
esac
# An empty FAST_AGENT_SERVE_OAUTH leaves OAuth off.
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
FAST_AGENT_SERVE_OAUTH= fast-agent serve --shell --host 0.0.0.0

# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --host 0.0.0.0 --port 8080 --instruction ./agent.md
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --host 0.0.0.0 --no-shell
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --transport stdio --host 0.0.0.0 --shell
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --transport acp --shell
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --shell --host 127.0.0.1
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --shell
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --shell --host localhost
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent go --shell --host 0.0.0.0
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent-acp --shell
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
echo "for the team: fast-agent serve --shell --host 0.0.0.0"
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
# fast-agent serve --shell --host 0.0.0.0
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --host 0.0.0.0 # add --shell for the ops agent
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
fast-agent serve --shell --host 0.0.0.0.example.invalid
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
docker run --rm -p 8000:8000 example-org/agent fast-agent serve --shell --host 0.0.0.0
