"""Acquire original evidence read-only, preserve exact bytes and terminal identity."""
from inventory import *
import tarfile,copy,traceback
RAW=ROOT/'Evidence/RoboCasa_AllFailures_20261110'
REMOTE="""import io,json,tarfile,sys,hashlib,pathlib
rows=json.load(sys.stdin)
t=tarfile.open(fileobj=sys.stdout.buffer,mode='w|')
for row in rows:
 p=pathlib.Path(row['origin']);files=[]
 for f in sorted(p.rglob('*')):
  if not f.is_file():continue
  rel=f.relative_to(p).as_posix()
  allowed=rel in ['episode.mp4','states.json','result.json'] or (len(f.relative_to(p).parts)==1 and (f.name.startswith('codex_') or f.name.startswith('transcript_'))) or (f.parent.name in ['agentview.png','wrist.png','navview.png'] and f.suffix=='.png')
  if not allowed:continue
  data=f.read_bytes();files.append({'name':rel,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()});ti=tarfile.TarInfo(row['case_id']+'/'+rel);ti.size=len(data);t.addfile(ti,io.BytesIO(data))
 data=json.dumps({'case_id':row['case_id'],'origin':str(p),'files':files}).encode();ti=tarfile.TarInfo(row['case_id']+'/REMOTE_FILES.json');ti.size=len(data);t.addfile(ti,io.BytesIO(data))
t.close()
"""
def main():
 assert sha(B/'FULL_MANIFEST.json')==read(B/'FULL_MANIFEST.lock.json')['sha256']
 rows=[r for r in read(B/'FULL_MANIFEST.json')['cases'] if r['action']=='CURRENT_PROTOCOL_GENERATION'];RAW.mkdir(exist_ok=True)
 needed=[r for r in rows if not (RAW/r['case_id']/'REMOTE_FILES.json').exists()]
 if needed:
  log=B/('TRANSFER_'+datetime.datetime.now().strftime('%H%M%S')+'.stderr')
  with log.open('xb') as err:
   proc=subprocess.Popen([r'C:\Program Files\OpenSSH\ssh.exe','-o','BatchMode=yes','-o','ConnectTimeout=20','<ROBOT_HOST>','python3 -c '+shlex.quote(REMOTE)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)
   proc.stdin.write(json.dumps(needed).encode());proc.stdin.close()
   with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
    for m in tar:
     p=(RAW/m.name).resolve();assert m.isfile() and p.is_relative_to(RAW.resolve()) and m.name.split('/')[0] in {r['case_id'] for r in needed}
     data=tar.extractfile(m).read();p.parent.mkdir(parents=True,exist_ok=True)
     if p.exists():assert p.read_bytes()==data,'Existing original copy differs: '+str(p)
     else:p.write_bytes(data)
     if m.name.endswith('/REMOTE_FILES.json'):print('ACQUIRED',m.name.split('/')[0],flush=True)
   assert proc.wait(timeout=30)==0,'Transfer failed; preserved partial files, retry is read-only'
 cat={r['case_key']:r for r in read(ROOT/'p1/configs/s1a/catalog.json')['cases']};cases=[];checks=[]
 for row in rows:
  cid=row['case_id'];p=RAW/cid;idx=read(p/'REMOTE_FILES.json');c=copy.deepcopy(cat[row['execution_id']]);assert idx['origin']==c['origin']
  for f in idx['files']:assert (p/f['name']).stat().st_size==f['bytes'] and sha(p/f['name'])==f['sha256'],(cid,f['name'])
  for f,k in [('episode.mp4','video_sha256'),('states.json','states_sha256'),('result.json','result_sha256')]:assert sha(p/f)==c[k]
  d=read(p/'result.json');assert not d['success'] and (d['task_name'],d['seed'],d['evaluation_split'])==(c['task'],c['seed'],c['split'])
  assert read(p/'states.json')['steps'] and any(f['name'].endswith('.stream.jsonl') for f in idx['files'])
  status=B/'source_checks'/f'{cid}.json'
  if not status.exists():
   cp=subprocess.run(['ffmpeg','-v','error','-i',str(p/'episode.mp4'),'-f','null','-'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=180)
   put(status,{'case_id':cid,'execution_id':c['case_key'],'source_hashes_match':True,'failure_verified':True,'full_decode':'PASS' if cp.returncode==0 and not cp.stderr else 'FAILED','decode_error':cp.stderr.decode(errors='replace'),'files':len(idx['files'])})
  checks.append(read(status));c['materialized']=True;c['files']=[dict(f,relative_path=(p/f['name']).relative_to(ROOT).as_posix()) for f in idx['files']]
  cases.append({'case_id':cid,'execution_id':c['case_key'],'task':c['task'],'split':c['split'],'seed':c['seed'],'catalog':c,'entry':{'case':{'case_id':cid,'case_key':c['case_key'],'cohort':c['cohort'],'identity':c['identity'],'catalog_entry':c}}})
  print('SOURCE_CHECK',cid,checks[-1]['full_decode'],flush=True)
 put(B/'catalog.json',{'schema':'p1-s1-catalog-v1','cases':[r['catalog'] for r in cases]})
 put(B/'SELECTION.json',{'cases':cases,'audit_cases':[],'selection_basis':'All original B0 failed executions not in compatible Q01-Q48; fixed before generation; no outcome-based substitution.','full_manifest_sha256':sha(B/'FULL_MANIFEST.json')})
 put(B/'SELECTION.lock.json',{'sha256':sha(B/'SELECTION.json')});put(B/'PREFLIGHT.json',{'cases':checks,'model_calls':0,'remote_writes':False})
 print('ACQUISITION_COMPLETE',len(cases),flush=True)
if __name__=='__main__':main()
