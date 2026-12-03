"""Deploy new stage2 files only; guarded launch; read-only status."""
from pathlib import Path
import json,hashlib,subprocess,shlex,base64,sys,datetime
S=Path(__file__).resolve().parent;C=S/'collection'
R='<ROBOT_ROOT>'
D=R+'/p2_exploration/v21_id_ood_stage3_20261125'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def remote(code,data=None,timeout=140):
    args=[r'C:\Program Files\OpenSSH\ssh.exe','-o','BatchMode=yes','-o','ConnectTimeout=15','<ROBOT_HOST>']
    if data is None:args+=['python3','-'];payload=code.encode()
    else:args+=['python3 -c '+shlex.quote(code)];payload=json.dumps(data).encode()
    p=subprocess.run(args,input=payload,capture_output=True,timeout=timeout)
    if p.returncode:raise RuntimeError(p.stderr.decode(errors='replace')[-1600:])
    return json.loads(p.stdout)
def record(name,x):
    p=S/'engineering'/(datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+name+'.json')
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,indent=2,ensure_ascii=False)
    return p
def verify():
    for p,prefix in [(C/'COLLECTION_FREEZE.json',''),(C/'capacity/CAPACITY_FREEZE.json','capacity/')]:
        for n,h in json.loads(p.read_text())['files'].items():assert sha(C/(prefix+n))==h
    q=json.loads((C/'INDEPENDENT_COLLECTION_REVIEW.json').read_text())
    assert q['status']=='PASS' and q['collection_freeze_sha256']==sha(C/'COLLECTION_FREEZE.json') and q['capacity_freeze_sha256']==sha(C/'capacity/CAPACITY_FREEZE.json')
