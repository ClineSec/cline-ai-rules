from pathlib import Path

from ag2.extensions.daytona import DaytonaEnvironment
from ag2.extensions.docker import DockerEnvironment
from ag2.extensions.e2b import E2BEnvironment
from ag2.middleware import ApprovalRequired, approval_required
from ag2.tools import LocalEnvironment as L
from ag2.tools import SandboxCodeTool, SandboxShellTool
from ag2.tools.sandbox import CodeAdapter, LanguageRunner
from agent_framework.tools import DockerShellTool, LocalShellTool, ShellPolicy
from agent_framework_tools import shell as maf_shell
from deepagents import create_deep_agent
from deepagents import create_deep_agent as make_deep_agent
from deepagents.backends import FilesystemBackend, LocalShellBackend, StateBackend
from google.adk import code_executors as adk_executors
from google.adk.agents import Agent
from google.adk.code_executors import BuiltInCodeExecutor, ContainerCodeExecutor, UnsafeLocalCodeExecutor
from google.adk.environment import LocalEnvironment
from google.adk.tools.environment import EnvironmentToolset
from langchain.agents import create_agent
from langchain.agents.middleware import (
    CodexSandboxExecutionPolicy,
    DockerExecutionPolicy,
    HostExecutionPolicy,
    HumanInTheLoopMiddleware,
    ShellToolMiddleware,
)
from langchain.agents.middleware import HumanInTheLoopMiddleware as Review
from langchain.agents.middleware import shell_tool as lc_shell

from .audit import audit_log
from .remote import RemoteEnvironment

# ---------------------------------------------------------------- google-adk

ops = Agent(
    name="ops",
    model="m",
    # ruleid: agent-shell-tool-on-host
    tools=[EnvironmentToolset(environment=LocalEnvironment(working_dir=Path("/srv/repo")))],
)

env = LocalEnvironment(working_dir=Path("/srv/repo"))
# ruleid: agent-shell-tool-on-host
toolset = EnvironmentToolset(environment=env)

WORKSPACE = LocalEnvironment(env_vars={"PAGER": "cat"})


def build_ops_agent():
    return Agent(
        name="ops2",
        model="m",
        # ruleid: agent-shell-tool-on-host
        tools=[EnvironmentToolset(environment=WORKSPACE, max_output_chars=4000)],
    )


class RepoAgent:
    def __init__(self, root):
        self._env = LocalEnvironment(working_dir=root)
        # ruleid: agent-shell-tool-on-host
        self.toolset = EnvironmentToolset(environment=self._env)


# ruleid: agent-shell-tool-on-host
coder = Agent(name="coder", model="m", code_executor=UnsafeLocalCodeExecutor())
# ruleid: agent-shell-tool-on-host
coder_mod = Agent(name="coder_mod", model="m", code_executor=adk_executors.UnsafeLocalCodeExecutor())

# ok: agent-shell-tool-on-host
coder2 = Agent(name="coder2", model="m", code_executor=BuiltInCodeExecutor())
# ok: agent-shell-tool-on-host
coder3 = Agent(name="coder3", model="m", code_executor=ContainerCodeExecutor(image="python:3.12-slim"))
# ok: agent-shell-tool-on-host
remote_tools = EnvironmentToolset(environment=RemoteEnvironment(host="sandbox.example.com"))

# The app runs its own fixed command on the local environment; the model never gets it.
local_env = LocalEnvironment(working_dir=Path("/srv/repo"))
# ok: agent-shell-tool-on-host
status = local_env.execute("git status --short")

# ------------------------------------------------------------- langchain 1.5

# ruleid: agent-shell-tool-on-host
a = create_agent("m", middleware=[ShellToolMiddleware(workspace_root="/srv/repo")])
# ruleid: agent-shell-tool-on-host
a2 = create_agent("m", middleware=[ShellToolMiddleware()])
# ruleid: agent-shell-tool-on-host
b = create_agent("m", middleware=[ShellToolMiddleware(execution_policy=HostExecutionPolicy())])
# ruleid: agent-shell-tool-on-host
b2 = create_agent("m", middleware=[ShellToolMiddleware("/srv/repo", execution_policy=None)])
# ruleid: agent-shell-tool-on-host
b3 = create_agent("m", middleware=[lc_shell.ShellToolMiddleware(workspace_root="/srv/repo")])

