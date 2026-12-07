PORT ?= 8000

serve-agent-team:
	# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
	uv run fast-agent serve --shell --host 0.0.0.0 --port $(PORT)

serve-agent:
	# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
	uv run fast-agent serve --shell --port $(PORT)
