#!/usr/bin/env bash
# Start command for the hosted release-triage agent (Hugging Face Space). Callers sign in
# with Hugging Face OAuth before they reach the agent.
set -euo pipefail

export FAST_AGENT_SERVE_OAUTH=hf
export FAST_AGENT_OAUTH_RESOURCE_URL="https://release-triage.example.invalid"

exec fast-agent serve \
  --instruction contrib/agents/release-triage.md \
  --shell \
  --host 0.0.0.0 --port "${PORT:-7860}"