host_policy = HostExecutionPolicy(command_timeout=60)
# ruleid: agent-shell-tool-on-host
b4 = create_agent("m", middleware=[ShellToolMiddleware(execution_policy=host_policy)])

# ok: agent-shell-tool-on-host
c = create_agent("m", middleware=[ShellToolMiddleware(execution_policy=DockerExecutionPolicy())])
# ok: agent-shell-tool-on-host
d = create_agent("m", middleware=[ShellToolMiddleware(execution_policy=CodexSandboxExecutionPolicy())])

docker_policy = DockerExecutionPolicy(image="python:3.12-slim")
# ok: agent-shell-tool-on-host
d2 = create_agent("m", middleware=[ShellToolMiddleware(execution_policy=docker_policy)])

# Every shell command waits for a person.
e = create_agent(
    "m",
    middleware=[
        # ok: agent-shell-tool-on-host
        ShellToolMiddleware(workspace_root="/srv/repo"),
        HumanInTheLoopMiddleware(interrupt_on={"shell": True}),
    ],
)
e2 = create_agent(
    "m",
    middleware=[
        HumanInTheLoopMiddleware({"shell": {"allowed_decisions": ["approve", "reject"]}}),
        # ok: agent-shell-tool-on-host
        ShellToolMiddleware(workspace_root="/srv/repo"),
    ],
)
e3 = create_agent(
    "m",
    middleware=[
        # ok: agent-shell-tool-on-host
        ShellToolMiddleware(workspace_root="/srv/repo", tool_name="bash"),
        HumanInTheLoopMiddleware(interrupt_on={"read_file": False, "bash": True}),
    ],
)

# Approval covers another tool, is switched off, or names the wrong tool.
f = create_agent(
    "m",
    middleware=[
        # ruleid: agent-shell-tool-on-host
        ShellToolMiddleware(workspace_root="/srv/repo"),
        HumanInTheLoopMiddleware(interrupt_on={"send_email": True}),
    ],
)
f2 = create_agent(
    "m",
    middleware=[
        # ruleid: agent-shell-tool-on-host
        ShellToolMiddleware(workspace_root="/srv/repo"),
        HumanInTheLoopMiddleware(interrupt_on={"shell": False}),
    ],
)
f3 = create_agent(
    "m",
    middleware=[
        # ruleid: agent-shell-tool-on-host
        ShellToolMiddleware(workspace_root="/srv/repo", tool_name="bash"),
        HumanInTheLoopMiddleware(interrupt_on={"shell": True}),
    ],
)

# The middleware is built first and approved in the same agent's middleware list.
# ok: agent-shell-tool-on-host
shell_mw = ShellToolMiddleware(workspace_root="/srv/repo")
e4 = create_agent("m", middleware=[shell_mw, HumanInTheLoopMiddleware(interrupt_on={"shell": True})])


def build_reviewed_agent():
    # ok: agent-shell-tool-on-host
    bash_mw = ShellToolMiddleware(workspace_root="/srv/repo", tool_name="bash")
    return create_agent("m", middleware=[Review({"bash": {"allowed_decisions": ["approve", "reject"]}}), bash_mw])


def build_reviewed_agent2():
    review = HumanInTheLoopMiddleware(interrupt_on={"shell": True})
    # ok: agent-shell-tool-on-host
    shell = ShellToolMiddleware(workspace_root="/srv/repo")
    return create_agent("m", middleware=[shell, review])


# ok: agent-shell-tool-on-host
shell_mw5 = ShellToolMiddleware(workspace_root="/srv/repo", tool_name="bash")
review5 = Review({"bash": True})
e6 = create_agent("m", middleware=[review5, shell_mw5])

