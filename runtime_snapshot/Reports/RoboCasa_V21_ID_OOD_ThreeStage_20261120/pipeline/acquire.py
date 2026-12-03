"""Transfer only frozen execution raw files; byte identity, no inference."""
from config import *
import subprocess,shlex,tarfile,datetime
REMOTE='''import io,json,tarfile,sys,hashlib,pathlib
rows=json.load(sys.stdin)
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|') as t:
 for row in rows:
  p=pathlib.Path(row['origin']);files=[]
  assert p.is_dir() and p.parent.name=='episodes'
  for f in sorted(p.rglob('*')):
   if not f.is_file():continue
   rel=f.relative_to(p).as_posix()
   allowed=rel in ['episode.mp4','states.json','result.json'] or (len(f.relative_to(p).parts)==1 and (f.name.startswith('codex_') or f.name.startswith('transcript_'))) or (f.parent.name in ['agentview.png','wrist.png','navview.png'] and f.suffix=='.png')
   if not allowed:continue
   data=f.read_bytes();files.append({'name':rel,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()});ti=tarfile.TarInfo(row['case_id']+'/'+rel);ti.size=len(data);t.addfile(ti,io.BytesIO(data))
  data=json.dumps({'case_id':row['case_id'],'execution_id':row['execution_id'],'origin':str(p),'files':files}).encode();ti=tarfile.TarInfo(row['case_id']+'/REMOTE_FILES.json');ti.size=len(data);t.addfile(ti,io.BytesIO(data))
'''
def main():
 rows=selection()['cases'];RAW.mkdir(parents=True,exist_ok=True)
 needed=[r for r in rows if not (RAW/r['case_id']/'REMOTE_FILES.json').exists()]
 if needed:
  log=H/'pipeline'/('TRANSFER_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.stderr')
  with log.open('xb') as err:
   proc=subprocess.Popen([r'C:\Program Files\OpenSSH\ssh.exe','-o','BatchMode=yes','-o','ConnectTimeout=20','<ROBOT_HOST>','python3 -c '+shlex.quote(REMOTE)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)
   proc.stdin.write(json.dumps(needed).encode());proc.stdin.close()
   with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
    for m in tar:
     dest=(RAW/m.name).resolve();assert m.isfile() and dest.is_relative_to(RAW.resolve()) and m.name.split('/')[0] in {r['case_id'] for r in needed}
     data=tar.extractfile(m).read();dest.parent.mkdir(parents=True,exist_ok=True)
     if dest.exists():assert dest.read_bytes()==data,'Existing original copy differs'
     else:
      with dest.open('xb') as f:f.write(data)
     if m.name.endswith('/REMOTE_FILES.json'):print('ACQUIRED',m.name.split('/')[0],flush=True)
   assert proc.wait(timeout=30)==0,'Transfer failed, preserve partial copies'
 cases=[]
 for r in rows:
  root=RAW/r['case_id'];idx=read(root/'REMOTE_FILES.json');assert (idx['execution_id'],idx['origin'])==(r['execution_id'],r['origin'])
  for f in idx['files']:assert sha(root/f['name'])==f['sha256'] and (root/f['name']).stat().st_size==f['bytes']
  for n,f in r['source_files'].items():assert sha(root/n)==f['sha256']
  result=read(root/'result.json');assert result['valid'] is True and result['success'] is False
  assert (result['task_name'],result['seed'],result['evaluation_split'],result['environment_split'])==(r['task'],r['seed'],None,'target')
  cache=H/'source_checks'/f"{r['case_id']}.json"
  if cache.exists():check=read(cache);assert check['video_sha256']==r['video_sha256']
  else:
   probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=width,height,avg_frame_rate,nb_read_frames,duration','-of','json',str(root/'episode.mp4')],text=True))['streams'][0]
   num,den=map(int,probe['avg_frame_rate'].split('/'));fps=num/den;assert fps>0
   check={'execution_id':r['execution_id'],'video_sha256':r['video_sha256'],'frame_count':int(probe['nb_read_frames']),'fps':fps,'duration_s':float(probe['duration']),'width':probe['width'],'height':probe['height'],'all_source_bytes_verified':True}
   put(cache,check)
  case={'case_key':r['execution_id'],'cohort':'ID_OOD_STAGE1','identity':f"target/{r['task']}_s{r['seed']}",'origin':r['origin'],'split':None,'task':r['task'],'seed':r['seed'],'video_sha256':r['video_sha256'],'states_sha256':sha(root/'states.json'),'result_sha256':sha(root/'result.json'),'materialized':True,**{k:check[k] for k in ['frame_count','fps','duration_s','width','height']},'files':[dict(f,relative_path=(root/f['name']).relative_to(ROOT).as_posix()) for f in idx['files']]}
  cases.append({**r,'catalog':case,'entry':{'case':{'case_id':r['case_id'],'case_key':r['execution_id'],'cohort':case['cohort'],'identity':case['identity'],'catalog_entry':case}}})
 if not (H/'SELECTION.json').exists():
  put(H/'catalog.json',{'schema':'id-ood-stage1-catalog-v1','selection_sha256':EXPECTED_SELECTION,'cases':[r['catalog'] for r in cases]})
  put(H/'SELECTION.json',{'cases':cases,'audit_cases':[],'frozen_execution_selection_sha256':EXPECTED_SELECTION});put(H/'SELECTION.lock.json',{'sha256':sha(H/'SELECTION.json')})
 else:assert read(H/'SELECTION.json')['cases']==cases
 print('ACQUISITION_VERIFIED',len(cases),flush=True)
if __name__=='__main__':main()
