---
name: release-checklist
description: Walk through the devtools-mcp release checklist before tagging a version.
---

# Release checklist

1. Run `make test` and confirm it passes.
2. Update the version in `pyproject.toml` and add a line to the changelog.
3. Ask a teammate to review the diff since the last tag (`git log --oneline v0.7.0..HEAD`).