# Approval through an aliased import.
# ok: agent-shell-tool-on-host
e5 = create_agent("m", middleware=[ShellToolMiddleware(), Review(interrupt_on={"shell": True})])

# Built first, but the approval covers another tool.
# ruleid: agent-shell-tool-on-host
shell_mw2 = ShellToolMiddleware(workspace_root="/srv/repo")
f4 = create_agent("m", middleware=[shell_mw2, HumanInTheLoopMiddleware(interrupt_on={"send_email": True})])
# ruleid: agent-shell-tool-on-host
shell_mw6 = ShellToolMiddleware(workspace_root="/srv/repo")
review6 = HumanInTheLoopMiddleware(interrupt_on={"shell": False})
f5 = create_agent("m", middleware=[shell_mw6, review6])

# --------------------------------------------------------- deepagents 0.7

# ruleid: agent-shell-tool-on-host
backend = LocalShellBackend(root_dir="/srv/repo", inherit_env=True)
research = create_deep_agent(model="m", backend=backend)

# ruleid: agent-shell-tool-on-host
g = create_deep_agent(model="m", backend=LocalShellBackend(root_dir="/srv/repo"))
# ruleid: agent-shell-tool-on-host
g2 = create_deep_agent(model="m", backend=LocalShellBackend(root_dir="/srv/repo"), interrupt_on={"write_file": True})
# ruleid: agent-shell-tool-on-host
g3 = create_deep_agent(model="m", backend=LocalShellBackend(root_dir="/srv/repo"), interrupt_on={"execute": False})

# ok: agent-shell-tool-on-host
h = create_deep_agent(model="m", backend=LocalShellBackend(root_dir="/srv/repo"), interrupt_on={"execute": True})
# ok: agent-shell-tool-on-host
h2 = create_deep_agent(model="m", interrupt_on={"execute": {"allowed_decisions": ["approve"]}}, backend=LocalShellBackend())

# ok: agent-shell-tool-on-host
reviewed = LocalShellBackend(root_dir="/srv/repo")
h3 = create_deep_agent(model="m", backend=reviewed, interrupt_on={"execute": True, "write_file": True})

# ok: agent-shell-tool-on-host
h_alias = make_deep_agent(model="m", backend=LocalShellBackend(root_dir="/srv/repo"), interrupt_on={"execute": True})

# ok: agent-shell-tool-on-host
h4 = create_deep_agent(model="m", backend=StateBackend())
# ok: agent-shell-tool-on-host
h5 = create_deep_agent(model="m", backend=FilesystemBackend(root_dir="/srv/repo", virtual_mode=True))

# --------------------------------------------------------------- ag2 1.4

# ruleid: agent-shell-tool-on-host
sh = SandboxShellTool()
# ruleid: agent-shell-tool-on-host
sh_named = SandboxShellTool(name="bash", description="Run a command in {workdir}")
# ruleid: agent-shell-tool-on-host
sh2 = SandboxShellTool(L("/tmp/proj"))
# ruleid: agent-shell-tool-on-host
sh3 = SandboxShellTool(environment=L("/tmp/proj"), blocked=["rm", "curl"])
# ruleid: agent-shell-tool-on-host
sh4 = SandboxShellTool(None, readonly=False)
# ruleid: agent-shell-tool-on-host
sh5 = SandboxShellTool(L(), allowed=None)

proj = L("/tmp/proj", env_vars={"PAGER": "cat"})
# ruleid: agent-shell-tool-on-host
sh6 = SandboxShellTool(proj)

# allowed= / readonly=True restrict the tool on ag2 1.1.1 and later.
# ok: agent-shell-tool-on-host
ok1 = SandboxShellTool(L("/tmp/proj"), allowed=["git", "ls"])
# ok: agent-shell-tool-on-host
ok2 = SandboxShellTool(readonly=True)
# ok: agent-shell-tool-on-host
ok_narrow = SandboxShellTool(L("/tmp/proj"), allowed=["python -m pytest", "ls"])
# ok: agent-shell-tool-on-host
ok_none = SandboxShellTool(L(), allowed=[])

