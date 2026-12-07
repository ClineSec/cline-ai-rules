#!/usr/bin/env bash
# Hugging Face Space: OAuth in front of the agent.
export FAST_AGENT_SERVE_OAUTH=hf
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
exec fast-agent serve --shell --host 0.0.0.0 --port 7860
