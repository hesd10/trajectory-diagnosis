"""Two-case analytical protocol revision. Reuses the validated isolated reviewer.
No diagnosis generation, no robot interface, no formal-24 dispatch code path.
"""
import sys,pathlib,json,hashlib,random,shutil,datetime,os,traceback
sys.dont_write_bytecode=True
B=pathlib.Path(__file__).resolve().parent;ROOT=B.parents[1]
FORMAL=ROOT/'Reports/RoboCasa_AllFailures_20261110'
sys.path.insert(0,str(FORMAL))
from common import read,sha,put,write,now,lock,verify_lock,module
import review,materials,baseline_contract as parser
from evaluate import LoopCheckedEvidence
OLD=ROOT/'Reports/RoboCasa_QuantAblation_20261030'
SUPP=ROOT/'Reports/RoboCasa_QuantAblation_20261031_ScopedFix'
OLD_RUN=ROOT/'p1/runs/robocasa-quant-ablation-20261030'
RUN=ROOT/'p1/runs/robocasa-keyprocess-dev-20261102'
FREEZE=B/'FREEZE_V3.json'
CASES=('E06','E10');LABELS={f'R{i:02d}' for i in range(1,7)}
STATES={'FULL','PARTIAL','MISSING','ERROR','UNRESOLVED'}
def js(x):return json.dumps(x,ensure_ascii=False,indent=2)
def rows():return {r['case_id']:r for r in read(OLD/'SELECTION.json')['cases'] if r['case_id'] in CASES}
def origin(row,kind):return ROOT/row['reflect_reuse']['path'] if kind=='reflect' else OLD_RUN/kind/row['case_id']/'attempt_01'
def video(row):
 v=next(f for f in row['catalog']['files'] if f['name']=='episode.mp4')
 return {'source':str(ROOT/v['relative_path']),'sha256':v['sha256']}
def source_check():
 assert sha(OLD/'SELECTION.json')==read(OLD/'SELECTION.lock.json')['sha256']
 result={}
 for cid,row in rows().items():
  base=OLD/'base_inputs'/cid;bl=read(base/'INPUT_LOCK.json')
  assert bl['execution_id']==row['execution_id'] and sha(base/'INPUT_LOCK.json')==row['base_lock_sha256']
  for rel,h in bl['files'].items():assert sha(base/rel)==h,rel
  v=video(row);assert sha(v['source'])==v['sha256']==row['video_sha256']
  paths=[OLD/'SELECTION.json',base/'INPUT_LOCK.json',base/'bundle.json',pathlib.Path(v['source']),OLD/'references'/f'{cid}.json',SUPP/'references'/f'{cid}_supplement.json']
  for kind in ['direct','reflect','fixed','active']:
   p=origin(row,kind);l=read(p/'RESULT_LOCK.json');assert l.get('status')=='COMPLETE'
   if kind=='reflect':
    assert sha(p/'RESULT_LOCK.json')==row['reflect_reuse']['lock_sha256']
    c=read(p/'CLAIM.json');assert c['case']==cid and c['input_lock_sha256']==sha(base/'INPUT_LOCK.json')
   else:
    assert read(p/'INPUT_RECEIPT.json')['base_input_lock']==sha(base/'INPUT_LOCK.json')
    assert read(p/'CLAIM.json')['selection_sha256']==sha(OLD/'SELECTION.json')
   # Verify the immutable recorded tree. Extra later derived files are not used.
   for rel,h in l['files'].items():assert sha(p/rel)==h,str(p/rel)
   paths.append(p/'RESULT_LOCK.json')
  result[cid]={'execution_id':row['execution_id'],'task':row['task'],'seed':row['seed'],'video':v,'source_hashes':{str(p.relative_to(ROOT)):sha(p) for p in paths},'historical_base_selection_sha256':bl['selection_sha256'],'current_augmented_selection_sha256':sha(OLD/'SELECTION.json')}
 return result
