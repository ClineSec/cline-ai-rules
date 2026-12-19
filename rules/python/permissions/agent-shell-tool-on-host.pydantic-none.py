from pydantic_ai import Agent
from pydantic_ai_harness import Shell
from test_support import Registration

# ok: agent-shell-tool-on-host
catalog = Registration(working_dir='./catalog', agent=Agent(capabilities=(Shell(working_dir=None),)))
