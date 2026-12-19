import pydantic_ai_harness as harness
from pydantic_ai import Agent as HarnessAgent
from pydantic_ai_harness import Shell as HarnessShell
from pydantic_ai_harness.docker_container import DockerContainer
from pydantic_ai_harness.permissions import PermissionRule, Permissions as ReviewCommands
from pydantic_ai_harness.shell import Shell as PackageShell
from test_support import Diagnostics

direct = HarnessAgent(
    # ruleid: agent-shell-tool-on-host
    capabilities=[harness.Shell(working_dir='./fixture')],
)
# ruleid: agent-shell-tool-on-host
aliased = HarnessAgent(capabilities=[HarnessShell(working_dir='./fixture')])
# ruleid: agent-shell-tool-on-host
empty_allowlist = HarnessAgent(capabilities=[PackageShell(allowed_commands=[], working_dir='./fixture')])
# ruleid: agent-shell-tool-on-host
empty_tuple = HarnessAgent(capabilities=[HarnessShell(working_dir='./fixture', allowed_commands=())])
# ruleid: agent-shell-tool-on-host
broad_allowlist = HarnessAgent(capabilities=[HarnessShell(working_dir='./fixture', allowed_commands=['echo', 'python'])])
# ruleid: agent-shell-tool-on-host
unreviewed = HarnessAgent(capabilities=[ReviewCommands('full'), HarnessShell(working_dir='./fixture')])

# ok: agent-shell-tool-on-host
bare = HarnessAgent(capabilities=[HarnessShell()])
# ok: agent-shell-tool-on-host
none_dir = HarnessAgent(capabilities=[HarnessShell(working_dir=None)])
# ok: agent-shell-tool-on-host
unused = HarnessShell(working_dir='./fixture')
# ok: agent-shell-tool-on-host
sandbox = HarnessAgent(capabilities=[DockerContainer(image='example-org/worker'), HarnessShell()])
# ok: agent-shell-tool-on-host
narrow_list = HarnessAgent(capabilities=[HarnessShell(working_dir='./fixture', allowed_commands=['echo'])])
# ok: agent-shell-tool-on-host
reviewed = HarnessAgent(capabilities=[ReviewCommands(mode='read-only'), HarnessShell(working_dir='./fixture')])


class Shell:
    def __init__(self, *, working_dir):
        self.working_dir = working_dir


# ok: agent-shell-tool-on-host
lookalike = HarnessAgent(capabilities=[Shell(working_dir='./fixture')])

report_directory = './report-fixture'

# ruleid: agent-shell-tool-on-host
legacy_cwd_only = HarnessAgent(capabilities=[HarnessShell(report_directory, working_dir=report_directory)])
legacy_cwd_narrow_keyword = HarnessAgent(
    # ok: agent-shell-tool-on-host
    capabilities=[HarnessShell(report_directory, working_dir=report_directory, allowed_commands=['echo'])],
)


def configure_shell(legacy_options, command_options):
    # An unpacked argument may supply an allowlist.
    positional_options = HarnessAgent(
        # ok: agent-shell-tool-on-host
        capabilities=[HarnessShell(report_directory, *legacy_options, working_dir=report_directory)],
    )
    keyword_options = HarnessAgent(
        # ok: agent-shell-tool-on-host
        capabilities=[HarnessShell(report_directory, working_dir=report_directory, **command_options)],
    )
    return positional_options, keyword_options


# ruleid: agent-shell-tool-on-host
legacy_empty_list = HarnessAgent(capabilities=[HarnessShell(None, [], working_dir='./fixture')])
# ruleid: agent-shell-tool-on-host
legacy_empty_tuple = HarnessAgent(capabilities=[PackageShell(None, (), working_dir='./fixture', default_timeout=10)])
# ok: agent-shell-tool-on-host
legacy_narrow_list = HarnessAgent(capabilities=[HarnessShell(None, ['echo'], working_dir='./fixture')])

reviewed_empty_list = HarnessAgent(
    capabilities=[
        ReviewCommands(mode='read-only', rules=[]),
        # ok: agent-shell-tool-on-host
        HarnessShell(working_dir='./fixture'),
    ],
)
reviewed_empty_tuple = HarnessAgent(
    capabilities=[
        # ok: agent-shell-tool-on-host
        HarnessShell(working_dir='./fixture'),
        ReviewCommands(
            'read-only',
            rules=(
                # Use the mode's blanket command review.
            ),
            ask_commands=[],
        ),
    ],
)
# The explicit allow rule takes precedence over the default mode.
reviewed_with_allow_rule = HarnessAgent(
    capabilities=[
        ReviewCommands(mode='read-only', rules=[PermissionRule('allow', tools=['run_command'])]),
        # ruleid: agent-shell-tool-on-host
        HarnessShell(working_dir='./fixture'),
    ],
)

# ruleid: agent-shell-tool-on-host
tuple_host = HarnessAgent(capabilities=(HarnessShell(working_dir='./fixture'),))
# ruleid: agent-shell-tool-on-host
tuple_empty_allowlist = HarnessAgent(capabilities=(PackageShell(working_dir='./fixture', allowed_commands=[]),))
# ruleid: agent-shell-tool-on-host
tuple_default_permissions = HarnessAgent(capabilities=(ReviewCommands(ask_commands=[]), HarnessShell(working_dir='./fixture')))
# ok: agent-shell-tool-on-host
tuple_narrow_allowlist = HarnessAgent(capabilities=(HarnessShell(working_dir='./fixture', allowed_commands=['echo']),))
# ok: agent-shell-tool-on-host
custom_ask_patterns = HarnessAgent(capabilities=[ReviewCommands('read-only', ask_commands=[]), HarnessShell(working_dir='./fixture')])
# ok: agent-shell-tool-on-host
approved_tuple_shell = HarnessAgent(capabilities=(HarnessShell(working_dir='./fixture'), ReviewCommands(mode='read-only', ask_commands=[])))

detached_permissions = HarnessAgent(
    capabilities=(
        Diagnostics(example_policy=ReviewCommands('read-only', ask_commands=[])),
        # ruleid: agent-shell-tool-on-host
        HarnessShell(working_dir='./fixture'),
    ),
)
tuple_review_override = HarnessAgent(
    capabilities=(
        ReviewCommands('read-only', ask_commands=[], rules=[PermissionRule('allow', tools=['run_command'])]),
        # ruleid: agent-shell-tool-on-host
        HarnessShell(working_dir='./fixture'),
    ),
)
