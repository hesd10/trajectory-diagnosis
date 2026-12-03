"""Fixed24 adapter around the tested two-case key-process workflow. Serial, no generation."""
import sys,pathlib,json,copy,time,os,traceback,collections
sys.dont_write_bytecode=True
B=pathlib.Path(__file__).resolve().parent;ROOT=B.parents[1]
DEV=ROOT/'Reports/RoboCasa_KeyProcess_Development_20261102';FORMAL=ROOT/'Reports/RoboCasa_AllFailures_20261110'
sys.path.insert(0,str(B))
import workflow as w
import resume_e10 as recovery
from common import read,sha,put,write,now,lock,verify_lock,module
RUN=ROOT/'p1/runs/robocasa-keyprocess-allfailures-20261110';OLD_RUN=ROOT/'p1/runs/robocasa-allfailures-20261110'
CASES=tuple(r['case_id'] for r in read(FORMAL/'SELECTION.json')['cases']);KINDS=['direct','reflect','fixed','active']
ORIGINAL_VERIFY=w.verify_freeze
w.B=B;w.OLD=FORMAL;w.OLD_RUN=OLD_RUN;w.RUN=RUN;w.FREEZE=B/'FREEZE.json';w.CASES=CASES
w.rows=lambda:{r['case_id']:r for r in read(B/'SELECTION.json')['cases']}
def source_path(row,kind):
 m=read(B/'SOURCE_MANIFEST.json')[row['case_id']];p=ROOT/m['methods'][kind]['path']
 assert sha(p/'RESULT_LOCK.json')==m['methods'][kind]['lock_sha256'];return p
