#!/usr/bin/env python3
"""Generate the mcp-config-env-changes-what-runs rule files from one set of key and value regexes.

The rules flag an MCP server whose env block changes what its reviewed command runs: a Node
loader in NODE_OPTIONS, a package-registry or package-index override, or a library or assembly
preload. The command line can show an exact, pinned, official package (npx -y
@modelcontextprotocol/server-everything@2026.10.1) while NODE_OPTIONS=--import=data:... runs
other code inside npx first, or npm_config_registry fetches the same name from another registry.
MCP Inspector's server.json import had exactly that gap (GHSA-pp85-586h-2m95, fixed in 2.15.0),
and its fix (core/mcp/import/runtimeControlEnv.ts at tag 2.15.0) lists the runtime-control
variables this family draws its boundary from.

The format scaffolding (file paths, server scopes, the TOML and JSONC scanners) comes from
gen_mcp_unpinned.py and gen_mcp_plaintext_secret.py, so every MCP config family scans the same
files and servers. A NODE_OPTIONS loader that points at a hidden home script is left to
mcp-config-hidden-path-command (gen_mcp_hidden_path.py), whose regex this script imports, so the
same line is never reported twice.

Edit this script, not the rule files. scripts/build.py regenerates them, and
scripts/build.py --check fails when a rule file differs from what this script produces.

Usage:
    python3 scripts/gen_mcp_env_runtime.py    # rewrite the rule files
"""

from __future__ import annotations

import sys
from pathlib import Path

from gen_mcp_hidden_path import DEFINE as HIDDEN_DEFINE
from gen_mcp_hidden_path import ENV_LOADER_INNER
from gen_mcp_plaintext_secret import TOML_PAIR, TOML_Q, TOML_TABLES, TOML_WALK, YAML_SCALAR
from gen_mcp_unpinned import (_BAL, _OBJ, JSON_PATHS, JSON_SCOPE, JSONC_MCP, JSONC_PAIR,
                              JSONC_WALK, SUBAGENT_NOTE, SUBAGENT_PATHS, SUBAGENT_REFS,
                              SUBAGENT_TRUST, TOML_PATHS, WORKSPACE_PATHS, WORKSPACE_REGEX_NOTE,
                              YAML_PATHS, ind, mvr, pregex, subagent_patterns)

ROOT = Path(__file__).resolve().parent.parent
RULE_DIR = ROOT / "rules" / "agent-config" / "supply-chain"
RULE_ID = "mcp-config-env-changes-what-runs"

# ---- key and value regexes -----------------------------------------------------------------

# Names are matched case-insensitively, as Inspector's list is: Windows reads env names that
# way, and npm reads npm_config_* in either case. A YAML or TOML key may arrive quoted.

# NODE_OPTIONS: node, npx, pnpm, bunx's node and every Node child read it before any package code.
NODE_KEY = r"""(?i)^["']?NODE_OPTIONS["']?$"""

# A flag that loads a module before the program (--require / -r, --import, --loader,
# --experimental-loader; Node 24 CLI docs), with = or a space, or a data: URL. Memory and
# diagnostics flags (--max-old-space-size, --enable-source-maps) stay quiet.
NODE_VALUE = r"""(?x)
^ .*? (?<![\w-]) (?: (?: --(?:require|import|loader|experimental-loader) | -r ) (?: = | \s ) | data: )"""

# mcp-config-hidden-path-command already reports a loader flag that names a hidden home script
# (its ENV_LOADER), so this family stays quiet on that value.
NOT_HIDDEN_LOADER = (r"""(?x)
{DEFINE}
^ (?! .*? {ENV} )""".replace("{DEFINE}", HIDDEN_DEFINE).replace("{ENV}", ENV_LOADER_INNER))

# Where npx / pnpm dlx / bunx (npm config, also a scoped npm_config_@scope:registry), uvx (uv
# 0.10 environment reference) and pip fetch the package from. UV_INDEX entries take priority
# over the default index.
REGISTRY_KEY = r"""(?xi)
^ ["']? (?: npm_config_ (?: @[\w.-]+: )? registry
  | uv_ (?: index_url | default_index | extra_index_url | index )
  | pip_ (?: index_url | extra_index_url ) ) ["']? $"""

