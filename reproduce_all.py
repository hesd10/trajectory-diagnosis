"""Offline reproduction of archived judgments and intervention measurements.
No model calls, new semantic decisions, robot simulation, or network access.
"""
from pathlib import Path
import argparse,collections,csv,io,json,runpy,statistics,sys
ROOT=Path(__file__).resolve().parent
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def csvout(p,rs):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--packages',type=Path);ap.add_argument('--with-evidence',action='store_true');a=ap.parse_args()
 saved=sys.argv
 for n in ['reproduce.py','reproduce_additional.py']:
  sys.argv=[n];runpy.run_path(str(ROOT/n),run_name='__main__')
 sys.argv=saved
 out=ROOT/'results';d=read(out/'reproduced_results.json');tables=out/'tables';tables.mkdir(exist_ok=True)
 col=read(ROOT/'data/formal/collection288.json');assert len(col)==288 and sum(x['success'] for x in col)==95
 scope=[];formal=rows(ROOT/'data/formal/all_events.csv')
 for group in ['ID','OOD','ALL']:
  r=[x for x in col if group=='ALL' or x['group']==group];f=[x for x in r if not x['success']]
  ev=[x for x in formal if (group=='ALL' or x['group']==group) and x['method']=='direct' and x['common_assessable'].lower()=='true']
  scope.append({'group':group,'collected_tasks':len({x['task'] for x in r}),'collected_runs':len(r),'failure_tasks':len({x['task'] for x in f}),'failure_runs':len(f),'MAIN':sum(x['dimension']=='MAIN' for x in ev),'LOCAL':sum(x['dimension']=='LOCAL' for x in ev)})
 csvout(tables/'table01_scope.csv',scope)
 agg=[]
 for r in d['formal_aggregates']:
  agg.append({**{k:r[k] for k in ['group','stratum','method']},'MAIN_percent':r['MAIN']['task_equal_percent'],'LOCAL_percent':r['LOCAL']['task_equal_percent'],'factual_error_cases':r['CONTRADICTED_executions'],'unsupported_claim_cases':r['UNSUPPORTED_DEFINITE_executions']})
 csvout(tables/'tables02_06_formal.csv',agg);csvout(tables/'table10_human_ai.csv',d['earlier_human_reference_comparison'])
 csvout(tables/'table11_cost.csv',[{'method':k,**v} for k,v in d['recorded_costs'].items()])
 dev=read(ROOT/'data/development/REMOTE_TERMINALS.json');by=collections.defaultdict(list)
 for x in dev:by[x['result']['task_name']].append(x['result']['success'])
 rate=statistics.mean(statistics.mean(v) for v in by.values());assert len(dev)==340 and len(by)==50 and abs(rate-.412)<1e-12
 csvout(tables/'table12_archived_success.csv',[{'task':k,'executions':len(v),'success':sum(v),'success_fraction':statistics.mean(v)} for k,v in sorted(by.items())])
 extra=read(out/'additional_checks.json');csvout(tables/'table13_selection.csv',extra['validation24']);csvout(tables/'appendixB_shared_draft.csv',extra['shared_draft'])
 o1=rows(ROOT/'data/interventions/o1_paired.csv');rg=rows(ROOT/'data/interventions/o5_online_exposure.csv')
 progress={'pairs':len(o1),'control_success':sum(x['control_success']=='True' for x in o1),'treatment_success':sum(x['treatment_success']=='True' for x in o1)}
 assert progress=={'pairs':12,'control_success':5,'treatment_success':6}
 follow=[x for x in o1 if x['study_id']=='O1_STAGE1'];assert len(follow)==4
 assert sum(x['control_success']=='True' for x in follow)==sum(x['treatment_success']=='True' for x in follow)==1
 residual={'episodes':len(rg),'delegations':sum(int(x['actual_vla_delegations']) for x in rg),'submitted':sum(int(x['rg_submitted']) for x in rg),'residual_delivered':sum(int(x['residual_delivered']) for x in rg)}
 assert residual=={'episodes':8,'delegations':106,'submitted':0,'residual_delivered':0}
 residual['completion_by_arm']={arm:{'episodes':sum(x['arm']==arm for x in rg),'successes':sum(x['arm']==arm and x['episode_success']=='True' for x in rg)} for arm in ['full','residual']}
 assert residual['completion_by_arm']=={'full':{'episodes':4,'successes':1},'residual':{'episodes':4,'successes':0}}
 from locked_probe import load_locked_probe,completion_counts
 locked_probe=load_locked_probe(ROOT)
 evidence={'status':'NOT_REQUESTED_USE_WITH_EVIDENCE'}
 if a.with_evidence:
  from release_data import DataStore
  import numpy as np
  store=DataStore(ROOT,a.packages);pairs=[];placements=[]
  for u in range(8):
   final=store.json('interventions',f'probe/evidence/u{u:02d}/FINAL.json');prog=final['progress']
   if u in [0,1,4,5]:placed=bool(prog['lemon_in_cup'])
   else:placed=bool(prog.get('sausages_in_plate1',0) or prog.get('sausages_in_plate2',0))
   placements.append({'unit':u,'requested_object_placement':placed})
  for first in range(0,8,2):
   aa=[np.load(io.BytesIO(store.bytes('interventions',f'probe/arrays/u{u:02d}/predict_00_input.npz')),allow_pickle=False) for u in [first,first+1]]
   keys=[k for k in aa[0].files if k!='annotation.human.task_description'];assert len(keys)==8
   assert all(np.array_equal(aa[0][k],aa[1][k]) for k in keys)
   bb=[np.load(io.BytesIO(store.bytes('interventions',f'probe/arrays/u{u:02d}/predict_00_output.npz')),allow_pickle=False) for u in [first,first+1]]
   changed=any(not np.array_equal(bb[0][k],bb[1][k]) for k in bb[0].files)
   first_step_changed=any(not np.array_equal(bb[0][k][0,0],bb[1][k][0,0]) for k in bb[0].files)
   pairs.append({'pair':first//2,'initial_nonlanguage_arrays_equal':True,'first_prediction_changed':changed,'first_predicted_action_step_changed':first_step_changed,'languages':[str(x['annotation.human.task_description'][0]) for x in aa]})
   for x in aa+bb:x.close()
  assert all(x['first_prediction_changed'] and x['first_predicted_action_step_changed'] for x in pairs) and not any(x['requested_object_placement'] for x in placements)
  assert pairs==locked_probe['probe_pairs'] and placements==locked_probe['placements'],'Current evidence differs from locked measurements'
  assert completion_counts(placements,locked_probe['arm_by_unit'])==locked_probe['completion_by_arm']
  evidence={'status':'PASS','probe_pairs':pairs,'placements':placements};store.close()
 result={'progress_checks':progress,'followup':{'pairs':4,'successes':[1,1],'note':'These four pairs are a subset of the combined twelve, not an additional independent twelve-pair sample.'},'rg':residual,'probe_locked_results':locked_probe,'probe_original_arrays':evidence,'development_task_equal_success':rate}
 (out/'intervention_and_scope_checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print('PASS: formal/human/selection/shared-draft tables, collection scope, 340 outcomes, O1/RG counters; probe:',evidence['status'])
 runpy.run_path(str(ROOT/'export_table_fragments.py'),run_name='__main__')
 import render_figures
 render_figures.main()
 if a.with_evidence:
  import verify_evidence
  verify_evidence.main(a.packages)
  import verify_cost_receipts
  verify_cost_receipts.main(a.packages)
if __name__=='__main__':main()
