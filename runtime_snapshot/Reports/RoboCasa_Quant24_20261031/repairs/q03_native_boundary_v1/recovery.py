"""Narrow recovery overlay. Frozen implementation and original attempts stay unchanged."""
import sys,time,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
sys.path.insert(0,str(BASE))
from common import *
import baseline_contract as original_contract
import materials,controller
PATCHED=module('q03_boundary_contract',HERE/'boundary_contract.py')
OLD=RUNROOT/'reflect/Q03/attempt_01'
NEW=RUNROOT/'reflect/Q03/attempt_resume_01'
ORIGINAL_RUN=controller.baseline.run
ORIGINAL_OUTCOME=materials.outcome

def verify_version():
 verify_freeze()
 f=read(HERE/'REPAIR_FREEZE.json')
 assert sha(HERE/'REPAIR_FREEZE.json')==read(HERE/'REPAIR_FREEZE.lock.json')['sha256']
 for name,h in f['files'].items():assert sha(HERE/name)==h,'Repair source changed: '+name
 assert sha(OLD/'RESULT_LOCK.json')==f['original_result_lock_sha256']

def prior_stages():
 l=verify_lock(OLD)
 assert l['status']=='INCOMPLETE'
 assert l['error']=={'type':'ValueError','message':'selected subgoal has no event inside the provable boundary'}
 expected=['call_00_summary']+[f'call_{i:02d}_verify' for i in range(1,5)]
 assert sorted(p.name for p in OLD.glob('call_*'))==expected,'Unexpected prior stage; do not redispatch'
 for name in expected:
  p=OLD/name
  assert read(p/'TERMINAL.json')['turn']['status']=='completed'
  assert read(p/'OUTCOME.json')['terminal']=='completed' and read(p/'OUTCOME.json')['error'] is None
  assert (p/'PROCESS_EXIT.json').exists() and read(p/'PROCESS_EXIT.json').get('exited') is True,'Prior local process exit not confirmed'
  assert original_contract.parse((p/'RAW.txt').read_text(encoding='utf-8'))==read(p/'OUTPUT.json')
 summary=read(OLD/'call_00_summary/OUTPUT.json')
 bundle=read(BASE/'base_inputs/Q03/bundle.json');records=bundle['records'];allowed={r['id'] for r in records}
 original_contract.validate_summary(summary,allowed)
 verified=[read(OLD/name/'OUTPUT.json') for name in expected[1:]]
 for g,v in zip(summary['subgoals'],verified):original_contract.validate_verifier(v,g,allowed)
 assert all(v['status']!='NO' for v in verified[:-1]) and verified[-1]['status']=='NO'
 failed=summary['subgoals'][len(verified)-1]
 return l,expected,summary,verified,failed,bundle

def result_path(cid,kind):
 # Use the resumed result only when it has an intact COMPLETE lock.
 if cid=='Q03' and kind=='reflect' and (NEW/'RESULT_LOCK.json').exists():
  if verify_lock(NEW)['status']=='COMPLETE':return NEW
 return RUNROOT/kind/cid/'attempt_01'

def outcome(row,kind):
 if row['case_id']=='Q03' and kind=='reflect':
  p=result_path('Q03','reflect');assert verify_lock(p)['status']=='COMPLETE';return p
 return ORIGINAL_OUTCOME(row,kind)

def resume_q03(row):
 verify_version()
 if NEW.exists():
  assert verify_lock(NEW)['status']=='COMPLETE','Existing recovery is not COMPLETE; reconcile, never redispatch'
  return
 assert not controller.unknown_dispatches(),'Unknown in-flight request; no recovery dispatch'
 l,names,summary,verified,failed,bundle=prior_stages()
 # Check original input lock before preparing any new request.
 base=BASE/'base_inputs/Q03';bl=read(base/'INPUT_LOCK.json')
 for name,h in bl['files'].items():assert sha(base/name)==h
 selected,record=PATCHED.execution_context(summary,failed,bundle['records'])
 original_contract.validate_refs(selected,set(record['allowed_record_ids']))
 original_contract.validate_refs(verified,set(record['allowed_record_ids']))
 NEW.mkdir(parents=True,exist_ok=False)
 status='INCOMPLETE';error=None;start=time.monotonic()
 try:
  reuse=[]
  for name in names:
   dest=NEW/name;dest.mkdir()
   # Mechanical copies, not new calls. Full original request/stream stays at its source.
   for filename in ['RAW.txt','OUTPUT.json','USAGE.json','OUTCOME.json','TERMINAL.json']:
    src=OLD/name/filename;shutil.copyfile(src,dest/filename)
    assert sha(src)==sha(dest/filename)
    reuse.append({'source':str(src.relative_to(ROOT)),'destination':str((dest/filename).relative_to(ROOT)),'sha256':sha(src)})
  put(NEW/'REUSED_STAGES.json',{'original_lock_sha256':sha(OLD/'RESULT_LOCK.json'),'files':reuse,'new_model_calls':0})
  put(NEW/'CLAIM.json',{'case':'Q03','scope':'explanation only; original summary and four verifiers reused','repair_freeze_sha256':sha(HERE/'REPAIR_FREEZE.json'),'utc':now()})
  put(NEW/'NATIVE_TIME_FILTER.json',record)
  payload={'branch':'EXECUTION','task':bundle['task_language'],'verification':verified,'summary':selected}
  put(NEW/'EXPLANATION_INPUT.json',payload)
  bounded_ids=set(record['allowed_record_ids'])
  final=controller.baseline.call(NEW,'call_05_explain',controller.baseline.P.EXPLAIN,[{'type':'text','text':json.dumps(payload,ensure_ascii=False)}],bounded_ids)
  original_contract.validate_final(final,'EXECUTION',bounded_ids)
  put(NEW/'DIAGNOSIS.json',{'protocol':'REFLECT-adapted-v2; native-boundary empty-mapping repair','hierarchy':summary,'verification':verified,'explanation':final,'status':'MODEL_GENERATED_UNREVIEWED'})
  status='COMPLETE'
 except Exception as e:error={'type':type(e).__name__,'message':str(e)};raise
 finally:
  lock(NEW,status,error=error,elapsed_s=l['elapsed_s']+time.monotonic()-start,recovery_elapsed_s=time.monotonic()-start,elapsed_policy='original attempt active duration plus recovery active duration; excludes stopped wall time',original_result_lock_sha256=sha(OLD/'RESULT_LOCK.json'))
  verify_lock(OLD)
  print(json.dumps({'case':'Q03','method':'reflect','recovery':status,'error':error}),flush=True)

def baseline_run(row):
 verify_version()
 return resume_q03(row) if row['case_id']=='Q03' else ORIGINAL_RUN(row)

def install():
 verify_version()
 # Same branch, prompt and boundary selection; only legal empty mapping no longer raises.
 original_contract.execution_context=PATCHED.execution_context
 controller.baseline.run=baseline_run
 materials.outcome=outcome
 sys.modules['summarize']=module('summarize_resume',HERE/'summarize_resume.py')

def main():
 install()
 controller.main()  # Original serial controller, OS lock, in-flight checks and scope.
 delivery=module('q03_package_delivery',HERE/'package_resume.py')
 delivery.main()

if __name__=='__main__':main()
