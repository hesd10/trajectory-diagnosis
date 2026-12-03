"""Repair-local binding to the currently installed official Windows Codex binary."""
from common import *

CLI = pathlib.Path(r'<USER_HOME>\.vscode\extensions\openai.chatgpt-26.1111.21308-win32-x64\bin\windows-x86_64\codex.exe')
CLI_SHA = 'a473edef0d52c4ffa067060ddd48a3d85720a3256cbd0510aab71d406f3af744'

def install():
    assert CLI.is_file() and sha(CLI) == CLI_SHA, 'Official CLI binding changed; stop without fallback'
    import common
    original = common.module
    def load(name, path):
        m = original(name, path)
        if pathlib.Path(path).name == 'subscription_isolated.py':
            m.CODEX = CLI
        return m
    common.module = load
    sys.path.insert(0, str(ROOT / 'p1/code'))
    import s1_subscription_transport
    s1_subscription_transport.CODEX = CLI
    load('allfailures_isolation', B / 'repairs/isolation_resume_20261102/isolation_transport.py').install()
