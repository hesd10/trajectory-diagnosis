"""Explicit installed official CLI and original isolation, no credential handling."""
from common import *
CLI=pathlib.Path(r'<USER_HOME>\.vscode\extensions\openai.chatgpt-26.1021.22027-win32-x64\bin\windows-x86_64\codex.exe')
CLI_SHA='4fd2f057bad603bf53dc202457ffd0c3591de62e867a8b01e73816e3fbce5a73'
def install():
 assert CLI.is_file() and sha(CLI)==CLI_SHA,'Official CLI binding changed; no fallback'
 import common
 original=common.module
 def load(name,path):
  m=original(name,path)
  if pathlib.Path(path).name=='subscription_isolated.py':m.CODEX=CLI
  return m
 common.module=load
 sys.path.insert(0,str(ROOT/'p1/code'))
 import s1_subscription_transport
 s1_subscription_transport.CODEX=CLI
 load('allfailures_isolation',B/'repairs/isolation_resume_20261102/isolation_transport.py').install()
