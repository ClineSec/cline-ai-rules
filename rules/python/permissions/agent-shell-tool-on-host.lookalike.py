# Same class names, imported from the team's own packages: none of them is an agent framework's
# host shell tool.
from internal.agents.middleware import HostExecutionPolicy, ShellToolMiddleware
from internal.backends import LocalShellBackend
from internal.executors import UnsafeLocalCodeExecutor
from internal.sandbox import LocalEnvironment, SandboxCodeTool, SandboxShellTool
from internal.shell import LocalShellTool
from internal.toolsets import EnvironmentToolset

# ok: agent-shell-tool-on-host
toolset = EnvironmentToolset(environment=LocalEnvironment(working_dir="/srv/repo"))
# ok: agent-shell-tool-on-host
executor = UnsafeLocalCodeExecutor()
# ok: agent-shell-tool-on-host
middleware = ShellToolMiddleware(execution_policy=HostExecutionPolicy())
# ok: agent-shell-tool-on-host
backend = LocalShellBackend(root_dir="/srv/repo")
# ok: agent-shell-tool-on-host
shell = SandboxShellTool(LocalEnvironment())
# ok: agent-shell-tool-on-host
code = SandboxCodeTool(LocalEnvironment())
# ok: agent-shell-tool-on-host
local_shell = LocalShellTool(approval_mode="never_require", acknowledge_unsafe=True)
