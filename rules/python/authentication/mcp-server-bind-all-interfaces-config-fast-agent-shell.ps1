# Serve the ops agent from the Windows build box.
# ruleid: mcp-server-bind-all-interfaces-config-fast-agent-shell
& uvx fast-agent-mcp serve --shell --host 0.0.0.0 --port 8000
# ok: mcp-server-bind-all-interfaces-config-fast-agent-shell
& uvx fast-agent-mcp serve --shell --host 127.0.0.1 --port 8000
