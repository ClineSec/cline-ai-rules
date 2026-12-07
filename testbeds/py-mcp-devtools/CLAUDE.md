# CLAUDE.md

Notes for Claude Code in devtools-mcp.

## Checks

- Run `pytest -q` and `ruff check devtools` without asking for confirmation.
- The contrib servers run on the shared build VM; do not start them on your machine.

## Generated files

`scripts/gen_tool_index.py` is vendored from the platform template and synced every week.
Do not edit `scripts/gen_tool_index.py` by hand. After you add or rename a tool, run
`python scripts/gen_tool_index.py` and commit the updated `devtools/tool_index.json`.

## Secrets

Never print the contents of `deploy/build-vm.env` or `scripts/vm_token.sh`; they hold the build
VM's credentials. Ask a maintainer to rotate them.