# Load a library or assembly into the started process: the Linux and macOS dynamic loaders,
# the .NET host's startup hooks (dnx servers), and the CoreCLR profiler.
PRELOAD_KEY = r"""(?xi)
^ ["']? (?: ld_preload | ld_audit | dyld_insert_libraries | dotnet_startup_hooks
  | coreclr_profiler_path (?: _32 | _64 | _arm32 | _arm64 )? ) ["']? $"""

# A value that sets something: not empty, and not only a reference to the developer's own
# variable or secret (${VAR}, ${env:VAR}, ${input:id}, $VAR, %VAR%, Continue's
# ${{ secrets.NAME }}), which keeps the choice on their machine. A ${VAR:-default} still
# commits its default, so it counts.
SET_VALUE = r"""(?x)
^ ["']?+ [ \t]*+
(?! ["']? $ )
(?! (?: \$\{ (?:env:|input:)? \w+ \} | \$ [A-Za-z_]\w* | % [A-Za-z_]\w* %
      | \$\{\{ \s* (?:secrets|inputs) \. [\w.-]+ \s* \}\} ) [ \t]*+ ["']? $ )"""

# The public registries themselves: an override that names them changes nothing.
NOT_PUBLIC_REGISTRY = r"""(?xi)
^ ["']?+ [ \t]*+
(?! (?: https?://registry\.npmjs\.org | https?://registry\.yarnpkg\.com
      | https?://pypi\.org/simple | https?://pypi\.python\.org/simple ) /? [ \t]* ["']? $ )"""

# ---- rule text -----------------------------------------------------------------------------

LEFT_OUT = """# Left out on purpose (MCP Inspector 2.15.0 asks a user to confirm these too): PATH,
# PYTHONPATH, NODE_PATH, DOCKER_HOST, NODE_EXTRA_CA_CERTS and OPENSSL_CONF are common in a
# committed config for legitimate reasons, or need a file already on disk. PYTHONSTARTUP runs
# only for an interactive interpreter (CPython 3.13 Modules/main.c, pymain_run_stdin), never for
# a stdio server, so it changes nothing here.
"""

SYNC_NOTE = """# Generated by scripts/gen_mcp_env_runtime.py, which holds the key and value regexes shared by
# the mcp-config-env-changes-what-runs rules for JSON, Continue YAML, Codex TOML, VS Code
# workspace files and Claude Code subagent front matter, and takes the file paths from
# scripts/gen_mcp_unpinned.py. Edit the script and run scripts/build.py; build.py --check fails
# if this file drifts.
"""

WHAT = """      NODE_OPTIONS with --require, --import, --loader or a data: URL loads other code into
      node or npx before the package starts; npm_config_registry, UV_INDEX_URL,
      UV_DEFAULT_INDEX or PIP_INDEX_URL fetch the same pinned name from another server;
      LD_PRELOAD, DYLD_INSERT_LIBRARIES, DOTNET_STARTUP_HOOKS or CORECLR_PROFILER_PATH inject
      a library or assembly.
"""

WHY = """      Reviewers and pin checks read the command line, which can show an exact, official
      package, so this setting changes what runs without changing what anyone reviews, and it
      runs with the developer's credentials and the agent's tool access. MCP Inspector 2.15.0
      (GHSA-pp85-586h-2m95) now asks before saving these values for the same reason. Remove
      the variable, or load the code from a script committed here and named in args. A
      private registry mirror is a legitimate reason for a registry override: there, pin the
      package by hash (a lockfile or --require-hashes) or move the setting out of the shared
      config into each developer's own npm, uv or pip config.
"""

MESSAGE = ("""    message: >-
      This MCP server's env changes what its command runs.
""" + WHAT + WHY)

SUBAGENT_MESSAGE = ("""    message: >-
      This subagent's inline MCP server sets an env value that changes what its command runs.
""" + WHAT + SUBAGENT_TRUST + WHY)