w.origin=source_path
def unique_object(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError('Ambiguous duplicate JSON key: '+k)
  d[k]=v
 return d
def parse(raw):
 t=raw.strip()
 if t.startswith('```'):t=t.split('\n',1)[1].rsplit('```',1)[0].strip()
 try:return json.loads(t,object_pairs_hook=unique_object)
 except json.JSONDecodeError:pass
 # Remove commas before closing delimiters ONLY outside strings; no completion or escaping guesses.
 out=[];quoted=False;escaped=False
 for i,c in enumerate(t):
  if quoted:
   out.append(c)
   if escaped:escaped=False
   elif c=='\\':escaped=True
   elif c=='"':quoted=False
  else:
   if c=='"':quoted=True
   if c==',' and t[i+1:].lstrip().startswith(('}',']')):continue
   out.append(c)
 return json.loads(''.join(out),object_pairs_hook=unique_object)
w.parser.parse=parse
def prepare_reference(cid):
 dest=B/'inputs/reference'/cid
 if dest.exists():w.check(dest);return dest
 d=read(FORMAL/'references'/f'{cid}.json');assert sha(FORMAL/'references'/f'{cid}.json')==read(FORMAL/'references'/f'{cid}.lock.json')['sha256']
 dest=w.raw_input(cid,'reference')
 main={k:v for k,v in d.items() if k!='supplement_facts'}
 old={'main_candidates':main,'supplement_candidates':{'case_id':cid,'supplement_facts':d['supplement_facts'],'limitations':d.get('limitations',[])}}
 put(dest/'OLD_CANDIDATES.json',old)
 write(dest/'README.md','# One execution: original evidence and revisable AI candidates\nNo diagnostic reports or scores. Inspect original pixels/logs; old candidates may be mistaken.\n')
 write(dest/'INITIAL.txt',w.js(read(dest/'TASK.json'))+'\nOLD CANDIDATES\n'+w.js(old)+'\nORIGINAL RECORDS\n'+w.js(read(dest/'evidence_records.json')))
 w.seal(dest);return dest
w.prepare_reference=prepare_reference

ORIGINAL_PREPARE_SCORE=w.prepare_score
def verify_mapping(cid):
 p=B/'private'/f'{cid}_mapping.json';receipt=p.with_suffix('.lock.json');d=read(p);l=read(receipt)
 assert sha(p)==l['sha256'] and l['case_id']==cid and l['freeze_sha256']==sha(w.FREEZE),'Private mapping binding mismatch'
 assert set(d['labels'])==set(w.LABELS) and set(d['labels'].values())==set(w.materials.METHODS) and len(d['labels'])==6
 assert l['input_hashes_sha256']==sha(B/'hashes'/f'score_{cid}.json')
 return d

def prepare_score(cid):
 dest=B/'inputs/score'/cid;p=B/'private'/f'{cid}_mapping.json'
 existed=dest.exists();result=ORIGINAL_PREPARE_SCORE(cid)
 if not existed:
  put(p.with_suffix('.lock.json'),{'case_id':cid,'sha256':sha(p),'input_hashes_sha256':sha(B/'hashes'/f'score_{cid}.json'),'freeze_sha256':sha(w.FREEZE),'utc':now()})
 verify_mapping(cid);return result
w.prepare_score=prepare_score
def stage_path(cid,phase):
 index=B/'stage_index'/f'{cid}_{phase}.json'
 return ROOT/read(index)['attempt_path'] if index.exists() else RUN/phase/cid/'attempt_01'
def accepted(cid,phase):
 target=B/('references' if phase=='reference' else 'scores')/f'{cid}.json'
 if not target.exists():return False
 p=stage_path(cid,phase);assert verify_lock(p)['status']=='COMPLETE';w.verify_target(target,p)
 verify_attempt(p,cid,phase)
 assert not read(target)['protocol_issues'],'Substantive protocol issue'
 return True

def verify_attempt(out,cid,phase):
 dest=B/'inputs'/phase/cid
 prompt=(B/('REFERENCE_PROMPT.txt' if phase=='reference' else 'SCORE_PROMPT.txt')).read_text(encoding='utf-8')
 w.verify_reuse(out,cid,phase,w.check(dest),prompt)
 if phase=='score':verify_mapping(cid)
 assert (out/'IMAGE_ACCESS.jsonl').exists() or (out.name=='attempt_resume_01' and (out.parent/'attempt_01'/'IMAGE_ACCESS.jsonl').exists()),'No visual delivery'
def register(cid,phase,out):
 verify_attempt(out,cid,phase)
 target=B/('references' if phase=='reference' else 'scores')/f'{cid}.json'
 raw=(out/'RAW_REVIEW.md').read_text(encoding='utf-8');d=parse(raw)
 dest=B/'inputs'/phase/cid
 if phase=='reference':w.validate_reference(d,cid)
 else:w.validate_score(d,cid,read(dest/'REFERENCE.json'),read(dest/'OUTPUT_RANGES.json'))
 if not target.exists():
  put(target,d);put(target.with_suffix('.lock.json'),{'sha256':sha(target),'raw_sha256':sha(out/'RAW_REVIEW.md'),'source_lock_sha256':sha(out/'RESULT_LOCK.json'),'utc':now(),'status':d['status'],'schema_check_only_not_semantic_acceptance':True})
 else:
  w.verify_target(target,out);assert read(target)==d,'Parsed semantic content mismatch'
 index=B/'stage_index'/f'{cid}_{phase}.json'
 if not index.exists():put(index,{'case_id':cid,'phase':phase,'attempt_path':str(out.relative_to(ROOT)),'result_lock_sha256':sha(out/'RESULT_LOCK.json'),'utc':now()})
 else:assert read(index)['attempt_path']==str(out.relative_to(ROOT)) and read(index)['result_lock_sha256']==sha(out/'RESULT_LOCK.json')
 try:json.loads(raw)
 except json.JSONDecodeError:
  note=B/'format_repairs'/f'{cid}_{phase}.json'
  if not note.exists():put(note,{'source':str((out/'RAW_REVIEW.md').relative_to(ROOT)),'source_sha256':sha(out/'RAW_REVIEW.md'),'target_sha256':sha(target),'operation':'Markdown fence and/or trailing comma outside strings only','semantics_added':False,'model_calls':0})
 assert not d['protocol_issues'],'Substantive protocol issues: '+str(d['protocol_issues'])
 return target
def resume_once(cid,phase,old):
 assert verify_lock(old)['status']=='INCOMPLETE'
 claim=read(old/'CLAIM.json');assert claim['case_id']==cid and claim['phase']==phase and claim['freeze_sha256']==sha(w.FREEZE),'Recovery binding mismatch'
 expected=(B/('REFERENCE_PROMPT.txt' if phase=='reference' else 'SCORE_PROMPT.txt')).read_text(encoding='utf-8')
 assert (old/'PROMPT.txt').read_text(encoding='utf-8')==expected,'Recovery prompt mismatch'
 t=read(old/'TERMINAL.json');error=t['turn'].get('error') or {};code=error.get('codexErrorInfo')
 recoverable=code=='serverOverloaded' or isinstance(code,dict) and any(k in code for k in ['httpConnectionFailed','responseStreamConnectionFailed','responseStreamDisconnected'])
 assert t['turn']['status']=='failed' and recoverable,'No automatic recovery for this terminal: '+str(code)
 assert read(old/'PROCESS_EXIT.json')['exited'] is True
 dest=B/'inputs'/phase/cid;h=w.check(dest)
 assert read(old/'INPUT_HASHES.json')==h and read(old/'CLAIM.json')['freeze_sha256']==sha(w.FREEZE)
 out=old.parent/'attempt_resume_01'
 if out.exists():
  assert verify_lock(out)['status']=='COMPLETE','Recovery already attempted; reconcile, no further dispatch'
  return register(cid,phase,out)
 time.sleep(60)  # finite infrastructure backoff; no token cutoff
 out.mkdir();put(out/'CLAIM.json',{'case_id':cid,'phase':phase,'freeze_sha256':sha(w.FREEZE),'utc':now(),'old_lock_sha256':sha(old/'RESULT_LOCK.json'),'reason':code,'max_continuations':1});put(out/'INPUT_HASHES.json',h)
 prompt=(old/'PROMPT.txt').read_text(encoding='utf-8');write(out/'PROMPT.txt',prompt)
 recovery.OLD=old;recovery.NOTE=('The preceding turn terminated with a confirmed service fault. Continue the SAME original '+phase+' assignment in this Thread, not a new vote. Reuse prior evidence and judgments; return one complete JSON under the unchanged schema. Do not repeat resolved investigations or change judgments to obtain a ranking. No new reference rules, method identity or score feedback is supplied. Do not treat truncated text as an accepted result.')
 adapter=w.LoopCheckedEvidence(dest,out,w.video(w.rows()[cid]),h);client=None;complete=False;err=None
 print('RECOVER SAME THREAD',cid,phase,t['threadId'],flush=True)
 try:
  client=recovery.ContinuedReviewer.__new__(recovery.ContinuedReviewer);client.__init__(out,dest,adapter.handle);client.usage=copy.deepcopy(read(old/'USAGE.json').get('threads',{}))
  tid=client.resume_original(t,prompt);complete=client.run_review(tid)
 except Exception as e:err={'type':type(e).__name__,'message':str(e)}
 finally:
  if client:client.close()
  if (out/'RESULT_LOCK.json').exists():(out/'RESULT_LOCK.json').rename(out/'REVIEWER_RESULT_LOCK.json')
  put(out/'EXECUTION.json',{'complete':complete,'error':err,'old_attempt':str(old.relative_to(ROOT)),'failed_turn_final_usage':'UNKNOWN'});lock(out,'COMPLETE' if complete else 'INCOMPLETE')
 assert complete,'Same-thread recovery unsuccessful; stop instead of looping'
 return register(cid,phase,out)
def run_stage(cid,phase):
 if accepted(cid,phase):return
 old=RUN/phase/cid/'attempt_01'
 if old.exists():
  l=verify_lock(old)
  if l['status']=='COMPLETE':return register(cid,phase,old)
  if (old/'TERMINAL.json').exists():return resume_once(cid,phase,old)
  raise RuntimeError('Unknown in-flight/init state; no duplicate dispatch: '+str(old))
 try:
  w.run_stage(cid,phase)
  return register(cid,phase,old)
 except Exception:
  if old.exists() and (old/'RESULT_LOCK.json').exists() and read(old/'RESULT_LOCK.json')['status']=='INCOMPLETE' and (old/'TERMINAL.json').exists():return resume_once(cid,phase,old)
  raise