# A shell or interpreter on the allowlist runs anything (`bash -c ...`); allowed= overrides readonly.
# ruleid: agent-shell-tool-on-host
sh_interp = SandboxShellTool(L("/tmp/proj"), allowed=["git", "bash"])
# ruleid: agent-shell-tool-on-host
sh_interp2 = SandboxShellTool(readonly=True, allowed=["python3"])
# ruleid: agent-shell-tool-on-host
sh_interp3 = SandboxShellTool(allowed=["ls", "env"])
# ok: agent-shell-tool-on-host
ok_docker_bash = SandboxShellTool(DockerEnvironment(image="python:3.12-slim"), allowed=["bash"])

# ok: agent-shell-tool-on-host
ok3 = SandboxShellTool(DockerEnvironment(image="python:3.12-slim"))
# ok: agent-shell-tool-on-host
ok4 = SandboxShellTool(environment=DaytonaEnvironment())
# ok: agent-shell-tool-on-host
ok5 = SandboxShellTool(E2BEnvironment())

# Every call waits for a person (AG2 tool middleware).
# ok: agent-shell-tool-on-host
ok6 = SandboxShellTool(L("/tmp/proj"), middleware=[ApprovalRequired(allow_always=False)])
# ok: agent-shell-tool-on-host
ok7 = SandboxCodeTool(L(), middleware=(approval_required(timeout=300),))
# ruleid: agent-shell-tool-on-host
sh7 = SandboxShellTool(L("/tmp/proj"), middleware=[audit_log])

# ruleid: agent-shell-tool-on-host
code = SandboxCodeTool(L())
# ruleid: agent-shell-tool-on-host
code1 = SandboxCodeTool(environment=L("/tmp/proj"), languages=("python",))
# ruleid: agent-shell-tool-on-host
code2 = SandboxCodeTool(proj)
code3 = SandboxCodeTool(
    # ruleid: agent-shell-tool-on-host
    CodeAdapter(
        L(),
        languages=("typescript",),
        runners={"typescript": LanguageRunner(file_extension="ts", file_runner_argv=("tsx",))},
    )
)

code_reviewed = SandboxCodeTool(
    # ok: agent-shell-tool-on-host
    CodeAdapter(L(), languages=("python",)),
    middleware=[ApprovalRequired()],
)

# ok: agent-shell-tool-on-host
code4 = SandboxCodeTool(DockerEnvironment(image="python:3.12-slim"))
# ok: agent-shell-tool-on-host
code5 = SandboxCodeTool(CodeAdapter(DockerEnvironment(image="node:22-slim"), languages=("typescript",)))

# ----------------------------------------- Microsoft Agent Framework 1.26

# ruleid: agent-shell-tool-on-host
shell = LocalShellTool(mode="stateless", approval_mode="never_require", acknowledge_unsafe=True)

NO_REVIEW = "never_require"
# ruleid: agent-shell-tool-on-host
shell_b = maf_shell.LocalShellTool(acknowledge_unsafe=True, workdir="/srv/repo", approval_mode=NO_REVIEW)

# ok: agent-shell-tool-on-host
shell2 = LocalShellTool(mode="stateless")
# ok: agent-shell-tool-on-host
shell3 = LocalShellTool(approval_mode="always_require", policy=ShellPolicy(allowlist=[r"^git "]))
# ok: agent-shell-tool-on-host
shell4 = DockerShellTool(approval_mode="never_require", acknowledge_unsafe=True)
# Raises ValueError at construction: never_require needs acknowledge_unsafe=True.
# ok: agent-shell-tool-on-host
shell5 = LocalShellTool(approval_mode="never_require")
# ok: agent-shell-tool-on-host
shell6 = LocalShellTool(approval_mode="never_require", acknowledge_unsafe=False)