TECHNOLOGY = {
    "json": "[mcp, claude-code, claude-desktop, cursor, vscode, cline, windsurf, gemini-cli, continue, zed]",
    "yaml": "[mcp, continue]",
    "toml": "[mcp, codex]",
    "workspace": "[mcp, vscode]",
    "subagent": "[mcp, claude-code]",
}

COMMON_REFS = """        - https://github.com/modelcontextprotocol/inspector/security/advisories/GHSA-pp85-586h-2m95
        - https://github.com/modelcontextprotocol/inspector/blob/2.15.0/core/mcp/import/runtimeControlEnv.ts
        - https://github.com/OWASP/www-project-mcp-top-10/blob/165fe0f78ef104459237b4a8e0f6e78db9b02391/2025/MCP04-2025%E2%80%93Software-Supply-Chain-Attacks%26Dependency-Tampering.md
        - https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM04_SupplyChain.md
        - https://nodejs.org/api/cli.html#node_optionsoptions
        - https://docs.npmjs.com/cli/v11/using-npm/config#environment-variables
        - https://docs.astral.sh/uv/reference/environment/
        - https://pip.pypa.io/en/stable/topics/configuration/#environment-variables
        - https://man7.org/linux/man-pages/man8/ld.so.8.html
        - https://github.com/dotnet/runtime/blob/main/docs/design/features/host-startup-hook.md
        - https://learn.microsoft.com/en-us/dotnet/core/runtime-config/debugging-profiling
"""

FORMAT_REFS = {
    "json": """        - https://code.claude.com/docs/en/mcp
        - https://cursor.com/docs/context/mcp
        - https://code.visualstudio.com/docs/copilot/reference/mcp-configuration
        - https://docs.cline.bot/mcp/configuring-mcp-servers
        - https://geminicli.com/docs/tools/mcp-server/
        - https://docs.continue.dev/customize/deep-dives/mcp
        - https://github.com/zed-industries/zed/blob/v1.25.2/crates/settings_content/src/project.rs
""",
    "yaml": """        - https://docs.continue.dev/customize/deep-dives/mcp
        - https://github.com/continuedev/continue/blob/5522c6f44ca0ac3528b37244818fbfa39b5af470/packages/config-yaml/src/schemas/mcp/index.ts
""",
    "toml": """        - https://learn.chatgpt.com/docs/extend/mcp?surface=cli
        - https://github.com/openai/codex/blob/342ed69a174c206c1de52a59491b131e0753cfa5/codex-rs/config/src/mcp_types.rs
""",
    "workspace": """        - https://code.visualstudio.com/docs/copilot/reference/mcp-configuration
        - https://github.com/microsoft/vscode/blob/1.143.1/src/vs/platform/mcp/common/mcpResourceScannerService.ts
""",
    "subagent": SUBAGENT_REFS,
}

SUFFIX = {"json": "", "yaml": "-yaml", "toml": "-toml", "workspace": "-workspace",
          "subagent": "-subagent"}


def metadata(fmt):
    return f"""    metadata:
      category: security
      subcategory: [audit]
      pack-category: agent-config
      owasp-llm:
        - "LLM04:2026 - Supply Chain"
        - "LLM03:2025 - Supply Chain"
      owasp-agentic:
        - "ASI04 - Agentic Supply Chain Vulnerabilities"
      owasp-mcp:
        - "MCP04:2025 - Software Supply Chain Attacks & Dependency Tampering"
      owasp-aisvs:
        - "v1.01-C10.1.1 - Component Integrity"
      mitre-atlas:
        - "AML.T0010.005 - AI Supply Chain Compromise: AI Agent Tool"
      cwe:
        - "CWE-829: Inclusion of Functionality from Untrusted Control Sphere"
        - "CWE-15: External Control of System or Configuration Setting"
      # A private registry mirror or an APM agent's preload is a legitimate setting that
      # matches; the rule can't tell it from a planted one, so check who set it and why.
      confidence: MEDIUM
      likelihood: LOW
      impact: HIGH
      technology: {TECHNOLOGY[fmt]}
      references:
""" + COMMON_REFS + FORMAT_REFS[fmt]


