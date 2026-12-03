"""Stage3 namespace/authorization derivation only; no model or collection calls."""
from pathlib import Path
import json,hashlib,datetime,difflib,ast,shutil
S=Path(__file__).resolve().parent;H=S.parent;OLD=H/'stage2_20261123';ROOT=H.parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,x):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
origins=[]
def derive(src,dst,edits=()):
 old=src.read_text(encoding='utf-8');new=old
 for a,b in edits:
  assert a in new,(str(src),a);new=new.replace(a,b)
 dst.parent.mkdir(parents=True,exist_ok=True)
 if new==old:
  assert not dst.exists();shutil.copyfile(src,dst)
 else:
  with dst.open('x',encoding='utf-8',newline='\n') as f:f.write(new)
 if dst.suffix=='.py':ast.parse(new)
 origins.append({'source':str(src.relative_to(ROOT)),'source_sha256':sha(src),'derived':str(dst.relative_to(ROOT)),'derived_sha256':sha(dst),'byte_identical':sha(src)==sha(dst)})
 if old!=new:
  p=S/'engineering'/('diff_'+str(dst.relative_to(S)).replace('\\','_').replace('/','_')+'.txt')
  p.write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=str(src),tofile=str(dst))),encoding='utf-8')
def main():
 (S/'engineering').mkdir(exist_ok=True)
 assert not (S/'collection').exists() and not (S/'pipeline').exists()
 design=read(H/'DESIGN_FREEZE.json');slots=[j for j in design['slots'] if j['stage']==3]
 assert [j['slot_id'] for j in slots]==['S%03d'%i for i in range(193,289)]
 assert len({j['task'] for j in slots})==48
 for t in design['tasks']:assert [j['seed'] for j in slots if j['task']==t['task']]==t['seed_groups']['3']
 for g in ['ID','OOD']:
  for st in ['atomic','composite_seen','composite_unseen']:assert sum(j['group']==g and j['stratum']==st for j in slots)==16
 auth={'authorized_stage':3,'max_slots':96,'workers':2,'gpus':[6,7],'model_workers':4,'credential_copy_authorized':False,'additional_stage_authorized':False,'slot_ids':[j['slot_id'] for j in slots],'design_sha256':sha(H/'DESIGN_FREEZE.json'),'user_authorization':'User explicitly authorizes final registered Stage3, all qualified failures and predetermined repeats, then stop. No credential copying, no method/scoring changes, no paper changes. Full instruction retained in AUTHORIZATION.md.','authorization_sha256':sha(S/'AUTHORIZATION.md'),'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'prior_results':{str(p.relative_to(ROOT)):sha(p) for p in [OLD/'ALL_ANONYMOUS_LOCKED.json',H/'ALL_ANONYMOUS_LOCKED.json',OLD/'final_delivery_20261125/FINAL_REPORT.md',OLD/'CUMULATIVE_STAGE1_STAGE2_RESULTS.md',OLD/'pipeline/FREEZE.json']}}
 put(S/'STAGE3_AUTHORIZATION.json',auth);put(S/'STAGE3_SLOTS.json',slots)
 C=S/'collection';C.mkdir();(C/'capacity').mkdir()
 for name in ['DESIGN_FREEZE.json','ORIGINAL_DESIGN_FREEZE.json','entry_vla_wait900.py','collection_entry.py']:derive(OLD/'collection'/name,C/name)
 derive(S/'STAGE3_AUTHORIZATION.json',C/'STAGE3_AUTHORIZATION.json')
 # Reuse an already-authorized existing remote credential file; no copy or login change.
 authpath="state/v21-stage2-auth-20261123-01/auth.json"
 edits=[('stage2','stage3'),('STAGE2','STAGE3'),('20261123','20261125'),("auth['authorized_stage']==2","auth['authorized_stage']==3"),("auth['stage3_authorized'] is False","auth['additional_stage_authorized'] is False"),("j['stage']==2","j['stage']==3"),('range(97,193)','range(193,289)'),("job['stage']==2","job['stage']==3"),("state/v21-stage1-auth-20261120-02/auth.json",authpath)]
 derive(OLD/'collection/collection_runner.py',C/'collection_runner.py',edits)
 for p in (OLD/'collection/capacity').iterdir():
  if p.is_file() and p.name not in ['CAPACITY_FREEZE.json','ORIGINAL_PROOFS.json']:
   ed=[]
   if p.name=='resume_capacity.py':ed=[("freeze['stage'] == 2","freeze['stage'] == 3"),("state/v21-stage1-auth-20261120-02/auth.json",authpath)]
   derive(p,C/'capacity'/p.name,ed)
 put(C/'capacity/ORIGINAL_PROOFS.json',{})
 cf=read(OLD/'collection/COLLECTION_FREEZE.json');cf.update(stage=3,authorized_stage=3,parent_stage2_collection_freeze_sha256=sha(OLD/'collection/COLLECTION_FREEZE.json'))
 cf['files']={p.name:sha(p) for p in C.iterdir() if p.is_file()};put(C/'COLLECTION_FREEZE.json',cf)
 cap=read(OLD/'collection/capacity/CAPACITY_FREEZE.json');cap['stage']=3;cap['source_stage2_capacity_freeze_sha256']=sha(OLD/'collection/capacity/CAPACITY_FREEZE.json');cap['previous_sources']={'COLLECTION_FREEZE.json':sha(C/'COLLECTION_FREEZE.json')};cap['files']={p.name:sha(p) for p in (C/'capacity').iterdir() if p.is_file()};put(C/'capacity/CAPACITY_FREEZE.json',cap)
 common=[('stage2_20261123','stage3_20261125'),('stage2-20261123','stage3-20261125'),('Stage2_20261123','Stage3_20261125')]
 def only(s,ed):return [(a,b) for a,b in ed if a in s.read_text(encoding='utf-8')]
 P=S/'pipeline';P.mkdir()
 for p in (OLD/'pipeline').iterdir():
  if not p.is_file() or p.suffix not in ['.py','.txt']:continue
  ed=only(p,common)
  if p.name=='config.py':ed+=[("['stage']==2","['stage']==3")]
  if p.name=='entry_guard.py':ed+=[("f['stage']==2 and f['stage3_authorized'] is False","f['stage']==3 and f['additional_stage_authorized'] is False"),('STAGE2_AUTHORIZATION','STAGE3_AUTHORIZATION'),("auth['authorized_stage']==2","auth['authorized_stage']==3")]
  if p.name in ['acquire.py','catalog_adapter.py']:ed+=only(p,[('ID_OOD_STAGE2','ID_OOD_STAGE3'),('id-ood-stage2-catalog','id-ood-stage3-catalog')])
  if p.name=='freeze.py':ed+=only(p,[('stage-2','stage-3'),('No stage 3 dispatch.','Final authorized stage; no further collection.')])
  if p.name=='summarize.py':ed+=only(p,[('STAGE1_RESULTS_WRITTEN','STAGE3_RESULTS_WRITTEN'),('第二阶段','第三阶段'),('第二、三阶段仅登记，未授权且未派发。','本轮为最终授权的第三阶段；完成后停止，不追加阶段。')])
  derive(p,P/p.name,ed)
 for n in ['DIRECT_PROMPT.txt','ISOLATION_POLICY.json','SCORING_RULES_FROZEN.md','RULE_FREEZE.json','METHOD_BINDINGS.json']:derive(OLD/n,S/n)
 for n in ['remote_stage2.py','freeze_membership.py','auto_continue.py']:
  p=OLD/n;ed=only(p,common+[('remote_stage2','remote_stage3'),('Stage-2','Stage-3'),("['stage']==2","['stage']==3"),("['stage']!=2","['stage']!=3"),("'stage':2","'stage':3"),("'stage': 2","'stage': 3"),("'stage3':'NOT_DISPATCHED'","'additional_stage':'NOT_AUTHORIZED'"),('stage2_and_cumulative_tables','stage3_and_final_tables'),('CUMULATIVE_STAGE1_STAGE2_RESULTS.md','FINAL_THREE_STAGE_RESULTS.md'),('STAGE2_RESULTS.md','STAGE3_RESULTS.md')])
  if n=='freeze_membership.py':
   ed += [("sys.path.insert(0,str(D/'auth_resume_01'))\nimport auth_recovery\nauth_recovery.install() # Same reviewed original-401 disposition used for collection recovery.\n",'')]
  derive(p,S/('remote_stage3.py' if n=='remote_stage2.py' else n),ed)
 put(S/'engineering/SOURCE_DERIVATION.json',origins)
 print('DERIVED_STAGE3_NO_DISPATCH',len(slots))
if __name__=='__main__':main()