def raw_input(cid,phase):
 src=OLD/'base_inputs'/cid;bl=read(src/'INPUT_LOCK.json')
 actual={str(p.relative_to(src)) for p in src.rglob('*') if p.is_file() and p.name!='INPUT_LOCK.json'}
 assert actual==set(bl['files']) and not any(p.is_symlink() for p in src.rglob('*')),'Unexpected or missing base material'
 for rel,h in bl['files'].items():assert sha(src/rel)==h,'Base material changed: '+rel
 dest=B/'inputs'/phase/cid;dest.mkdir(parents=True);bundle=read(src/'bundle.json')
 for rel,h in bl['files'].items():
  if pathlib.Path(rel).parts[0]=='images':
   q=dest/rel;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src/rel,q)
   assert sha(q)==h,'Copied image differs from frozen source'
 records=[{k:v for k,v in r.items() if k in ['id','historical_evidence_id','kind','visibility','locator','payload','image']} for r in bundle['records']]
 put(dest/'evidence_records.json',records)
 put(dest/'TASK.json',{k:v for k,v in bundle.items() if k!='records'})
 return dest
def seal(dest):
 h={p.relative_to(dest).as_posix():sha(p) for p in dest.rglob('*') if p.is_file()}
 put(B/'hashes'/f'{dest.parent.name}_{dest.name}.json',h);return h
def check(dest):
 h=read(B/'hashes'/f'{dest.parent.name}_{dest.name}.json')
 assert all(not p.is_symlink() for p in dest.rglob('*'))
 assert h=={p.relative_to(dest).as_posix():sha(p) for p in dest.rglob('*') if p.is_file()}
 return h
def prepare_reference(cid):
 dest=B/'inputs/reference'/cid
 if dest.exists():check(dest);return dest
 dest=raw_input(cid,'reference')
 old={'main_candidates':read(OLD/'references'/f'{cid}.json'),'supplement_candidates':read(SUPP/'references'/f'{cid}_supplement.json')}
 put(dest/'OLD_CANDIDATES.json',old)
 write(dest/'README.md','# One execution: original evidence and revisable AI candidates\nNo diagnostic reports or scores. Use raw image pixels, records and existing video. Old candidates may be mistaken.\n')
 write(dest/'INITIAL.txt',js(read(dest/'TASK.json'))+'\nOLD CANDIDATES\n'+js(old)+'\nORIGINAL RECORDS\n'+js(read(dest/'evidence_records.json')))
 seal(dest);return dest
def extract(row):
 # Existing lossless extraction; only original artifact locations are redirected.
 previous=materials.outcome
 def checked_origin(r,k):
  p=origin(r,k);l=read(p/'RESULT_LOCK.json');assert l['status']=='COMPLETE'
  for rel,h in l['files'].items():assert sha(p/rel)==h,'Original locked artifact changed: '+str(p/rel)
  return p
 materials.outcome=checked_origin
 try:return materials.extract(row)
 finally:materials.outcome=previous
def add_delivered(dest,row):
 records=read(dest/'evidence_records.json');byid={r['id']:r for r in records};bundle=read(OLD/'base_inputs'/row['case_id']/'bundle.json')
 for kind in ['fixed','active']:
  p=origin(row,kind)
  for eid,e in read(p/'POST_L4.json')['delivered_evidence'].items():
   if eid in byid:continue
   r={'id':eid,'kind':e['kind'],'visibility':e['visibility'],'locator':e['locator']}
   candidates=[p/'journal/delivered_images'/(e['payload_sha256']+'.png'),p/'delivered_images'/(e['payload_sha256']+'.png')]
   image=next((q for q in candidates if q.exists()),None)
   if image:
    assert sha(image)==e['payload_sha256'];rel='images/'+image.name
    if not (dest/rel).exists():shutil.copy2(image,dest/rel)
    r['image']=rel
   else:
    eq=next((b for b in bundle['records'] if b['original_payload_sha256']==e['payload_sha256']),None)
    if eq and 'payload' in eq:r['payload']=eq['payload']
    else:r['payload_note']='Delivery index only; resolve original native locator, not evidence of physical truth.'
   records.append(r);byid[eid]=r
 (dest/'evidence_records.json').write_text(js(records),encoding='utf-8')