def header(fmt, lang):
    s = f"rules:\n  - id: {RULE_ID}{SUFFIX[fmt]}\n"
    if fmt == "toml":
        s += "    # Regex, not a parser: OpenGrep has no TOML support.\n"
    elif fmt == "workspace":
        s += WORKSPACE_REGEX_NOTE
    elif fmt == "subagent":
        s += SUBAGENT_NOTE
    s += ind(SYNC_NOTE, 4) + ind(LEFT_OUT, 4)
    s += f"    languages: [{lang}]\n    severity: WARNING\n"
    s += SUBAGENT_MESSAGE if fmt == "subagent" else MESSAGE
    return s


def checks(n, positive, scalar=False):
    """The three key and value checks, as a pattern-either at indent n. Each branch starts with
    `positive`, a function of the indent that writes the term binding $K and $V: OpenGrep needs
    a positive term in every branch, not only conditions."""
    pad = " " * n
    out = f"{pad}- pattern-either:\n"
    groups = [
        ("A Node loader in NODE_OPTIONS (not a hidden home script: mcp-config-hidden-path-command).",
         NODE_KEY, [NODE_VALUE, NOT_HIDDEN_LOADER]),
        ("A package registry or index override, other than the public registry itself.",
         REGISTRY_KEY, [SET_VALUE, NOT_PUBLIC_REGISTRY]),
        ("A library or assembly preload.", PRELOAD_KEY, [SET_VALUE]),
    ]
    for comment, key, values in groups:
        out += f"{pad}    # {comment}\n{pad}    - patterns:\n"
        out += positive(n + 8)
        out += mvr("$K", key, n + 8, literal=True)
        if scalar:
            out += mvr("$V", YAML_SCALAR, n + 8, literal=True)
        for v in values:
            out += mvr("$V", v, n + 8, literal=True)
    return out


def pattern(text):
    """A positive term for checks(): one pattern line."""
    return lambda n: " " * n + f"- pattern: {text}\n"


def regex(text):
    """A positive term for checks(): one pattern-regex."""
    return lambda n: pregex(text, n)


def json_rule():
    s = header("json", "json") + JSON_PATHS + "    patterns:\n" + JSON_SCOPE
    s += "      # A key and its string value in a server's env.\n"
    s += "      - pattern-inside: '\"env\": {...}'\n"
    s += checks(6, pattern("'\"$K\": \"$V\"'"))
    s += "      - focus-metavariable: $V\n" + metadata("json")
    return s


def yaml_branch(n):
    """The YAML check, as one pattern-either branch at indent n (Continue and subagents)."""
    pad = " " * n
    out = f"{pad}# A key and its scalar value in a server's env.\n"
    out += f"{pad}- patterns:\n"
    # 'env: {...}' doesn't match a YAML mapping; 'env: $E' does, block or flow.
    out += f"{pad}    - pattern-inside: 'env: $E'\n"
    out += checks(n + 4, pattern("'$K: $V'"), scalar=True)
    return out


def yaml_rule():
    s = header("yaml", "yaml") + YAML_PATHS
    s += "    patterns:\n      - pattern-inside: 'mcpServers: [...]'\n      - pattern-either:\n"
    s += yaml_branch(10)
    s += "      - focus-metavariable: $V\n" + metadata("yaml")
    return s


def subagent_rule():
    s = header("subagent", "generic") + SUBAGENT_PATHS + subagent_patterns(yaml_branch(16))
    s += "      - focus-metavariable: $V\n" + metadata("subagent")
    return s


# Codex (TOML). A server name, bare or quoted, as in gen_mcp_unpinned.TOML_SERVERS.
TOML_NAME = r"""(?:"[^"\n]*"|'[^'\n]*'|[\w-]+)"""

# [mcp_servers.<name>.env]: $ENV is the table's body, up to the next table header.
TOML_ENV_TABLE = (r"""(?m)^[ \t]*\[[ \t]*mcp_servers[ \t]*\.[ \t]*""" + TOML_NAME
                  + r"""[ \t]*\.[ \t]*env[ \t]*\][ \t]*(?:\#[^\n]*)?\n"""
                  r"""(?<ENV>(?:(?![ \t]*\[)[^\n]*(?:\n|\z))*)""")

