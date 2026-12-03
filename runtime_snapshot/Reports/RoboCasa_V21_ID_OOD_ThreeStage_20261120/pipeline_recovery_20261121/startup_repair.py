"""Task-only process configuration. No prompt/model/account/ACL changes."""
from pathlib import Path
import hashlib,json,subprocess

HERE=Path(__file__).resolve().parent
H=HERE.parent
SQLITE=H/'engineering/evaluation_recovery_20261121/fresh_state_initialization/sqlite'
CLI=Path(r'<USER_HOME>\.vscode\extensions\openai.chatgpt-26.1111.21308-win32-x64\bin\windows-x86_64\codex.exe')
CLI_SHA='a473edef0d52c4ffa067060ddd48a3d85720a3256cbd0510aab71d406f3af744'
_installed=False

def configured_command(command):
    if not isinstance(command,(list,tuple)) or Path(str(command[0])).name.lower()!='codex.exe':return command
    assert Path(command[0]).resolve()==CLI.resolve(),'Unexpected Codex binary'
    assert hashlib.sha256(CLI.read_bytes()).hexdigest()==CLI_SHA
    assert list(command[-3:])==['app-server','--listen','stdio://'],'Unexpected Codex invocation'
    assert not any(str(a).startswith('sqlite_home=') for a in command),'Existing explicit state override'
    # CLI configuration overrides the global sqlite_home; an environment value
    # alone did not override the user's configured old state location.
    return [*command[:-3],'-c','sqlite_home='+json.dumps(str(SQLITE)),*command[-3:]]

def archive_then_close(original):
    def close(self):
        proc=getattr(self,'proc',None)
        try:
            if proc is not None and proc.poll() is None:
                terminal=getattr(self,'terminal',None)
                terminals=getattr(self,'terminals',{})
                active=getattr(self,'active',None)
                if not terminal and terminals:terminal=list(terminals.values())[-1]
                if terminal and terminal['turn']['status']=='completed' and active==terminal['turn']['id']:
                    tid=terminal['threadId']
                    identities=[json.loads(p.read_text(encoding='utf-8-sig'))['thread']['id'] for p in [self.output/'thread_start.json',self.output/'thread_resume.json'] if p.exists()]
                    if not identities or any(t!=tid for t in identities):raise RuntimeError('Archive identity mismatch')
                    if getattr(self,'tid',tid)!=tid:raise RuntimeError('Archive identity mismatch')
                    result=self.rpc('thread/archive',{'threadId':tid})
                    target=self.output/'CHAT_ARCHIVE.json'
                    with target.open('x',encoding='utf-8') as f:json.dump({'thread_id':tid,'terminal_turn_id':terminal['turn']['id'],'response':result,'purpose':'Archive this completed experiment session; never user conversations'},f)
        except Exception as e:
            # Do not lose a valid diagnosis to UI housekeeping, but stop new
            # work until the archive issue is inspected. Unknown turns are not archived.
            target=H/'PAUSE_VALIDATION_DISPATCH.json'
            if not target.exists():
                with target.open('x',encoding='utf-8') as f:json.dump({'reason':'Experiment chat archive failed','type':type(e).__name__,'error':str(e)},f)
        finally:original(self)
    return close

def install(client_class,reviewer_class):
    global _installed
    if _installed:return
    proof=json.loads((SQLITE.parent/'RESULT.json').read_text())
    assert proof['initialize_response']['result'] and proof['model_requests']==0
    assert Path(proof['sqlite_home']).resolve()==SQLITE.resolve()
    original=subprocess.Popen
    def popen(*args,**kwargs):
        command=args[0] if args else kwargs.get('args')
        replacement=configured_command(command)
        if args:args=(replacement,*args[1:])
        else:kwargs['args']=replacement
        return original(*args,**kwargs)
    subprocess.Popen=popen
    from s1_subscription_transport import OfficialCodex
    original_rpc=OfficialCodex.rpc
    def guarded_rpc(self,method,params,private=False):
        # Existing requests may still receive tools, usage and terminal receipts.
        # A pause prevents new Threads/Turns, including another REFLECT branch
        # inside an already running worker; it never interrupts in-flight work.
        if method in ('thread/start','thread/resume','turn/start') and (H/'PAUSE_VALIDATION_DISPATCH.json').exists():
            raise RuntimeError('Dispatch paused; no new model request sent')
        return original_rpc(self,method,params,private)
    OfficialCodex.rpc=guarded_rpc
    client_class.close=archive_then_close(client_class.close)
    reviewer_class.close=archive_then_close(reviewer_class.close)
    _installed=True
