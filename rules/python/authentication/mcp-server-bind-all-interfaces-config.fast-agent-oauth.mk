export FAST_AGENT_SERVE_OAUTH ?= hf

serve-agent:
	# ok: mcp-server-bind-all-interfaces-config
	uv run fast-agent serve --host 0.0.0.0 --port 8000