def main(mode):
    verify()
    if mode=='deploy':
        names=list(json.loads((C/'COLLECTION_FREEZE.json').read_text())['files'])+['COLLECTION_FREEZE.json','INDEPENDENT_COLLECTION_REVIEW.json','capacity/CAPACITY_FREEZE.json']+['capacity/'+x for x in json.loads((C/'capacity/CAPACITY_FREEZE.json').read_text())['files']]
        data={n:base64.b64encode((C/n).read_bytes()).decode() for n in names}
        code="""import pathlib,sys,json,base64,hashlib,os
D=pathlib.Path(DEST);data=json.load(sys.stdin);os.umask(0o077)
assert D.parent.is_dir() and not D.parent.is_symlink()
D.mkdir(exist_ok=False)
for name,value in data.items():
 p=D/name;assert p.resolve().is_relative_to(D.resolve());p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(base64.b64decode(value,validate=True))
print(json.dumps({'path':str(D),'hashes':{n:hashlib.sha256((D/n).read_bytes()).hexdigest() for n in data}}))
""".replace('DEST',repr(D))
        x=remote(code,data);assert x['hashes']=={n:sha(C/n) for n in names}
    elif mode=='preflight':
        inner="""import sys,json,socket,pathlib
D=pathlib.Path(DEST);sys.path.insert(0,str(D/'capacity'));sys.path.insert(0,str(D))
import resume_capacity as c
freeze,plan=c.verify();c.setup_runtime()
with socket.create_connection(('127.0.0.1',18443),timeout=5) as s:
 s.sendall(b'CONNECT chatgpt.com:443 HTTP/1.1\\r\\nHost: chatgpt.com:443\\r\\n\\r\\n');header=s.recv(512).split(b'\\r\\n')[0].decode()
assert ' 200 ' in header
root=D/'preflight';root.mkdir(exist_ok=True);worker=root/'env_only'
assert not worker.exists(),'Preflight fixture already exists; inspect rather than overwrite'
env=c.c.worker_env(worker,6)
auth=worker/'codex/auth.json'
assert auth.is_symlink() and auth.resolve()==c.c.AUTH.resolve()
print(json.dumps({'authorized':len(c.c.authorized_jobs(plan)),'stage':freeze['stage'],'gpus':freeze['gpus'],'resources':[c.resources(6),c.resources(7)],'proxy':header,'credential_access':'same existing target via symlink; no copied bytes','credential_mode':oct(auth.stat().st_mode&0o777),'runtime_modules_verified':True,'model_calls':0}))
""".replace('DEST',repr(D))
        shell='source scripts/env.sh\nsource scripts/network-relay-env.sh\nexport PYTHONPATH="$PWD/upstream/RPent"\n.venv-robocasa/bin/python -B -'
        code="""import subprocess,json
p=subprocess.run(['bash','-lc',SHELL],cwd=ROOT,input=INNER,capture_output=True,text=True,timeout=110)
print(json.dumps({'exit':p.returncode,'stdout':p.stdout,'stderr':p.stderr[-3000:]}))
""".replace('ROOT',repr(R)).replace('SHELL',repr(shell)).replace('INNER',repr(inner))
        x=remote(code)
    elif mode=='start':
        latest=max((S/'engineering').glob('*_preflight.json'),key=lambda p:p.stat().st_mtime_ns);pre=json.loads(latest.read_text());assert pre['exit']==0
        shell='source scripts/env.sh\nsource scripts/network-relay-env.sh\nexport PYTHONPATH="$PWD/upstream/RPent"\nexec .venv-robocasa/bin/python -B p2_exploration/v21_id_ood_stage3_20261125/capacity/resume_capacity.py'
        code="""import pathlib,subprocess,json,time,os
D=pathlib.Path(DEST);os.umask(0o077)
assert not (D/'CONTROLLER_LAUNCH_01.json').exists()
for n in ['jobs','workers','episodes']:(D/n).mkdir(exist_ok=True)
with (D/'controller_01.log').open('xb') as f:p=subprocess.Popen(['bash','-lc',SHELL],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
x={'pid':p.pid,'time':time.time(),'stage':3,'gpus':[6,7],'log':str(D/'controller_01.log')}
with (D/'CONTROLLER_LAUNCH_01.json').open('x') as f:json.dump(x,f,indent=2)
time.sleep(2);x['early_returncode']=p.poll();print(json.dumps(x))
""".replace('DEST',repr(D)).replace('ROOT',repr(R)).replace('SHELL',repr(shell))
        x=remote(code)
    elif mode=='status':
        code="""import pathlib,json,time
D=pathlib.Path(DEST);x={'time':time.time(),'jobs':[]}
for p in sorted((D/'jobs').glob('*/JOB.json')):
 j=json.loads(p.read_text());t=p.parent/'TERMINAL.json';end=json.loads(t.read_text()) if t.exists() else None
 result=pathlib.Path(j['episode'])/'result.json';v=json.loads(result.read_text()) if result.exists() else None
 x['jobs'].append({'slot':j['slot_id'],'task':j['task'],'seed':j['seed'],'attempt':p.parent.name,'accepted':bool(end and end.get('processes_exited') and end.get('outcome',{}).get('acceptance',{}).get('accepted')),'terminal':end is not None,'success':v.get('success') if v else None,'ready':(pathlib.Path(j['audit'])/'READY.json').exists()})
launches=[json.loads(p.read_text()) for p in D.glob('CONTROLLER_LAUNCH_*.json')];launch=max(launches,key=lambda x:x['time']) if launches else None
x['launch']=launch
try:s=pathlib.Path('/proc',str(launch['pid']),'stat').read_text().rsplit(')',1)[1].split()[0] if launch else None
except FileNotFoundError:s=None
x['controller_live']=s is not None and s not in ['Z','X'];p=D/'HOLD_NEW_DISPATCH';x['hold']=json.loads(p.read_text()) if p.exists() else None
p=pathlib.Path(launch['log']) if launch else D/'controller_01.log';x['log_tail']=p.read_text(errors='replace')[-1600:] if p.exists() else None
print(json.dumps(x))
""".replace('DEST',repr(D))
        x=remote(code)
    else:raise ValueError(mode)
    receipt=record(mode,x)
    if mode=='status':
        good=[j for j in x['jobs'] if j['accepted']]
        print(json.dumps({'receipt':str(receipt),'completed':len(good),'success':sum(j['success'] for j in good),'failures':sum(not j['success'] for j in good),'active':[j for j in x['jobs'] if not j['terminal']],'controller_live':x['controller_live'],'hold':x['hold'],'log_tail':x['log_tail']},ensure_ascii=False))
    else:print(json.dumps({'receipt':str(receipt),'result':x},ensure_ascii=False))
if __name__=='__main__':main(sys.argv[1])
