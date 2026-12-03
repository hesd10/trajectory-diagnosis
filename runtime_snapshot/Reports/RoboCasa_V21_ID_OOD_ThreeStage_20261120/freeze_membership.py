"""After collection, lock every valid failure and preselect repeats/audit pages."""
import hashlib,json,pathlib,subprocess,random,datetime
H=pathlib.Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def put(p,x):
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def choose(rows,n,seed,stratified):
 rng=random.Random(seed);chosen=[];used=set()
 for group in ['ID','OOD']:
  pool=sorted([r for r in rows if r['group']==group],key=lambda r:r['execution_id']);rng.shuffle(pool);local=[]
  if stratified:
   for st in ['atomic','composite_seen','composite_unseen']:
    r=next((r for r in pool if r['stratum']==st and r['task'] not in used),None)
    if r:local.append(r);used.add(r['task'])
  for unique in [True,False]:
   for r in pool:
    if len(local)>=n:break
    if r in local or unique and r['task'] in used:continue
    local.append(r);used.add(r['task'])
  chosen+=local
 return [r['case_id'] for r in chosen]
def main():
 if (H/'FINAL_SELECTION.lock.json').exists():
  assert sha(H/'FINAL_SELECTION.json')==read(H/'FINAL_SELECTION.lock.json')['sha256'];print('REUSED_LOCKED_MEMBERSHIP');return
 code=r'''import pathlib,json,hashlib
D=pathlib.Path('<ROBOT_ROOT>/p2_exploration/v21_id_ood_stage1_20261120')
plan=json.loads((D/'DESIGN_FREEZE.json').read_text());out=[]
allowed={j['slot_id'] for j in plan['slots'] if j['stage']==1}
recovery_file=D/'recovery_20261120/RECOVERY_FREEZE.json'
if recovery_file.exists():
 recovery=json.loads(recovery_file.read_text())
 assert recovery['stage']==1 and recovery['retry_slots']==['S004','S005'] and recovery['max_new_attempts_per_retry_slot']==1
 allowed.update(s+'_a02' for s in recovery['retry_slots'])
assert all(p.is_dir() and p.name in allowed for p in (D/'jobs').iterdir()),'Unexpected attempt or unauthorized stage'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
for j in plan['slots']:
 if j['stage']!=1:continue
 units=[D/'jobs'/j['slot_id']]
 retry=D/'jobs'/(j['slot_id']+'_a02')
 if retry.exists():
  recovery=json.loads((D/'recovery_20261120/RECOVERY_FREEZE.json').read_text())
  assert j['slot_id'] in recovery['retry_slots']
  assert sha(units[0]/'TERMINAL.json')==recovery['original_failures'][j['slot_id']]['original_terminal_sha256']
  units.append(retry)
 accepted=[];attempt_records=[]
 for unit in units:
  t=unit/'TERMINAL.json'
  if not t.exists():raise RuntimeError('Collection incomplete/unknown: '+unit.name)
  end=json.loads(t.read_text());job=json.loads((unit/'JOB.json').read_text())
  assert end['processes_exited'] and all(job[k]==j[k] for k in ['slot_id','stage','task','seed','group','stratum'])
  good=end['outcome'].get('acceptance',{}).get('accepted') is True
  attempt_records.append({'attempt':unit.name,'terminal_sha256':sha(t),'accepted':good})
  if good:accepted.append((unit,t,end,job))
  else:
   invalid=json.loads((pathlib.Path(job['episode'])/'result.json').read_text())
   assert (invalid['task_name'],invalid['seed'],invalid['environment_split'])==(j['task'],j['seed'],'target')
   assert invalid['valid'] is False and invalid['termination_reason']=='infrastructure_error'
 assert len(accepted)==1,'Exactly one first valid terminal required: '+j['slot_id']
 p,t,end,job=accepted[0]
 assert all(job[k]==j[k] for k in ['slot_id','stage','task','seed','group','stratum'])
 ep=pathlib.Path(job['episode']);result=json.loads((ep/'result.json').read_text())
 assert result['valid'] is True and type(result['success']) is bool
 assert (result['task_name'],result['seed'],result['environment_split'])==(j['task'],j['seed'],'target')
 files={n:{'sha256':sha(ep/n),'bytes':(ep/n).stat().st_size} for n in ['episode.mp4','states.json','result.json']}
 summary=pathlib.Path(end['outcome']['acceptance']['derived_summary'])
 out.append({'slot':j,'job':job,'attempt_records':attempt_records,'result':result,'terminal_sha256':sha(t),'files':files,'derived_summary':json.loads(summary.read_text()),'derived_summary_sha256':sha(summary)})
assert not any((D/'jobs'/j['slot_id']).exists() for j in plan['slots'] if j['stage']!=1)
print(json.dumps(out))
'''
 r=subprocess.run([r'C:\Program Files\OpenSSH\ssh.exe','-o','BatchMode=yes','<ROBOT_HOST>','python3','-'],input=code.encode(),capture_output=True,timeout=600)
 if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-1000:])
 raw=json.loads(r.stdout);assert len(raw)==96
 put(H/'COLLECTION96_IDENTITY.json',raw)
 cases=[];allrows=[]
 for v in raw:
  j=v['job'];identity={'task':j['task'],'environment_split':'target','seed':j['seed'],'run_group':'v21-id-ood-stage1-20261120','origin':j['episode'],'video_sha256':v['files']['episode.mp4']['sha256']}
  row={**identity,'execution_id':digest(identity),'stage':1,'group':j['group'],'stratum':j['stratum'],'slot_id':j['slot_id'],'case_id':'C'+j['slot_id'][1:],'attempt':pathlib.Path(j['episode']).name,'success':v['result']['success'],'source_files':v['files'],'terminal_sha256':v['terminal_sha256']}
  allrows.append(row)
  if not row['success']:cases.append(row)
 plan=read(H/'collection_v2/DESIGN_FREEZE.json')
 selection={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'stage':1,'cases':cases,'all_collection_slots':allrows,'rule':plan['selection'],'collection_identity_sha256':sha(H/'COLLECTION96_IDENTITY.json'),'repeat_review_case_ids':choose(cases,3,2026112002,True),'human_audit_case_ids':choose(cases,4,2026112003,False),'shortfall_policy':'Keep actual eligible counts, do not collect replacements or draw from the other group','stage2_and_stage3':'NOT_DISPATCHED'}
 put(H/'FINAL_SELECTION.json',selection);put(H/'FINAL_SELECTION.lock.json',{'sha256':sha(H/'FINAL_SELECTION.json')})
 print(json.dumps({'collected':96,'failures':len(cases),'tasks':len({x['task'] for x in cases}),'repeat':selection['repeat_review_case_ids'],'human_audit':selection['human_audit_case_ids']}))
if __name__=='__main__':main()
