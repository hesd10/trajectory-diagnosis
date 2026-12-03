"""Copy frozen methods with directory bindings only; independent all-failures outputs."""
from inventory import *
OLD=ROOT/'Reports/RoboCasa_Q25_Q48_20261104';KOLD=ROOT/'Reports/RoboCasa_KeyProcess_Q25_Q48_20261104';K=ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110'
def save(p,s):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert p.read_text(encoding='utf-8')==s,str(p)
 else:p.write_text(s,encoding='utf-8')
def main():
 sources={}
 names=['common.py','transport.py','pilot.py','prepare_baseline.py','materials.py','evaluate.py','review.py','generate_baseline.py','baseline_contract.py','DIRECT_PROMPT.txt','REFERENCE_PROMPT.txt','ISOLATION_POLICY.json','PROTOCOL_FROZEN.md','repairs/isolation_resume_20261102/isolation_transport.py','repairs/isolation_resume_20261102/subscription_isolated.py']
 for name in names:
  p=OLD/name;s=p.read_text(encoding='utf-8')
  if name=='common.py':s=s.replace('robocasa-q25q48-20261104','robocasa-allfailures-20261110')
  save(B/name,s);sources[str((B/name).relative_to(ROOT))]={'source':str(p.relative_to(ROOT)),'source_sha256':sha(p),'new_sha256':sha(B/name),'change':'run output directory only' if name=='common.py' else 'byte-identical'}
 for name in ['workflow.py','resume_e10.py','REFERENCE_PROMPT.txt','SCORE_PROMPT.txt','PROTOCOL.md']:
  p=KOLD/name;s=p.read_text(encoding='utf-8')
  if name=='workflow.py':s=s.replace("FORMAL=ROOT/'Reports/RoboCasa_Q25_Q48_20261104'","FORMAL=ROOT/'Reports/RoboCasa_AllFailures_20261110'")
  save(K/name,s);sources[str((K/name).relative_to(ROOT))]={'source':str(p.relative_to(ROOT)),'source_sha256':sha(p),'new_sha256':sha(K/name),'change':'formal input directory only' if name=='workflow.py' else 'byte-identical'}
 # Reuse deterministic parsing and reference/schema registration, not old run/forecast controls.
 p=OLD/'engineering/key_batch_recovery_20261105.py';s=p.read_text(encoding='utf-8')
 s=s[:s.index('def prepare():')]+s[s.index('def stage_path('):s.index('def costs():')]
 s=s.replace("ROOT=pathlib.Path(__file__).resolve().parents[3];B=ROOT/'Reports/RoboCasa_KeyProcess_Q25_Q48_20261104'","B=pathlib.Path(__file__).resolve().parent;ROOT=B.parents[1]")
 s=s.replace('RoboCasa_Q25_Q48_20261104','RoboCasa_AllFailures_20261110').replace('robocasa-keyprocess-q25q48-20261104','robocasa-keyprocess-allfailures-20261110').replace('robocasa-q25q48-20261104','robocasa-allfailures-20261110')
 s=s.replace("CASES=tuple(f'Q{i:02d}' for i in range(25,49));", "CASES=tuple(r['case_id'] for r in read(FORMAL/'SELECTION.json')['cases']);")
 save(K/'stage_runner.py',s);sources[str((K/'stage_runner.py').relative_to(ROOT))]={'source':str(p.relative_to(ROOT)),'source_sha256':sha(p),'new_sha256':sha(K/'stage_runner.py'),'change':'path/roster binding; omit all prepare/run/progress/forecast functions; stage mechanics retained'}
 put(B/'RUNTIME_PROVENANCE.json',sources)
 print('METHOD SOURCES COPIED; no model calls')
if __name__=='__main__':main()
