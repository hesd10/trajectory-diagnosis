"""Freeze actual membership/materials after all authorized collection terminals."""
from runtime import *
import random
def main():
 from entry_guard import verify_entry
 verify_entry()
 sel=selection();binding=read(H/'METHOD_BINDINGS.json')
 for p,h in binding['files'].items():assert sha(ROOT/p)==h
 for p,h in binding['historical_freezes'].items():assert sha(ROOT/p)==h
 policy=read(H/'ISOLATION_POLICY.json');assert sha(Path(policy['global_agents_path']))==policy['global_agents_sha256']
 for cid in rows():
  source=read(H/'source_checks'/f'{cid}.json');assert source['execution_id']==rows()[cid]['execution_id'] and source['all_source_bytes_verified']
 order={};rng=random.Random(2026112005);methods=METHODS.copy();rng.shuffle(methods)
 ids=list(rows())
 for start in range(0,len(ids),4):
  rotations=list(range(4));rng.shuffle(rotations)
  for cid,k in zip(ids[start:start+4],rotations):order[cid]=methods[k:]+methods[:k]
 plan={'case_order':ids,'method_order':order,'order_seed':2026112005,'repeat_cases':sel['repeat_review_case_ids'],'human_audit_cases':sel['human_audit_case_ids'],'max_workers':4,'token_limits_enabled':False,'generation':{'model':'gpt-6-astra','effort':'high'},'reference_and_review':{'model':'gpt-6-astra','effort':'xhigh'},'stopping':'Only valid failures from the 96 stage-3 slots. Four generation paths/five outputs per failure; frozen independent repeats and audit pages. Final authorized stage; no further collection.'}
 if not (CODE/'RUN_PLAN.json').exists():put(CODE/'RUN_PLAN.json',plan)
 else:assert read(CODE/'RUN_PLAN.json')==plan
 files=dict(binding['files'])
 old=read(OLD/'GENERATION_FREEZE.json')
 for p in ['p1/code/s1_diagnostics/chain.py','p1/code/s1_diagnostics/diagnostic_contract.md','p1/code/s1_diagnostics/subscription_protocol.md','Engineering/P1P2_Bridge_20261022/BRIDGE_INSTRUCTIONS.md','Engineering/S1C_CrossTask_20261020/run_cross.py','Engineering/S1E_BlindBatch_20261021/batch.py']:
  assert p in old['files'] or p.replace('/','\\') in old['files'],'V1 source not historically bound: '+p
  expected=old['files'].get(p,old['files'].get(p.replace('/','\\')));assert sha(ROOT/p)==expected;files[p]=expected
 sources=[CODE/'ENTRY_FREEZE.json',CODE/'ENTRY_REVIEW.json']+list(CODE.glob('*.py'))+list(CODE.glob('*PROMPT.txt'))+[CODE/'RUN_PLAN.json',H/'SELECTION.json',H/'catalog.json',H/'FINAL_SELECTION.json',H/'SCORING_RULES_FROZEN.md',H/'RULE_FREEZE.json',H/'DIRECT_PROMPT.txt',H/'ISOLATION_POLICY.json',H/'METHOD_BINDINGS.json']+list((H/'source_checks').glob('*.json'))
 for p in sources:files[str(p.relative_to(ROOT))]=sha(p)
 for p in [OLD/'engineering/failure_repair_20261113/task_sqlite_env.py',OLD/'engineering/failure_repair_20261113/binding.py',OLD/'engineering/resume_20261110_2015/continued_client.py',ROOT/'Reports/RoboCasa_KeyProcess_Development_20261102/workflow.py',ROOT/'Reports/RoboCasa_V21Fixed_SixWay_20261118/score_v2.py',ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110/stage_runner.py']:
  files[str(p.relative_to(ROOT))]=sha(p)
 if (CODE/'FREEZE.json').exists():verify_freeze();return
 put(CODE/'FREEZE.json',{'utc':now(),'selection_sha256':EXPECTED_SELECTION,'methods':METHODS,'outputs':OUTPUT_METHODS,'files':files,'shared_initial_evidence':'Same pilot.base_items ordered text/image bytes; original version-specific contracts retained','reference_initialization':'Raw-only new reference; no old candidates or reports','score_adaptation':'Five outputs, four generated paths; V2.1 prefix provided once with separate L4 increment; unchanged event/error semantics.'})
 put(CODE/'FREEZE.lock.json',{'sha256':sha(CODE/'FREEZE.json')});verify_freeze();print('FROZEN',sha(CODE/'FREEZE.json'),flush=True)
if __name__=='__main__':main()
