import pathlib,json,hashlib,datetime,sys,importlib.util
sys.dont_write_bytecode=True
B=pathlib.Path(__file__).resolve().parent;ROOT=B.parents[1]
RUNROOT=ROOT/'p1/runs/robocasa-allfailures-20261110'
def read(p):return json.loads(pathlib.Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def put(p,x):
 p=pathlib.Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def write(p,s):
 p=pathlib.Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:f.write(s)
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def selected():
 assert sha(B/'SELECTION.json')==read(B/'SELECTION.lock.json')['sha256']
 return read(B/'SELECTION.json')['cases']

def lock(out,status,**extra):
 put(out/'RESULT_LOCK.json',{'status':status,'utc':now(),**extra,'files':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}})
def verify_lock(out):
 l=read(out/'RESULT_LOCK.json')
 actual={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='RESULT_LOCK.json'}
 assert actual==l['files'],'Locked tree changed: '+str(out)
 if (out/'execution_status.json').exists():assert read(out/'execution_status.json')['status']==l['status']
 return l
def verify_freeze():
 f=read(B/'GENERATION_FREEZE.json')
 assert sha(B/'GENERATION_FREEZE.json')==read(B/'GENERATION_FREEZE.lock.json')['sha256']
 for p,h in f['files'].items():assert sha(ROOT/p)==h,'Frozen source changed: '+p
