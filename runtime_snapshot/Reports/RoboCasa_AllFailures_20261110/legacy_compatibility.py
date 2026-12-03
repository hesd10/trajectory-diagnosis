"""Exact-input reuse test for old REFLECT stages; no semantic quality selection."""
from common import *
import copy

def candidates():
 old=ROOT/'Reports/RoboCasa_Additional7_20261030';full={r['execution_id']:r for r in read(B/'FULL_MANIFEST.json')['cases']}
 rows=[]
 for base in sorted((old/'baseline_inputs').iterdir()):
  l=read(base/'INPUT_LOCK.json');eid=l['execution_id']
  if eid not in full or full[eid]['action']!='CURRENT_PROTOCOL_GENERATION':continue
  ps=[p.parent for p in (ROOT/'p1/runs/robocasa-additional7-20261030/reflect'/base.name).glob('*/RESULT_LOCK.json') if read(p).get('status')=='COMPLETE']
  assert len(ps)==1,'Ambiguous historical version; no score-based selection'
  rows.append({'case_id':full[eid]['case_id'],'execution_id':eid,'old_base':str(base.relative_to(ROOT)),'source':str(ps[0].relative_to(ROOT)),'source_lock':sha(ps[0]/'RESULT_LOCK.json'),'historical_case_id':base.name})
 return rows

def check(row,p):
 import generate_baseline as g
 c=next(x for x in read(B/'LEGACY_REFLECT_CANDIDATES.json') if x['case_id']==row['case_id'])
 assert c['execution_id']==row['execution_id'] and p.resolve()==(ROOT/c['source']).resolve()
 assert verify_lock(p)['status']=='COMPLETE' and sha(p/'RESULT_LOCK.json')==c['source_lock']
 oldbase=ROOT/c['old_base'];assert read(oldbase/'INPUT_LOCK.json')['execution_id']==row['execution_id']
 assert read(p/'CLAIM.json')['input_lock_sha256']==sha(oldbase/'INPUT_LOCK.json')
 old=read(oldbase/'bundle.json');new=read(B/'base_inputs'/row['case_id']/'bundle.json')
 a=copy.deepcopy(old);b=copy.deepcopy(new);a.pop('case_id',None);b.pop('case_id',None)
 if a!=b:return False,'original base package differs beyond coordinator case alias'
 diagnosis=read(p/'DIAGNOSIS.json');summary=diagnosis['hierarchy'];allowed={r['id'] for r in new['records']};g.V.validate_summary(summary,allowed)
 def call_matches(name,prompt,expected=None):
  q=p/name;receipt=read(q/'thread_start.json')
  if receipt['model']!='gpt-6-astra' or receipt['reasoningEffort']!='high':return False
  if read(q/'TERMINAL.json')['turn']['status']!='completed' or not read(q/'PROCESS_EXIT.json')['exited']:return False
  if (q/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')!=g.P.BASE+prompt:return False
  inp=list(q.glob('turn_input_*.json'))
  if len(inp)!=1:return False
  if expected is not None:
   got=read(inp[0])['input']
   if len(got)!=1 or json.loads(got[0]['text'])!=expected:return False
  return g.V.parse((q/'RAW.txt').read_text(encoding='utf-8'))==read(q/'OUTPUT.json')
 if not call_matches('call_00_summary',g.P.SUMMARY):return False,'summary prompt/model/terminal differs'
 if summary!=read(p/'call_00_summary/OUTPUT.json'):return False,'aggregate summary does not equal original stage output'
 import pilot
 inputs=list((p/'call_00_summary').glob('turn_input_*.json'));actual=read(inputs[0])['input'];expected=pilot.base_items(row)
 if actual and expected and actual[0].get('type')==expected[0].get('type')=='text':
  am=json.loads(actual[0]['text']);em=json.loads(expected[0]['text'])
  am.get('metadata',{}).pop('case_id',None);em.get('metadata',{}).pop('case_id',None)
  if am!=em:return False,'actual summary input metadata/raw records differ'
  actual[0]=expected[0]
 if actual!=expected:return False,'actual summary image/text input differs'
 verified=[];failed=None
 for i,goal in enumerate(summary['subgoals']):
  sourceids=set(goal.get('end_refs',[])+goal.get('plan_refs',[]))
  context={'task':new['task_language'],'goal':goal,'source_records':[g.V.wire_record(r) for r in new['records'] if r['id'] in sourceids],'sensory_observations':[s for s in summary['sensory_input'] if sourceids.intersection(s.get('refs',[]))]}
  if not call_matches(f'call_{i+1:02d}_verify',g.P.VERIFY,context):return False,'verification input/prompt differs'
  v=diagnosis['verification'][i];g.V.validate_verifier(v,goal,allowed);verified.append(v)
  if v!=read(p/f'call_{i+1:02d}_verify/OUTPUT.json'):return False,'aggregate verification does not equal original stage output'
  if v['status']=='NO':failed=goal;break
 branch='EXECUTION' if failed else ('PLANNING' if all(v['status']=='YES' for v in verified) else 'UNRESOLVED')
 selected=summary
 if failed:selected,_=g.V.execution_context(summary,failed,new['records'])
 expected={'branch':branch,'task':new['task_language'],'verification':verified,'summary':selected}
 if not call_matches(f'call_{len(verified)+1:02d}_explain',g.P.EXPLAIN,expected):return False,'current native-time filtered explanation input differs'
 if len(verified)!=len(diagnosis['verification']):return False,'aggregate verification count differs'
 if diagnosis['explanation']!=read(p/f'call_{len(verified)+1:02d}_explain/OUTPUT.json'):return False,'aggregate explanation does not equal original stage output'
 g.V.validate_final(diagnosis['explanation'],branch,allowed)
 return True,'Original bundle, model/effort, prompts, subgoal sequence and current native-boundary explanation input agree; no quality read.'

if __name__=='__main__':
 p=B/'LEGACY_REFLECT_CANDIDATES.json';d=candidates()
 if p.exists():assert read(p)==d
 else:put(p,d)
 print('LEGACY_REFLECT_CANDIDATES',len(d))