def prepare_score(cid):
 dest=B/'inputs/score'/cid
 if dest.exists():check(dest);return dest
 rp=B/'references'/f'{cid}.json';assert sha(rp)==read(rp.with_suffix('.lock.json'))['sha256']
 row=rows()[cid];parts,side,sources=extract(row);dest=raw_input(cid,'score');add_delivered(dest,row)
 rng=random.Random(2026110201+int(cid[1:]));names=materials.METHODS.copy();rng.shuffle(names)
 mapping={f'R{i+1:02d}':v for i,v in enumerate(names)};keys=list(parts);rng.shuffle(keys)
 fm={k:f'D{rng.randrange(100000,999999)}.txt' for k in keys};assert len(set(fm.values()))==len(fm)
 redactions={};reconstruct={}
 for k in keys:
  clean,red=materials.neutralize(parts[k]);assert materials.restore(clean,red)==parts[k]
  write(dest/fm[k],clean);redactions[k]=red
  reconstruct[k]={'original_text_sha256':hashlib.sha256(parts[k].encode()).hexdigest(),'neutral_sha256':sha(dest/fm[k]),'sources':{str(pathlib.Path(p).relative_to(ROOT)):sha(p) for p in sources[k]}}
  if k in side:
   s=js(side[k]);cleanmeta,red=materials.neutralize(s);assert materials.restore(cleanmeta,red)==s
   write(dest/(fm[k]+'.metadata.json'),cleanmeta);redactions[k+'_metadata']=red
 ranges={}
 for label,name in mapping.items():
  if name in ['direct','reflect']:ks=[name]
  else:
   kind,version=name.split('_');ks=[kind+'_prefix']+([kind+'_delta'] if version=='post' else [])
  ranges[label]={'ordered_sources':[fm[k] for k in ks],'optional_metadata':[fm[k]+'.metadata.json' for k in ks if k in side],'effective_rule':'Only included explicitly linked revisions change earlier assertions. No borrowing from other outputs.'}
 put(dest/'OUTPUT_RANGES.json',ranges);put(dest/'REFERENCE.json',read(rp))
 put(B/'private'/f'{cid}_mapping.json',{'labels':mapping,'files':fm,'redactions':redactions,'reconstruction':reconstruct})
 order=list(ranges);rng.shuffle(order)
 write(dest/'README.md','# Six anonymous effective outputs\nRead all substantive text supplied once below; shared prefix and increments are not independent full reports. Read optional original ledgers/indices when needed. Reading order: '+', '.join(order)+'.\n')
 write(dest/'INITIAL.txt',js(read(dest/'TASK.json'))+'\nLOCKED REFERENCE\n'+js(read(rp))+'\nOUTPUT_RANGES\n'+js(ranges)+'\n\n'+'\n\n'.join('SOURCE '+fm[k]+'\n'+(dest/fm[k]).read_text(encoding='utf-8') for k in keys))
 seal(dest);return dest
def validate_reference(d,cid):
 old=read(B/'inputs/reference'/cid/'OLD_CANDIDATES.json')
 oldids={x['id'] for x in old['main_candidates']['facts']+old['supplement_candidates']['supplement_facts']}
 assert d['case_id']==cid and d['status']=='AI_REFERENCE_NOT_HUMAN_GOLD'
 events=d['events'];assert events
 ids=[e['event_id'] for e in events];assert ids==[f'K{i:02d}' for i in range(1,len(ids)+1)]
 for e in events:
  assert e['dimension'] in {'MAIN','LOCAL','BOUNDARY'} and e['assessability'] in {'CONFIRMED','UNRESOLVED'}
  for k in ['core_event','necessary_components','importance','evidence','time_scope']:assert e[k]
  assert isinstance(e['auxiliary_evidence'],list) and set(e['old_ids'])<=oldids
 m=d['old_mapping'];assert len(m)==len(oldids) and {x['old_id'] for x in m}==oldids
 for x in m:
  assert x['action'] in {'RETAIN','SIMPLIFY','MERGE','SPLIT','EXCLUDE'} and x['reason']
  assert set(x['new_ids'])<=set(ids)
  assert bool(x['new_ids'])==(x['action']!='EXCLUDE')
  assert set(x['new_ids'])=={e['event_id'] for e in events if x['old_id'] in e['old_ids']}
 assert d['viewed_evidence'] and isinstance(d['limitations'],list) and isinstance(d['protocol_issues'],list)
