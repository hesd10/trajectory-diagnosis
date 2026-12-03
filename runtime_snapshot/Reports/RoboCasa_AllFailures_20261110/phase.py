"""One case-local stage, using existing method implementations and independent key review."""
import sys,pathlib,shutil,traceback,time,contextlib
from common import *
K=ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110'

@contextlib.contextmanager
def live_slots(cid):
 # The actual stage process owns the slot, including when its controller dies.
 # A separate per-case stage lock also survives loss of the case-job parent.
 import review
 live=B/'live_locks';live.mkdir(exist_ok=True)
 case_cm=review.exclusive(live/f'{cid}.lock')
 while True:
  try:case_cm.__enter__();break
  except OSError:time.sleep(1);case_cm=review.exclusive(live/f'{cid}.lock')
 slot=None
 try:
  while slot is None:
   for i in range(4):
    candidate=review.exclusive(live/f'slot_{i}.lock')
    try:candidate.__enter__();slot=candidate;break
    except OSError:continue
   if slot is None:time.sleep(1)
  yield
 finally:
  if slot:slot.__exit__(None,None,None)
  case_cm.__exit__(None,None,None)

def method_path(cid,kind):
 idx=B/'stage_index'/f'{cid}_{kind}.json'
 if idx.exists():
  d=read(idx);assert d['case_id']==cid and d['kind']==kind,'Effective source identity mismatch'
  p=ROOT/d['attempt_path'];assert sha(p/'RESULT_LOCK.json')==d['result_lock_sha256'] and verify_lock(p)['status']=='COMPLETE'
  verify_method_binding(cid,kind,p);return p
 p=RUNROOT/kind/cid/'attempt_01'
 if p.exists() and (p/'RESULT_LOCK.json').exists() and verify_lock(p)['status']=='COMPLETE':verify_method_binding(cid,kind,p);return p
 return None

def verify_method_binding(cid,kind,p):
 row=next(r for r in selected() if r['case_id']==cid);base=B/'base_inputs'/cid/'INPUT_LOCK.json'
 assert read(base)['execution_id']==row['execution_id'] and read(base)['selection_sha256']==sha(B/'SELECTION.json')
 if p.resolve().is_relative_to(RUNROOT.resolve()):
  assert p.parent.name==cid and p.parent.parent.name==kind,'Wrong method/case directory'
  claim=read(p/'CLAIM.json');assert claim['selection_sha256']==sha(B/'SELECTION.json')
  if kind=='reflect':assert claim['case']==cid and claim['input_lock_sha256']==sha(base)
  else:assert read(p/'INPUT_RECEIPT.json')['base_input_lock']==sha(base)
 else:
  if kind=='reflect':
   import legacy_compatibility
   ok,reason=legacy_compatibility.check(row,p);assert ok,reason
   return
  assert kind=='direct','Only explicitly compared historical Direct may be reused'
  d=next(r for r in read(B/'OLDER_COMPATIBILITY_CANDIDATES.json') if r['case_id']==cid)
  note=read(B/'compatibility'/f'{cid}_direct.json')
  assert note['compatible'] is True and note['execution_id']==row['execution_id']==d['execution_id']
  assert p.resolve()==(ROOT/d['direct_source']).resolve() and note['source_lock']==sha(p/'RESULT_LOCK.json')
  oldbase=ROOT/d['old_base']/'INPUT_LOCK.json'
  assert read(oldbase)['execution_id']==row['execution_id'] and read(p/'INPUT_RECEIPT.json')['base_input_lock']==sha(oldbase)

def save_method(cid,kind,p):
 verify_method_binding(cid,kind,p)
 idx=B/'stage_index'/f'{cid}_{kind}.json'
 d={'case_id':cid,'kind':kind,'attempt_path':str(p.relative_to(ROOT)),'result_lock_sha256':sha(p/'RESULT_LOCK.json')}
 if idx.exists():assert read(idx)==d
 else:put(idx,d)

