#!/usr/bin/env bash
# Hosted agent with Hugging Face OAuth in front of it.
set -euo pipefail
# ok: mcp-server-bind-all-interfaces-config
FAST_AGENT_SERVE_OAUTH=huggingface fast-agent serve --host 0.0.0.0
# FASTMCP_HOST is not affected by fast-agent's OAuth setting.
# ruleid: mcp-server-bind-all-interfaces-config
export FASTMCP_HOST=0.0.0.0
