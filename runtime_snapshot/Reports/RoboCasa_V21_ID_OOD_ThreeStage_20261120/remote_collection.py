"""Exclusive deployment / validated start / read-only status for stage 1."""
import base64,hashlib,json,pathlib,shlex,subprocess,sys,datetime
H=pathlib.Path(__file__).resolve().parent;C=H/'collection_v2'
R='<ROBOT_ROOT>'
D=R+'/p2_exploration/v21_id_ood_stage1_20261120'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def remote(code,payload=None):
 args=[r'C:\Program Files\OpenSSH\ssh.exe','-o','BatchMode=yes','-o','ConnectTimeout=15','<ROBOT_HOST>']
 if payload is None:args+=['python3','-'];data=code.encode()
 else:args+=['python3 -c '+shlex.quote(code)];data=json.dumps(payload).encode()
 r=subprocess.run(args,input=data,capture_output=True,timeout=100)
 if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-2000:])
 return json.loads(r.stdout)
def main():
 mode=sys.argv[1];lock=json.loads((C/'COLLECTION_FREEZE.json').read_text())
 if mode=='deploy':
  files={n:(C/n).read_bytes() for n in list(lock['files'])+['COLLECTION_FREEZE.json']}
  for n,d in lock['files'].items():assert hashlib.sha256(files[n]).hexdigest()==d
  code='''import pathlib,json,base64,sys,os,hashlib
p=pathlib.Path(DEST);data=json.load(sys.stdin);assert p.parent.is_dir() and not p.parent.is_symlink()
os.umask(0o077);p.mkdir(exist_ok=False)
for name,value in data.items():
 assert pathlib.Path(name).name==name
 with (p/name).open('xb') as f:f.write(base64.b64decode(value,validate=True))
print(json.dumps({'path':str(p),'hashes':{n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in data}}))
'''.replace('DEST',repr(D))
  result=remote(code,{n:base64.b64encode(v).decode() for n,v in files.items()})
  assert result['hashes']=={n:hashlib.sha256(v).hexdigest() for n,v in files.items()}
 elif mode=='preflight':
  inner=r'''import sys,json,socket
from pathlib import Path
D=Path(DEST)
sys.path.insert(0,str(D));import collection_runner as c
plan=c.check_freeze()
with socket.create_connection(('127.0.0.1',18443),timeout=5) as s:
 s.sendall(b'CONNECT chatgpt.com:443 HTTP/1.1\r\nHost: chatgpt.com:443\r\n\r\n');header=s.recv(512).split(b'\r\n')[0].decode()
assert ' 200 ' in header
print(json.dumps({'registered':len(plan['slots']),'authorized':len(c.authorized_jobs(plan)),'resources':[c.resources(6),c.resources(7)],'proxy':header,'model_calls':0}))
'''.replace('DEST',repr(D))
  shell='source scripts/env.sh\nsource scripts/network-relay-env.sh\nPYTHONPATH="$PWD/upstream/RPent" .venv-robocasa/bin/python -B -'
  code='''import pathlib,subprocess,json
R=pathlib.Path(ROOT)
p=subprocess.run(['bash','-lc',SHELL],cwd=R,input=INNER,capture_output=True,text=True,timeout=80)
print(json.dumps({'exit':p.returncode,'stdout':p.stdout,'stderr':p.stderr[-3000:]}))
'''.replace('ROOT',repr(R)).replace('SHELL',repr(shell)).replace('INNER',repr(inner))
  result=remote(code)
 elif mode=='start':
  review=json.loads((H/'engineering/INDEPENDENT_COLLECTION_REVIEW.json').read_text())
  assert review.get('status')=='PASS_AFTER_REPAIR','Independent scoped review not complete'
  assert review['reviewed_version']['collection_v2\\COLLECTION_FREEZE.json']==sha(C/'COLLECTION_FREEZE.json')
  prepath=max((H/'engineering').glob('PREFLIGHT*.json'),key=lambda p:p.stat().st_mtime_ns)
  pre=json.loads(prepath.read_text());assert pre['exit']==0
  shell='source scripts/env.sh\nsource scripts/network-relay-env.sh\nexport PYTHONPATH="$PWD/upstream/RPent"\nexec .venv-robocasa/bin/python -B p2_exploration/v21_id_ood_stage1_20261120/collection_runner.py'
  code='''import pathlib,subprocess,json,time
R=pathlib.Path(ROOT);D=pathlib.Path(DEST);receipt=D/'CONTROLLER_LAUNCH_01.json'
assert not receipt.exists(),'Existing launch: inspect instead'
with (D/'controller_01.log').open('xb') as out:
 p=subprocess.Popen(['bash','-lc',SHELL],cwd=R,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
 data={'pid':p.pid,'time':time.time(),'log':str(D/'controller_01.log'),'stage':1,'gpu':[6,7]}
 with receipt.open('x') as f:json.dump(data,f,indent=2)
time.sleep(2);data['early_returncode']=p.poll();print(json.dumps(data))
'''.replace('ROOT',repr(R)).replace('DEST',repr(D)).replace('SHELL',repr(shell))
  result=remote(code)
 elif mode=='status':
  code='''import pathlib,json,time
D=pathlib.Path(DEST);out={'time':time.time(),'jobs':[]}
for p in sorted((D/'jobs').glob('*/JOB.json')):
 j=json.loads(p.read_text());t=p.parent/'TERMINAL.json';a=pathlib.Path(j['audit']);r=pathlib.Path(j['episode'])/'result.json'
 out['jobs'].append({'slot':j['slot_id'],'attempt':p.parent.name,'task':j['task'],'seed':j['seed'],'stage':j['stage'],'ready':(a/'READY.json').exists(),'terminal':json.loads(t.read_text()) if t.exists() else None,'result':json.loads(r.read_text()) if r.exists() else None})
launches=[json.loads(p.read_text()) for p in D.glob('CONTROLLER_LAUNCH_*.json')];out['launch']=max(launches,key=lambda x:x['time']) if launches else None
pid=out['launch']['pid'] if out['launch'] else None
stat=pathlib.Path('/proc',str(pid),'stat') if pid else None
try: state=stat.read_text().rsplit(')',1)[1].split()[0] if stat else None
except FileNotFoundError: state=None
out['controller_process_state']=state
out['controller_live']=state is not None and state not in ('Z','X')
log=pathlib.Path(out['launch']['log']) if out['launch'] else D/'controller_01.log'
out['log_tail']=log.read_text(errors='replace')[-2000:] if log.exists() else None
print(json.dumps(out))
'''.replace('DEST',repr(D))
  result=remote(code)
 else:raise ValueError(mode)
 name=mode.upper() if mode!='status' else 'STATUS_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
 target=H/'engineering'/f'{name}.json'
 if target.exists():target=H/'engineering'/f'{name}_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
 with target.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
 if mode=='status':
  jobs=result['jobs'];valid=[j for j in jobs if j['terminal'] and j['terminal'].get('outcome',{}).get('acceptance',{}).get('accepted')]
  assert len({j['slot'] for j in valid})==len(valid),'More than one accepted attempt per slot'
  print(json.dumps({'receipt':str(target),'controller_live':result['controller_live'],'pid':result['launch']['pid'] if result['launch'] else None,'completed':len(valid),'success':sum(j['result']['success'] for j in valid),'valid_failure':sum(not j['result']['success'] for j in valid),'active':[{'slot':j['slot'],'task':j['task'],'seed':j['seed'],'ready':j['ready']} for j in jobs if not j['terminal']],'unresolved_failed_slots':sorted({j['slot'] for j in jobs if j['terminal'] and j not in valid}-{j['slot'] for j in valid}),'historical_failed_attempts':[j.get('attempt',j['slot']) for j in jobs if j['terminal'] and j not in valid],'log_tail':result['log_tail']},ensure_ascii=False))
 else:print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