def key_setup(cid):
 sys.path.insert(0,str(K))
 import stage_runner as k
 k.w.verify_freeze=verify_freeze
 def source(row,kind):
  p=method_path(row['case_id'],kind);assert p is not None,'Generation not complete';return p
 k.w.origin=source
 return k

def main(cid,phase):
 verify_freeze();rows={r['case_id']:r for r in selected()};assert cid in rows
 row=rows[cid]
 import binding;binding.install()
 import pilot,evaluate,materials,baseline_contract,review
 import retry_transport;retry_transport.install()
 # Deterministic fence/trailing comma repair already used by completed 48.
 k=key_setup(cid);baseline_contract.parse=k.parse
 if phase=='base':
  import prepare_baseline
  p=B/'base_inputs'/cid
  if p.exists():
   l=read(p/'INPUT_LOCK.json');assert l['execution_id']==row['execution_id'] and l['selection_sha256']==sha(B/'SELECTION.json')
   for rel,h in l['files'].items():assert sha(p/rel)==h
  else:prepare_baseline.prepare(row)
  mirror=B/'hashes'/f'{cid}_base.json'
  if not mirror.exists():write(mirror,(p/'INPUT_LOCK.json').read_text(encoding='utf-8'))
  assert sha(mirror)==sha(p/'INPUT_LOCK.json');return
 if phase=='candidate':return evaluate.run(row,'reference')
 if phase in {'reference','score'}:
  k.w.verify_freeze=verify_freeze
  # Prior reviewed reader and bounded same-thread recovery; no old budget run loop.
  return k.run_stage(cid,phase)
 assert phase in {'direct','reflect','fixed','active'}
 p=method_path(cid,phase)
 if p:return save_method(cid,phase,p)
 if phase=='direct' and try_direct_reuse(row):return
 if phase=='reflect':
  import legacy_compatibility
  prior=next((r for r in read(B/'LEGACY_REFLECT_CANDIDATES.json') if r['case_id']==cid),None)
  if prior:
   p=ROOT/prior['source'];ok,reason=legacy_compatibility.check(row,p)
   note=B/'compatibility'/f'{cid}_reflect.json'
   if not note.exists():put(note,{'execution_id':row['execution_id'],'source':prior['source'],'source_lock':sha(p/'RESULT_LOCK.json'),'compatible':ok,'reason':reason})
   if ok:return save_method(cid,phase,p)
  import generate_baseline;generate_baseline.run(row)
 else:pilot.generation(row,phase)
 p=method_path(cid,phase);assert p;save_method(cid,phase,p)

def try_direct_reuse(row):
 candidates=read(B/'OLDER_COMPATIBILITY_CANDIDATES.json');d=next((r for r in candidates if r['execution_id']==row['execution_id']),None)
 if not d:return False
 p=ROOT/d['direct_source'];l=verify_lock(p);assert l['status']=='COMPLETE'
 a=read(ROOT/d['old_base']/'bundle.json');b=read(B/'base_inputs'/row['case_id']/'bundle.json')
 # IDs and locators remain exact; only the coordinator case alias is permitted to differ.
 a.pop('case_id',None);b.pop('case_id',None)
 compatible=a==b and (p/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')==(B/'DIRECT_PROMPT.txt').read_text(encoding='utf-8')
 t=read(p/'thread_start.json');compatible=compatible and t['model']=='gpt-6-astra' and t['reasoningEffort']=='high'
 note=B/'compatibility'/f"{row['case_id']}_direct.json"
 if not note.exists():put(note,{'execution_id':row['execution_id'],'source':d['direct_source'],'source_lock':sha(p/'RESULT_LOCK.json'),'exact_bundle_except_case_alias':a==b,'compatible':compatible,'reason':'Exact original delivered input, prompt and model receipt required; no semantic score read.'})
 if compatible:save_method(row['case_id'],'direct',p)
 return compatible

if __name__=='__main__':
 with live_slots(sys.argv[1]):main(sys.argv[1],sys.argv[2])
