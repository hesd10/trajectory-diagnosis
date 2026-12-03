"""Freeze scope, executed method sources and material hashes before model dispatch."""
from common import *
import shutil
K=ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110'
def main():
 if (B/'GENERATION_FREEZE.json').exists():verify_freeze();return
 rows=selected();checks=read(B/'PREFLIGHT.json')['cases'];assert len(rows)==124 and len(checks)==len(rows)
 assert [r['case_id'] for r in rows]==[r['case_id'] for r in read(B/'FULL_MANIFEST.json')['cases'] if r['action']=='CURRENT_PROTOCOL_GENERATION']
 assert all(c['source_hashes_match'] and c['failure_verified'] for c in checks)
 assert len(read(B/'REUSE_48.json'))==48
 policy=read(B/'ISOLATION_POLICY.json');assert sha(policy['global_agents_path'])==policy['global_agents_sha256']
 for p in [K/'SELECTION.json']:
  if p.exists():assert sha(p)==sha(B/'SELECTION.json')
  else:shutil.copyfile(B/'SELECTION.json',p)
 files=set(B.glob('*.py'))|set(B.glob('*PROMPT.txt'))|{B/n for n in ['catalog.json','SELECTION.json','SELECTION.lock.json','FULL_MANIFEST.json','FULL_MANIFEST.lock.json','ISOLATION_POLICY.json','PREFLIGHT.json','REUSE_48.json','RUNTIME_PROVENANCE.json','PROTOCOL_EXECUTION.md','LEGACY_REFLECT_CANDIDATES.json','OLDER_COMPATIBILITY_CANDIDATES.json']}
 files.update(B.glob('repairs/**/*.py'));files.update(K.glob('*.py'));files.update(K.glob('*PROMPT.txt'));files.add(K/'SELECTION.json')
 files.update((ROOT/'p1/code/s1_diagnostics').glob('*.py'));files.update((ROOT/'p1/code/s1_diagnostics').glob('*.md'))
 old=read(ROOT/'Reports/RoboCasa_Q25_Q48_20261104/GENERATION_FREEZE.json')['files']
 for rel in old:
  if rel.startswith(('p1/code/','Engineering/')):files.add(ROOT/rel)
 put(B/'GENERATION_FREEZE.json',{'utc':now(),'cases':[r['case_id'] for r in rows],'full_roster_cases':172,'reuse_cases':48,'generation_model':'gpt-6-astra','generation_effort':'high','reference_scoring_effort':'xhigh','output_language':'English','initial_concurrency':2,'maximum_concurrency':4,'promotion':'first two actual candidate reference stages complete without shared fault','token_limits_enabled':False,'token_policy':'ACCOUNTING_ONLY; owner authorized all 172 original failures; no forecast admission gate','bootstrap_seed':2026103105,'bootstrap_resamples':10000,'audit_policy':'Latest key-process 48 protocol had no new second-judge rounds. Preserve old independent spotchecks separately; do not count them as independent validation of new cases.','files':{p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)}})
 put(B/'GENERATION_FREEZE.lock.json',{'sha256':sha(B/'GENERATION_FREEZE.json')})
 put(K/'FREEZE.json',{'utc':now(),'generation_freeze_sha256':sha(B/'GENERATION_FREEZE.json'),'cases':[r['case_id'] for r in rows],'model':'gpt-6-astra','effort':'xhigh','token_policy':'ACCOUNTING_ONLY','files':{str(p.relative_to(ROOT)):sha(p) for p in list(K.glob('*.py'))+list(K.glob('*PROMPT.txt'))}})
 print('FROZEN ALL172 / REUSE48 / ADD124 / PARALLEL2_TO_4')
if __name__=='__main__':main()