def validate_score(d,cid,ref,ranges):
 assert d['case_id']==cid and d['status']=='PROVISIONAL_AI'
 ev={x['event_id']:x for x in ref['events']};expected={(l,i) for l in LABELS for i in ev}
 actual=[(x['label'],x['event_id']) for x in d['scores']]
 assert len(actual)==len(set(actual)) and set(actual)==expected
 for x in d['scores']:
  assert x['status'] in STATES and x['reason'] and isinstance(x['report_locations'],list) and isinstance(x['report_excerpt'],str) and isinstance(x['evidence'],list)
  assert (x['status']=='UNRESOLVED')==(ev[x['event_id']]['assessability']=='UNRESOLVED') or d['protocol_issues']
  if x['status'] in {'FULL','PARTIAL','ERROR'}:assert x['report_locations'] and x['report_excerpt']
 errors=d['critical_errors'];assert len({x['error_id'] for x in errors})==len(errors)
 for e in errors:
  assert e['label'] in LABELS and e['kind'] in {'CONTRADICTED','UNSUPPORTED_DEFINITE','UNRESOLVED'}
  for k in ['assertion','report_locations','impact','evidence','reason']:assert e[k]
  assert set(e['related_event_ids'])<=set(ev)
 pairs={(a,b) for a,r in ranges.items() for b,s in ranges.items() if len(r['ordered_sources'])==1 and len(s['ordered_sources'])==2 and r['ordered_sources'][0]==s['ordered_sources'][0]}
 assert pairs=={(r['before_label'],r['after_label']) for r in d['revisions']}
 assert len({json.dumps(r,sort_keys=True) for r in d['revisions']})==len(d['revisions']),'Duplicate revision record'
 for r in d['revisions']:
  assert r['type'] in {'ERROR_CORRECTED','OMISSION_FILLED','NEW_ERROR','NO_MATERIAL_CHANGE','UNRESOLVED'}
  assert r['trigger'] in {'self_initiated','prescribed_verification','external_feedback','unknown'} and r['reason']
  for k in ['earlier_statement_location','later_evidence','revision_location']:assert isinstance(r[k],str)
  assert set(r['related_event_ids'])<=set(ev) and set(r['related_error_ids'])<={e['error_id'] for e in errors}
 assert all(d['content_checks'].get(k) is True for k in ['all_six_complete_outputs_read','auxiliary_only_omissions_not_penalized','same_components_for_all_labels'])
 assert d['viewed_evidence'] and isinstance(d['limitations'],list) and isinstance(d['protocol_issues'],list)
def freeze():
 manifest=source_check()
 if (B/'SOURCE_MANIFEST.json').exists():assert read(B/'SOURCE_MANIFEST.json')==manifest
 else:put(B/'SOURCE_MANIFEST.json',manifest)
 for cid in CASES:prepare_reference(cid)
 files=[B/'workflow.py',B/'PROTOCOL.md',B/'REFERENCE_PROMPT.txt',B/'SCORE_PROMPT.txt',B/'SOURCE_MANIFEST.json']
 files += [FORMAL/p for p in ['review.py','evaluate.py','materials.py','common.py','baseline_contract.py','ISOLATION_POLICY.json','repairs/isolation_resume_20261102/isolation_transport.py','repairs/isolation_resume_20261102/subscription_isolated.py']]
 put(FREEZE,{'utc':now(),'supersedes_offline_prelaunch_freeze':sha(B/'FREEZE_V2.json') if (B/'FREEZE_V2.json').exists() else None,'cases':list(CASES),'contexts':{'reference':2,'score':2},'model':'gpt-6-astra','effort':'xhigh','token_policy':'ACCOUNTING_ONLY','files':{str(p.relative_to(ROOT)):sha(p) for p in files}})
 print('OFFLINE_PREPARED',flush=True)
def verify_freeze():
 for p,h in read(FREEZE)['files'].items():assert sha(ROOT/p)==h,p
 for row in read(B/'SOURCE_MANIFEST.json').values():
  for p,h in row['source_hashes'].items():assert sha(ROOT/p)==h,'Historical source changed: '+p
def verify_reuse(out,cid,phase,h,prompt):
 assert verify_lock(out)['status']=='COMPLETE','Existing noncomplete request: reconcile, never automatically redispatch'
 claim=read(out/'CLAIM.json')
 assert claim['case_id']==cid and claim['phase']==phase and claim['freeze_sha256']==sha(FREEZE),'Attempt binding mismatch'
 assert read(out/'INPUT_HASHES.json')==h and (out/'PROMPT.txt').read_text(encoding='utf-8')==prompt,'Attempt input mismatch'
 assert read(out/'EXECUTION.json')['complete'] is True and read(out/'OUTCOME.json')['status']=='completed'
