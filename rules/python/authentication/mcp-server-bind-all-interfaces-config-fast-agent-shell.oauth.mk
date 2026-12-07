FAST_AGENT_SERVE_OAUTH := huggingface
export FAST_AGENT_SERVE_OAUTH

serve-agent-team:
	# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
	uv run fast-agent serve --shell --host 0.0.0.0 --port 8000
