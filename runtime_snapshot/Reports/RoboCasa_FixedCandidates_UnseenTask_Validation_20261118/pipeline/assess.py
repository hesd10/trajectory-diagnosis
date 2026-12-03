"""Independent reference and four-way/repeat assessment using frozen reviewer tools."""
from runtime import *
import random,copy,time,traceback
import baseline_contract as V

SIX=ROOT/'Reports/RoboCasa_V21Fixed_SixWay_20261118'
DEV=ROOT/'Reports/RoboCasa_KeyProcess_Development_20261102'
PARSER=ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110/stage_runner.py'
ns=dict(globals());ns['B']=H
function_from(PARSER,'unique_object',ns);parse=function_from(PARSER,'parse',ns)
validate_reference=function_from(DEV/'workflow.py','validate_reference',ns)
clean=function_from(SIX/'score_v2.py','clean',ns)
# Mechanical cardinality adaptation only; the old case-specific Q135 clause
# cannot apply to the new N01-N24 namespace and is removed from the compiled copy.
node=next(n for n in ast.parse((SIX/'score_v2.py').read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='validate')
source=ast.unparse(node).replace('range(1, 7)','range(1, 5)').replace('all_six_complete_outputs_read','all_four_complete_outputs_read')
exec(compile(source,str(CODE/'fourway_validator_bound.py'),'exec'),ns)
validate_score=ns['validate']

def js(x):return json.dumps(x,ensure_ascii=False,indent=2)

def target_path(cid,phase):return H/({'reference':'references','score':'scores','repeat':'repeat_scores'}[phase])/f'{cid}.json'

def check_target(cid,phase):
 p=target_path(cid,phase)
 if not p.exists():return False
 l=read(p.with_suffix('.lock.json'));out=ROOT/l['source_path']
 assert sha(p)==l['sha256'] and sha(out/'RESULT_LOCK.json')==l['source_lock_sha256']
 assert verify_lock(out)['status']=='COMPLETE' and sha(out/'RAW_REVIEW.md')==l['raw_sha256']
 assert read(out/'CLAIM.json')['freeze_sha256']==sha(CODE/'FREEZE.json')
 dest=H/'inputs'/phase/cid;assert read(out/'CLAIM.json')['input_hashes']==materials.check(dest)
 d=read(p)
 if phase=='reference':validate_reference(d,cid)
 else:verify_mapping(cid,phase);validate_score(d,cid,read(dest/'REFERENCE.json'))
 return True

def verify_mapping(cid,phase):
 p=H/'private'/f'{cid}_{phase}_mapping.json';l=read(p.with_suffix('.lock.json'));d=read(p)
 assert l['sha256']==sha(p) and l['freeze_sha256']==sha(CODE/'FREEZE.json')
 assert l['input_hashes_sha256']==sha(H/'hashes'/f'{phase}_{cid}.json')
 assert set(d['labels'])=={'R01','R02','R03','R04'} and set(d['labels'].values())==set(METHODS)
 return d

def generation_path(cid,method):
 index=read(H/'generation_index'/f'{cid}_{method}.json');p=ROOT/index['path']
 assert p.resolve().is_relative_to((RUN/method/cid).resolve())
 assert sha(p/'RESULT_LOCK.json')==index['lock_sha256'] and verify_lock(p)['status']=='COMPLETE'
 return p

def prepare(cid,phase):
 row=rows()[cid];dest=H/'inputs'/phase/cid
 if dest.exists():
  materials.check(dest)
  if phase!='reference':verify_mapping(cid,phase)
  return dest
 if phase=='reference':
  dest=materials.raw_input(row,phase)
  put(dest/'OLD_CANDIDATES.json',{'main_candidates':{'facts':[]},'supplement_candidates':{'supplement_facts':[]}})
  write(dest/'README.md','# One original execution\nNo diagnosis, score or prior reference is present. Inspect original images and records using the case-local evidence tool.\n')
  write(dest/'INITIAL.txt',js(read(dest/'TASK.json'))+'\nORIGINAL RECORDS\n'+js(read(dest/'evidence_records.json')))
  materials.seal(dest);return dest
 assert check_target(cid,'reference'),'Reference must be locked before assessment'
 parts={};provenance={};receipts=[]
 for method in METHODS:
  p=generation_path(cid,method);receipts.append(read(p/'INPUT_RECEIPT.json'))
  if method=='direct':files=[p/'REPORT.md'];parts[method]=files[0].read_text(encoding='utf-8')
  elif method=='reflect':
   files=sorted(p.glob('call_*/RAW.txt'));chunks=[f.read_text(encoding='utf-8') for f in files];d=read(p/'DIAGNOSIS.json');parsed=[V.parse(x) for x in chunks]
   assert parsed[0]==d['hierarchy'] and parsed[1:-1]==d['verification'] and parsed[-1]==d['explanation']
   parts[method]='\n\n'.join(f'## Original stage {i+1}\n{s}' for i,s in enumerate(chunks))
  else:
   pre=read(p/'PRE_L4.json');post=read(p/'POST_L4.json');assert all(pre['stages'][s]==post['stages'][s] for s in ['L1','L2','L3'])
   parts[method]=js(pre['stages'])+'\n\n'+js({'L4':post['stages']['L4']})+'\n\n'+'\n\n'.join('## Original stage '+s+' response\n'+(p/(s+'_RAW.md')).read_text(encoding='utf-8') for s in ['L1','L2','L3','L4'])
   files=[p/'PRE_L4.json',p/'POST_L4.json']+[p/(s+'_RAW.md') for s in ['L1','L2','L3','L4']]
  provenance[method]={str(f.relative_to(ROOT)):sha(f) for f in files}
 assert all(r==receipts[0] for r in receipts),'Actually delivered initial material differs'
 dest=materials.raw_input(row,phase)
 # The fixed paths may only cite original base IDs. Resolve aliases without
 # supplying other reports or reference-generation reasoning to the reviewer.
 records=read(dest/'evidence_records.json');known={r['id']:r for r in records};base=read(H/'base_inputs'/cid/'bundle.json')['records']
 for method in ['v21_fixed','v22_fixed']:
  p=generation_path(cid,method)
  for eid,e in read(p/'POST_L4.json')['delivered_evidence'].items():
   assert e['case_key']==row['execution_id']
   if eid in known:
    assert known[eid]['kind']==e['kind'] and known[eid]['locator']==e['locator'];continue
   equivalent=next((b for b in base if b['original_payload_sha256']==e['payload_sha256'] and b['kind']==e['kind'] and b['locator']==e['locator']),None)
   assert equivalent is not None,'Fixed-path evidence outside initial package'
   r={k:v for k,v in equivalent.items() if k in ['kind','visibility','locator','payload','image']};r['id']=eid;records.append(r);known[eid]=r
 (dest/'evidence_records.json').write_text(js(records),encoding='utf-8')
 ref=read(target_path(cid,'reference'));put(dest/'REFERENCE.json',ref)
 rng=random.Random(2026111902+int(cid[1:])+(10000 if phase=='repeat' else 0));names=list(parts);rng.shuffle(names)
 labels={f'R{i+1:02d}':n for i,n in enumerate(names)};rng.shuffle(names);fm={n:f'D{rng.randrange(100000,999999)}.txt' for n in names};assert len(set(fm.values()))==4
 redactions={};reconstruction={}
 for n in names:
  s,red=clean(parts[n]);assert materials.restore(s,red)==parts[n];write(dest/fm[n],s);redactions[n]=red
  reconstruction[n]={'original_text_sha256':hashlib.sha256(parts[n].encode()).hexdigest(),'neutral_sha256':sha(dest/fm[n]),'sources':provenance[n]}
 ranges={l:{'ordered_sources':[fm[n]],'effective_rule':'All original stages retained in order. Explicitly linked corrections supersede the associated assertion; generic caution does not. Evaluate final retained content.'} for l,n in labels.items()}
 put(dest/'OUTPUT_RANGES.json',ranges)
 order=list(labels);rng.shuffle(order)
 write(dest/'README.md','# Four anonymous effective diagnostic records\nRead all supplied substantive text once. Reading order: '+', '.join(order)+'. Original evidence is available on demand. No method mapping or prior score is available.\n')
 write(dest/'INITIAL.txt',js(read(dest/'TASK.json'))+'\nLOCKED REFERENCE\n'+js(ref)+'\nOUTPUT_RANGES\n'+js(ranges)+'\n\n'+'\n\n'.join('SOURCE '+fm[n]+'\n'+(dest/fm[n]).read_text(encoding='utf-8') for n in names))
 materials.seal(dest);mp=H/'private'/f'{cid}_{phase}_mapping.json'
 put(mp,{'labels':labels,'files':fm,'redactions':redactions,'reconstruction':reconstruction})
 put(mp.with_suffix('.lock.json'),{'sha256':sha(mp),'input_hashes_sha256':sha(H/'hashes'/f'{phase}_{cid}.json'),'freeze_sha256':sha(CODE/'FREEZE.json')})
 verify_mapping(cid,phase);return dest

def retryable(out):
 assert read(out/'PROCESS_EXIT.json')['exited'] is True,'Unknown process state'
 t=read(out/'TERMINAL.json');assert read(out/'TURN.json')=={'threadId':t['threadId'],'turnId':t['turn']['id']},'Terminal identity mismatch'
 code=(t['turn'].get('error') or {}).get('codexErrorInfo')
 return t['turn']['status']=='failed' and (code=='serverOverloaded' or isinstance(code,dict) and any(k in code for k in ['httpConnectionFailed','responseStreamConnectionFailed','responseStreamDisconnected']))

def assess(cid,phase):
 verify_freeze();assert cid in rows() and phase in ['reference','score','repeat']
 if phase=='repeat':assert cid in selection()['repeat_review_case_ids']
 if check_target(cid,phase):return
 dest=prepare(cid,phase);h=materials.check(dest);prompt=(CODE/('REFERENCE_PROMPT.txt' if phase=='reference' else 'SCORE_PROMPT.txt')).read_text(encoding='utf-8')
 for attempt in range(1,4):
  out=RUN/phase/cid/f'attempt_{attempt:02d}'
  if out.exists():
   assert (out/'RESULT_LOCK.json').exists(),'Unknown prior reviewer state; do not duplicate'
   assert read(out/'CLAIM.json')['input_hashes']==h and read(out/'CLAIM.json')['freeze_sha256']==sha(CODE/'FREEZE.json')
   assert (out/'PROMPT.txt').read_text(encoding='utf-8')==prompt
   if verify_lock(out)['status']!='COMPLETE':
    if retryable(out):continue
    raise RuntimeError('Prior reviewer did not have a retryable terminal')
  else:
   if attempt>1:time.sleep(60*(attempt-1))
   out.mkdir(parents=True);put(out/'CLAIM.json',{'case_id':cid,'phase':phase,'execution_id':rows()[cid]['execution_id'],'freeze_sha256':sha(CODE/'FREEZE.json'),'input_hashes':h,'utc':now()});write(out/'PROMPT.txt',prompt)
   video={'source':str(RAW/cid/'episode.mp4'),'sha256':rows()[cid]['video_sha256']};assert sha(Path(video['source']))==video['sha256']
   adapter=LoopCheckedEvidence(dest,out,video,h);client=None;ok=False;err=None
   print('DISPATCH_REVIEW',cid,phase,attempt,now(),flush=True)
   try:
    client=review.Reviewer.__new__(review.Reviewer);client.__init__(out,dest,adapter.handle);tid=client.new_thread(prompt);ok=client.run_review(tid)
   except Exception as e:err={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
   finally:
    if client:client.close()
    if (out/'RESULT_LOCK.json').exists():(out/'RESULT_LOCK.json').rename(out/'TRANSPORT_RESULT_LOCK.json')
    put(out/'EXECUTION.json',{'complete':ok,'error':err});lock(out,'COMPLETE' if ok else 'INCOMPLETE')
   if not ok:
    if retryable(out):continue
    raise RuntimeError(str(err or read(out/'OUTCOME.json')))
  raw=(out/'RAW_REVIEW.md').read_text(encoding='utf-8');d=parse(raw)
  if phase=='reference':validate_reference(d,cid)
  else:validate_score(d,cid,read(dest/'REFERENCE.json'))
  assert (out/'IMAGE_ACCESS.jsonl').exists(),'No visual evidence was delivered; preserve result for scoped check'
  target=target_path(cid,phase);put(target,d)
  put(target.with_suffix('.lock.json'),{'sha256':sha(target),'raw_sha256':sha(out/'RAW_REVIEW.md'),'source_path':str(out.relative_to(ROOT)),'source_lock_sha256':sha(out/'RESULT_LOCK.json'),'utc':now(),'semantic_status':'AI_REVIEW','schema_check_only_not_semantic_acceptance':True})
  if raw.strip()!=js(d):
   put(H/'format_records'/f'{cid}_{phase}.json',{'source_sha256':sha(out/'RAW_REVIEW.md'),'parsed_sha256':sha(target),'operation':'Strict unique-key JSON, optional Markdown fences and trailing commas only; no semantic additions'})
  print('LOCKED_REVIEW',cid,phase,'protocol_issue_count',len(d['protocol_issues']),now(),flush=True);return
 raise RuntimeError('Finite reviewer infrastructure recovery exhausted')