def verify_target(target,out):
 l=read(target.with_suffix('.lock.json'))
 assert l['sha256']==sha(target) and l['source_lock_sha256']==sha(out/'RESULT_LOCK.json') and l['raw_sha256']==sha(out/'RAW_REVIEW.md'),'Parsed target/source binding mismatch'
def run_stage(cid,phase):
 assert cid in CASES and phase in {'reference','score'};verify_freeze()
 dest=prepare_reference(cid) if phase=='reference' else prepare_score(cid);h=check(dest)
 out=RUN/phase/cid/'attempt_01';target=B/('references' if phase=='reference' else 'scores')/f'{cid}.json'
 prompt=(B/('REFERENCE_PROMPT.txt' if phase=='reference' else 'SCORE_PROMPT.txt')).read_text(encoding='utf-8')
 if out.exists():verify_reuse(out,cid,phase,h,prompt)
 else:
  out.mkdir(parents=True);put(out/'CLAIM.json',{'case_id':cid,'phase':phase,'utc':now(),'freeze_sha256':sha(FREEZE)});put(out/'INPUT_HASHES.json',h)
  write(out/'PROMPT.txt',prompt)
  adapter=LoopCheckedEvidence(dest,out,video(rows()[cid]),h);client=None;complete=False;error=None
  print('DISPATCH',phase,cid,now(),flush=True)
  try:
   client=review.Reviewer.__new__(review.Reviewer);client.__init__(out,dest,adapter.handle)
   tid=client.new_thread(prompt);complete=client.run_review(tid)
  except Exception as e:error={'type':type(e).__name__,'message':str(e)}
  finally:
   if client:client.close()
   if (out/'RESULT_LOCK.json').exists():(out/'RESULT_LOCK.json').rename(out/'REVIEWER_RESULT_LOCK.json')
   put(out/'EXECUTION.json',{'complete':complete,'error':error});lock(out,'COMPLETE' if complete else 'INCOMPLETE')
  if not complete:raise RuntimeError('Request not complete; original terminal and usage preserved: '+str(error))
 if not target.exists():
  d=parser.parse((out/'RAW_REVIEW.md').read_text(encoding='utf-8'))
  if phase=='reference':validate_reference(d,cid)
  else:validate_score(d,cid,read(dest/'REFERENCE.json'),read(dest/'OUTPUT_RANGES.json'))
  assert (out/'IMAGE_ACCESS.jsonl').exists(),'Visual evidence not actually delivered'
  put(target,d);put(target.with_suffix('.lock.json'),{'sha256':sha(target),'raw_sha256':sha(out/'RAW_REVIEW.md'),'source_lock_sha256':sha(out/'RESULT_LOCK.json'),'utc':now(),'status':d['status'],'schema_check_only_not_semantic_acceptance':True})
 else:verify_target(target,out)
 if read(target)['protocol_issues']:raise RuntimeError('Substantive protocol issues recorded; stop without iterative re-scoring')
 print('LOCKED',phase,cid,now(),flush=True)
 return target
def execute():
 RUN.mkdir(parents=True,exist_ok=True)
 with review.exclusive(RUN/'controller.lock'):
  module('keyprocess_isolation',FORMAL/'repairs/isolation_resume_20261102/isolation_transport.py').install()
  put(RUN/'CONTROLLER_START.json',{'pid':os.getpid(),'utc':now(),'cases':list(CASES),'calls':'reference then score per case; four fresh contexts'})
  try:
   for cid in CASES:run_stage(cid,'reference')
   for cid in CASES:run_stage(cid,'score')
   put(B/'ANONYMOUS_COMPLETION.json',{'utc':now(),'files':{str(p.relative_to(B)):sha(p) for p in sorted((B/'scores').glob('*'))},'unblinding_permitted':True})
   put(RUN/'CONTROLLER_EXIT.json',{'utc':now(),'status':'COMPLETE','no_further_dispatch':True})
  except Exception as e:
   put(RUN/'CONTROLLER_EXIT.json',{'utc':now(),'status':'STOPPED','error':str(e),'traceback':traceback.format_exc(),'no_further_dispatch':True});raise
if __name__=='__main__':
 if sys.argv[1]=='prepare':freeze()
 elif sys.argv[1]=='execute':execute()
 else:raise ValueError('prepare or execute only')
