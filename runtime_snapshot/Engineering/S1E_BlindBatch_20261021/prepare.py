"""Read-only source preparation. Never reads private annotations or calls a model."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
ENG=Path(__file__).parent
REPORT=ROOT/'Reports/S1E_BlindBatch_20261021'
SOURCE=ROOT/'Reports/S1E_SelectionV2_Workbench_20261021'
SUPPLEMENT=ROOT/'Evidence/S1E_BlindBatch_20261021'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def put(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    if not isinstance(data,bytes):data=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    if p.exists():
        if p.read_bytes()!=data:raise ValueError('Refuse overwrite: '+str(p))
    else:
        with p.open('xb') as f:f.write(data)
def rel(p):return p.relative_to(ROOT).as_posix()

def fetch_stream(c):
    receipt=SUPPLEMENT/c['id']/'SOURCE.json'
    if receipt.exists():
        r=read(receipt)
        if sha(ROOT/r['relative_path'])!=r['sha256']:raise ValueError('Supplement changed')
        return r
    # Only the exact accepted episode directory; no robot, replay, or remote writes.
    code="""import json,hashlib,base64
from pathlib import Path
p=Path(ORIGIN)
fs=list(p.glob('*.stream.jsonl'))
assert len(fs)==1, [str(f) for f in fs]
f=fs[0];s=f.stat();b=f.read_bytes();t=f.stat()
assert (s.st_size,s.st_mtime_ns)==(t.st_size,t.st_mtime_ns)
print(json.dumps({'name':f.name,'origin':str(f),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'mtime_ns':t.st_mtime_ns,'data':base64.b64encode(b).decode()}))
""".replace('ORIGIN',repr(c['origin']))
    encoded=base64.b64encode(code.encode()).decode()
    cmd="python3 -c \"import base64;exec(base64.b64decode('"+encoded+"'))\""
    p=subprocess.run([r'C:\Windows\System32\OpenSSH\ssh.exe','<ROBOT_HOST>',cmd],capture_output=True,timeout=180)
    if p.returncode:raise RuntimeError(p.stderr.decode(errors='replace'))
    r=json.loads(p.stdout);data=base64.b64decode(r.pop('data'),validate=True)
    if hashlib.sha256(data).hexdigest()!=r['sha256'] or len(data)!=r['bytes']:raise ValueError('Transfer hash')
    dest=SUPPLEMENT/c['id']/r['name'];put(dest,data)
    r['relative_path']=rel(dest);put(receipt,r)
    return r

def main():
    REPORT.mkdir(parents=True,exist_ok=True)
    media=read(SOURCE/'S1E_24_CASE_MEDIA_MANIFEST.json')
    expected=read(SOURCE/'PACKAGE_MANIFEST.json')['files']
    for name in ['S1E_24_CASE_MEDIA_MANIFEST.json','SELECTION_V2.json']:
        if sha(SOURCE/name)!=next(x['sha256'] for x in expected if x['path']==name):raise ValueError('Source lock changed')
    selected=read(SOURCE/'SELECTION_V2.json')['cases']
    assert {c['candidate_id'] for c in media['cases']}=={c['candidate_id'] for c in selected}
    catalog=read(ROOT/'p1/configs/s1a/catalog.json')
    catmap={c['case_key']:c for c in catalog['cases']}
    cases=[];entries=[];supplements=[]
    for c in media['cases']:
        original=catmap[c['case_key']]
        for key in ['identity','cohort','origin','video_sha256','task','seed','split','duration_s']:
            assert original[key]==c[key],key
        e={k:v for k,v in original.items() if k not in ['files','materialized']}
        e['files']=[{'name':f['name'],'relative_path':f['local_path'],'sha256':f['sha256'],'bytes':f['bytes']} for f in c['files']]
        if not any(f['name'].endswith('.stream.jsonl') for f in e['files']):
            r=fetch_stream(c);supplements.append(r)
            e['files'].append({k:r[k] for k in ['name','relative_path','sha256','bytes']})
        for f in e['files']:
            assert sha(ROOT/f['relative_path'])==f['sha256']
        e['materialized']=True;entries.append(e)
        row=next(x for x in selected if x['case_key']==c['case_key'])
        cases.append({k:c[k] for k in ['candidate_id','id','case_key','identity','cohort','split','task','seed','origin','video_sha256','duration_s','task_language']}|
                     {'development_group':row['development_group'],'catalog_entry':e})
        print('Prepared',c['candidate_id'],len(e['files']),'source files',flush=True)
    put(ENG/'catalog.json',{'schema':'p1-s1-catalog-v1','cases':entries})
    put(REPORT/'SUPPLEMENT_SOURCE_MANIFEST.json',supplements)
    # Preserve the exact prior fixed-evidence prompt literal, rather than paraphrasing it.
    tree=ast.parse((ROOT/'Engineering/S1D_TaskGrounded_20261020/run_d.py').read_text(encoding='utf-8'))
    fixed=next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixed' for t in n.targets))
    put(ENG/'D_FIXED_OVERRIDE.md',fixed.encode('utf-8'))
    files=list((ROOT/'p1/code/s1_diagnostics').glob('*.py'))+list((ROOT/'p1/code/s1_diagnostics').glob('*.md'))
    files += [ROOT/p for p in ['p1/code/s1_subscription_transport.py','p1/code/s1_p1_helpers.py',
        'Engineering/S1C_CrossTask_20261020/run_cross.py','Engineering/S1C_VideoRSI_20261020/run_c.py',
        'Engineering/S1D_TaskGrounded_20261020/run_d.py','Engineering/S1D_TaskGrounded_20261020/captioning_delta.md']]
    versions={rel(p):sha(p) for p in files}
    for p in files:put(ENG/'source_snapshot'/rel(p),p.read_bytes())
    # Exact requested transport config extracted without constructing OfficialCodex.
    tree=ast.parse((ROOT/'p1/code/s1_subscription_transport.py').read_text(encoding='utf-8'))
    cfg=next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='cfg' for t in n.targets))
    loop=next(n for n in ast.walk(tree) if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='feature')
    for f in ast.literal_eval(loop.iter):cfg['features.'+f]=False
    put(ENG/'transport_config.json',cfg)
    jobs=[]
    # D depends on A images: only valid topological orders, balanced B placement.
    for i,c in enumerate(sorted(cases,key=lambda c:hashlib.sha256(('S1E-v2|'+c['case_key']).encode()).hexdigest())):
        for v in [('A','B','D'),('B','A','D'),('A','D','B')][i%3]:
            jobs.append({'job_id':c['candidate_id']+'__'+v,'candidate_id':c['candidate_id'],'variant':v,
                         'depends_on':c['candidate_id']+'__A' if v=='D' else None})
    put(ENG/'prepared_inputs.json',{'cases':cases,'jobs':jobs,'source_versions':versions,'catalog_sha256':sha(ENG/'catalog.json'),
        'source_manifest':{'path':rel(SOURCE/'S1E_24_CASE_MEDIA_MANIFEST.json'),'sha256':sha(SOURCE/'S1E_24_CASE_MEDIA_MANIFEST.json')},
        'selection':{'path':rel(SOURCE/'SELECTION_V2.json'),'sha256':sha(SOURCE/'SELECTION_V2.json')},
        'transport_config_sha256':sha(ENG/'transport_config.json')})

if __name__=='__main__':main()
