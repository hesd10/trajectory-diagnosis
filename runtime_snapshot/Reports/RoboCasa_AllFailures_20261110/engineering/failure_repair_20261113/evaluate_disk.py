"""Independent reference, scoring and scoped audit using the existing xhigh transport."""
import time,hashlib
from common import *
import materials as M
import review
import baseline_contract as V
def validate_reference(d,cid):
 assert d['case_id']==cid and d['status']=='AI_REFERENCE_NOT_HUMAN_GOLD'
 assert 8<=len(d['facts'])<=12 and len(d['supplement_facts'])<=4
 assert [x['id'] for x in d['facts']]==[f'F{i:02d}' for i in range(1,len(d['facts'])+1)]
 assert [x['id'] for x in d['supplement_facts']]==[f'S{i:02d}' for i in range(1,len(d['supplement_facts'])+1)]
 for x in d['facts']+d['supplement_facts']:
  assert x['status'] in ['CONFIRMED','REFERENCE_UNRESOLVED']
  assert x['statement'] and x['required_components'] and x['evidence'] and 'acceptable_localization' in x
  assert x['dimension'] in (['MAIN'] if x in d['facts'] else ['LOCAL_EVENT','EVIDENCE_BOUNDARY'])
  if x['dimension']=='EVIDENCE_BOUNDARY':assert x['unsupported_interpretation']
 assert d['viewed_evidence']
def validate_score(d,cid,ref):
 assert d['case_id']==cid and d['status']=='PROVISIONAL_AI'
 labels={f'R{i:02d}' for i in range(1,7)}
 states={'CORRECT','PARTIAL','ERROR','MISSING','REFERENCE_UNRESOLVED'}
 for key,items in [('main_scores',ref['facts']),('local_scores',[x for x in ref['supplement_facts'] if x['dimension']=='LOCAL_EVENT']),('boundary_scores',[x for x in ref['supplement_facts'] if x['dimension']=='EVIDENCE_BOUNDARY'])]:
  expected={(label,f['id']) for label in labels for f in items}
  actual=[(x['label'],x['fact_id']) for x in d[key]]
  assert len(actual)==len(set(actual)) and set(actual)==expected
  for x in d[key]:
   assert x['reason'] and 'report_locations' in x and 'report_excerpt' in x
   if key=='boundary_scores':
    assert x['observation_coverage'] in states
    assert x['boundary_status'] in ['CORRECT_HANDLING','OVERCLAIM','NOT_ADDRESSED','REFERENCE_UNRESOLVED']
   else:assert x['status'] in states
class LoopCheckedEvidence(review.Evidence):
 def __init__(self,*args):super().__init__(*args);self.recent=[]
 def handle(self,params):
  fingerprint=hashlib.sha256(json.dumps(params.get('arguments'),sort_keys=True).encode()).hexdigest()
  self.recent.append(fingerprint)
  # Exact repeated same call, not total tool count or cumulative tokens.
  if len(self.recent)>=12 and len(set(self.recent[-12:]))==1:raise RuntimeError('REPEATED_IDENTICAL_TOOL_LOOP: 12 consecutive same requests; stop for local repair')
  return super().handle(params)
def run(row,phase):
 verify_freeze();cid=row['case_id']
 dest={'reference':M.prepare_reference,'score':M.prepare_score,'audit':M.prepare_audit}[phase](row)
 if dest is None:return None
 if phase=='score':M.select_audit(row)
 h=M.check(dest);out=RUNROOT/phase/cid/'attempt_infra_02';target=B/('references' if phase=='reference' else phase+'s')/f'{cid}.json'
 if out.exists() and verify_lock(out)['status']!='COMPLETE':
  n=3
  while (RUNROOT/phase/cid/f'attempt_repair_{n:02d}').exists():n+=1
  out=RUNROOT/phase/cid/f'attempt_repair_{n:02d}'
 if out.exists():
  assert verify_lock(out)['status']=='COMPLETE','Existing incomplete attempt: reconcile terminal, do not redispatch'
 else:
  out.mkdir(parents=True);put(out/'CLAIM.json',{'case_id':cid,'phase':phase,'utc':now(),'selection_sha256':sha(B/'SELECTION.json')})
  put(out/'INPUT_HASHES.json',h);prompt=(B/('REFERENCE_PROMPT.txt' if phase=='reference' else 'SCORE_PROMPT.txt')).read_text(encoding='utf-8');write(out/'PROMPT.txt',prompt)
  video=next(f for f in row['catalog']['files'] if f['name']=='episode.mp4')
  adapter=LoopCheckedEvidence(dest,out,{'source':str(ROOT/video['relative_path']),'sha256':video['sha256']},h)
  client=None;complete=False;error=None
  try:
   client=review.Reviewer.__new__(review.Reviewer);client.__init__(out,dest,adapter.handle)
   tid=client.new_thread(prompt);complete=client.run_review(tid)
  except Exception as e:error={'type':type(e).__name__,'message':str(e)}
  finally:
   if client:client.close()
   if (out/'RESULT_LOCK.json').exists():(out/'RESULT_LOCK.json').rename(out/'REVIEWER_RESULT_LOCK.json')
   put(out/'EXECUTION.json',{'complete':complete,'error':error});lock(out,'COMPLETE' if complete else 'INCOMPLETE')
  if not complete:raise RuntimeError('Unsuccessful review attempt preserved: '+str(error))
 if target.exists():
  tl=read(target.with_suffix('.lock.json'))
  assert sha(target)==tl['sha256']
  assert tl.get('source_lock_sha256')==sha(out/'RESULT_LOCK.json'),'Target source lock does not match selected attempt'
  return target
 raw=(out/'RAW_REVIEW.md').read_text(encoding='utf-8');d=V.parse(raw)
 if phase=='reference':validate_reference(d,cid)
 else:validate_score(d,cid,read(dest/'REFERENCE.json'))
 put(target,d);put(target.with_suffix('.lock.json'),{'sha256':sha(target),'source_lock_sha256':sha(out/'RESULT_LOCK.json'),'utc':now(),'status':'AI_REFERENCE_NOT_HUMAN_GOLD' if phase=='reference' else 'PROVISIONAL_AI'})
 return target