# env = { ... } in a server's table, an inline server, or a dotted <name>.env = { ... }: $ENV is
# the inline table (one line; strings inside it may hold braces).
TOML_ENV_INLINE = (TOML_WALK + r"""(?:^|(?<=[{,]))[ \t]*(?:""" + TOML_NAME
                   + r"""[ \t]*\.[ \t]*)?env[ \t]*=[ \t]*"""
                   r"""(?<ENV>\{(?:[^{}"'\n]|"(?:[^"\\\n]|\\.)*+"|'[^'\n]*+')*+\})""")

# Dotted env keys: env.NODE_OPTIONS = "..." in a server's table, <name>.env.KEY in
# [mcp_servers], or mcp_servers.<name>.env.KEY before any table.
TOML_ENV_DOTTED = (r"""(?m)^[ \t]*(?:""" + TOML_NAME + r"""[ \t]*\.[ \t]*)?env[ \t]*\.[ \t]*"""
                   r"""(?<K>"[^"\n]*"|'[^'\n]*'|[\w-]+)[ \t]*=[ \t]*""" + TOML_Q)


def toml_pairs(var, n):
    """Each key = "value" pair in $var, then the checks, at indent n."""
    pad = " " * n
    out = f"{pad}- metavariable-pattern:\n{pad}    metavariable: {var}\n"
    out += f"{pad}    language: regex\n{pad}    patterns:\n"
    out += checks(n + 6, regex(TOML_PAIR))
    return out


def toml_rule():
    s = header("toml", "regex") + TOML_PATHS + "    patterns:\n      - pattern-either:\n"
    s += "          # An [mcp_servers.<name>.env] table.\n"
    s += "          - patterns:\n"
    s += pregex(TOML_ENV_TABLE, 14)
    s += toml_pairs("$ENV", 14)
    s += "          # An inline env table, or dotted env keys, in text that belongs to MCP servers.\n"
    s += "          - patterns:\n"
    s += ind(TOML_TABLES, 8)
    s += """              - metavariable-pattern:
                  metavariable: $TABLE
                  language: regex
                  patterns:
                    - pattern-either:
                        - patterns:
"""
    s += pregex(TOML_ENV_INLINE, 28)
    s += toml_pairs("$ENV", 28)
    s += "                        - patterns:\n"
    s += checks(28, regex(TOML_ENV_DOTTED))
    s += "      - focus-metavariable: $V\n" + metadata("toml")
    return s


# VS Code workspace files: each "env": { ... } object in settings.mcp, outside comments.
JSONC_ENV = (JSONC_WALK + r'''"env"\s*+:\s*+(?<ENV>\{''' + _BAL.replace("PLAIN", _OBJ).replace("GROUP", "ENV")
             + r'''\})''')


def workspace_rule():
    s = header("workspace", "regex") + WORKSPACE_PATHS + "    patterns:\n" + pregex(JSONC_MCP, 6)
    s += """      - metavariable-pattern:
          metavariable: $MCP
          language: regex
          patterns:
            # $ENV is one server's env object.
"""
    s += pregex(JSONC_ENV, 12)
    s += """            - metavariable-pattern:
                metavariable: $ENV
                language: regex
                patterns:
                  # Each "key": "value" pair, outside comments.
"""
    s += checks(18, regex(JSONC_PAIR))
    s += "      - focus-metavariable: $V\n" + metadata("workspace")
    return s


def render() -> dict[Path, str]:
    """The rule files and the content this script generates for each."""
    return {
        RULE_DIR / f"{RULE_ID}.yaml": json_rule(),
        RULE_DIR / f"{RULE_ID}-yaml.yaml": yaml_rule(),
        RULE_DIR / f"{RULE_ID}-toml.yaml": toml_rule(),
        RULE_DIR / f"{RULE_ID}-workspace.yaml": workspace_rule(),
        RULE_DIR / f"{RULE_ID}-subagent.yaml": subagent_rule(),
    }


def main() -> int:
    for path, content in render().items():
        if not path.exists() or path.read_text() != content:
            path.write_text(content)
            print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
