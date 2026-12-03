"""Offline binding of already approved sampling/methods and new orchestration."""
from runtime import *
import random

def main():
 selection();binding=read(H/'METHOD_BINDINGS.json')
 for p,h in binding['files'].items():assert sha(ROOT/p)==h
 for p,h in binding['historical_freezes'].items():assert sha(ROOT/p)==h
 for cid in rows():
  source=read(H/'source_checks'/f'{cid}.json');assert source['execution_id']==rows()[cid]['execution_id'] and source['all_source_bytes_verified'] is True
  if (H/'base_inputs'/cid/'INPUT_LOCK.json').exists():prepare_base(cid)
 policy=read(H/'ISOLATION_POLICY.json');assert sha(Path(policy['global_agents_path']))==policy['global_agents_sha256']
 order={};rng=random.Random(read(H/'DESIGN_FREEZE.json')['seed']);methods=METHODS.copy();rng.shuffle(methods)
 # Complete Latin-square blocks, shuffled block order: each method occupies
 # every position exactly six times across the 24 execution blocks.
 for b in range(6):
  rotations=list(range(4));rng.shuffle(rotations)
  for j,k in enumerate(rotations):order[f'N{b*4+j+1:02d}']=methods[k:]+methods[:k]
 plan={'case_order':list(rows()),'method_order':order,'order_seed':2026111808,'repeat_cases':['N02','N08'],'max_workers':4,'token_limits_enabled':False,'generation':{'model':'gpt-6-astra','effort':'high'},'reference_and_review':{'model':'gpt-6-astra','effort':'xhigh'},'stopping':'Fixed 24 cases,96 generation paths,24 references,24 main and2 repeat reviews. No more collection.'}
 if not (CODE/'RUN_PLAN.json').exists():put(CODE/'RUN_PLAN.json',plan)
 else:assert read(CODE/'RUN_PLAN.json')==plan
 files=dict(binding['files'])
 sources=list(CODE.glob('*.py'))+list(CODE.glob('*PROMPT.txt'))+[CODE/'RUN_PLAN.json',H/'SELECTION.json',H/'catalog.json',H/'FINAL_SELECTION.json',H/'SCORING_RULES_FROZEN.md',H/'RULE_FREEZE.json',H/'DIRECT_PROMPT.txt',H/'ISOLATION_POLICY.json',H/'METHOD_BINDINGS.json']+list((H/'source_checks').glob('*.json'))
 for p in sources:files[str(p.relative_to(ROOT))]=sha(p)
 for p in [OLD/'engineering/failure_repair_20261113/task_sqlite_env.py',OLD/'engineering/failure_repair_20261113/binding.py',OLD/'engineering/resume_20261110_2015/continued_client.py',ROOT/'Reports/RoboCasa_KeyProcess_Development_20261102/workflow.py',ROOT/'Reports/RoboCasa_V21Fixed_SixWay_20261118/score_v2.py',ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110/stage_runner.py']:
  files[str(p.relative_to(ROOT))]=sha(p)
 for p in [OLD/'prepare_baseline.py',OLD/'generate_baseline.py',ROOT/'Engineering/RoboCasa_Process_Baseline_20261029/prompts.py',ROOT/'p1/code/s1_subscription_transport.py',ROOT/'p1/code/s1_p1_helpers.py']:
  files[str(p.relative_to(ROOT))]=sha(p)
 if (CODE/'FREEZE.json').exists():verify_freeze();return
 put(CODE/'FREEZE.json',{'utc':now(),'selection_sha256':EXPECTED_SELECTION,'methods':METHODS,'files':files,'shared_initial_evidence':'Same pilot.base_items ordered text/image bytes; version-specific frozen method prompt separate','reference_initialization':'No historical candidates for these executions; existing reference schema old_ids and old_mapping empty','score_adaptation':'Six labels to four only; frozen matching clarifications appended to reference and reviewer, never generation','upstream_collection_known_tokens':50160832})
 put(CODE/'FREEZE.lock.json',{'sha256':sha(CODE/'FREEZE.json')});verify_freeze();print('FROZEN',sha(CODE/'FREEZE.json'),flush=True)
if __name__=='__main__':main()
