"""Bind the installed official CLI without editing any frozen transport file."""
import pathlib
import sys
import subprocess
import runpy

HERE=pathlib.Path(__file__).resolve().parent
B=HERE.parent
sys.path.insert(0,str(B))
sys.path.insert(0,str(HERE))
import common

CLI=pathlib.Path(r'<USER_HOME>\.vscode\extensions\openai.chatgpt-26.1021.22027-win32-x64\bin\windows-x86_64\codex.exe')
CLI_SHA='4fd2f057bad603bf53dc202457ffd0c3591de62e867a8b01e73816e3fbce5a73'


def install_cli_binding(common_module):
    assert CLI.is_file() and common.sha(CLI)==CLI_SHA, 'Official CLI binding changed'
    original=common_module.module
    def module(name,path):
        result=original(name,path)
        if pathlib.Path(path).name=='subscription_isolated.py':
            result.CODEX=CLI
        return result
    common_module.module=module
    sys.path.insert(0,str(common.ROOT/'p1/code'))
    import s1_subscription_transport
    s1_subscription_transport.CODEX=CLI


def verify_start_failure(old):
    assert common.verify_lock(old)['status']=='INCOMPLETE'
    p=old/'call_04_verify'
    assert common.read(p/'OUTCOME.json')['error']['type']=='FileNotFoundError'
    assert (p/'app_server.jsonl').read_bytes()==b''
    assert (p/'app_server.stderr.txt').read_bytes()==b''
    for pattern in ('DISPATCH*','thread_start*','turn_input*','PROCESS.json','PROCESS_EXIT.json','TERMINAL*'):
        assert not list(p.glob(pattern)), 'Unexpected dispatch/process record'


def main():
    install_cli_binding(common)
    if len(sys.argv)>1 and sys.argv[1]=='key':
        key=common.ROOT/'Reports/RoboCasa_KeyProcess_Q25_Q48_20261104/batch.py'
        sys.argv=[str(key),sys.argv[2]]
        # Key batch owns its separate common module and module loader.
        sys.path.insert(0,str(key.parent))
        del sys.modules['common']
        import common as key_common
        install_cli_binding(key_common)
        adapter=HERE/'key_batch_recovery_20261105.py'
        runpy.run_path(str(adapter),run_name='__main__')
        return
    import resume_q44_disk_20261105 as recovery
    previous=recovery.NEW
    verify_start_failure(previous)
    recovery.RECOVERY_ROOT=common.RUNROOT/'q44_cli_recovery_20261105'
    recovery.NEW=recovery.RECOVERY_ROOT/'reflect/Q44/attempt_01'
    # Continue using this explicit CLI binding in the later key-process child.
    original_run=subprocess.run
    key=common.ROOT/'Reports/RoboCasa_KeyProcess_Q25_Q48_20261104/batch.py'
    def child_run(args,**kwargs):
        if isinstance(args,list) and len(args)==5 and pathlib.Path(args[3])==key:
            args=[args[0],'-B','-u',str(pathlib.Path(__file__).resolve()),'key',args[4]]
        return original_run(args,**kwargs)
    subprocess.run=child_run
    recovery.main()


if __name__=='__main__':
    main()
