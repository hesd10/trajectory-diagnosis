import sys,pathlib,importlib.util,copy,json,contextlib,queue
from unittest.mock import patch
sys.dont_write_bytecode=True
B=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(B))
import resume_e10 as r
w=r.w;results=[]
def test(name,fn):
 try:fn();results.append({'name':name,'status':'PASS'})
 except Exception as e:results.append({'name':name,'status':'FAIL','error':type(e).__name__+': '+str(e)})
def reject(fn):
 try:fn()
 except AssertionError:return
 raise AssertionError('Unsafe recovery accepted')
t=w.read(r.OLD/'TERMINAL.json');tid=t['threadId'];policy=w.read(w.FORMAL/'ISOLATION_POLICY.json')
base={'thread':{'id':tid,'status':{'type':'idle'},'environments':[]},'model':'gpt-6-astra','reasoningEffort':'xhigh','instructionSources':[policy['global_agents_path']],'runtimeWorkspaceRoots':[],'approvalPolicy':'never','sandbox':{'type':'readOnly','networkAccess':False}}
class Fake(r.ContinuedReviewer):
 def __init__(self,mutation=None):self.output=B;self.cwd=B/'inputs/score/E10';self.calls=[];self.mutation=mutation
 def rpc(self,m,p,private=False):
  self.calls.append((m,copy.deepcopy(p)))
  if m=='thread/read':d=copy.deepcopy(base)
  elif m=='thread/turns/list':d={'data':[{'id':t['turn']['id'],'status':'failed'}]}
  elif m=='thread/resume':d=copy.deepcopy(base)
  elif m=='experimentalFeature/list':d={'data':[{'name':k,'enabled':False} for k in w.review.FEATURES]}
  else:raise AssertionError('Unexpected method: '+m)
  if self.mutation:self.mutation(m,d)
  return d

def valid_resume():
 c=Fake()
 with patch.object(w,'put',lambda *a:None):assert c.resume_original(t,'unchanged prompt')==tid
 assert [m for m,p in c.calls]==['thread/read','thread/turns/list','thread/resume','experimentalFeature/list']
 p=c.calls[2][1];assert p['threadId']==tid and p['baseInstructions']=='unchanged prompt' and p['model']=='gpt-6-astra'
 assert 'input' not in p and 'dynamicTools' not in p
 return c
def invalid(mutate):
 c=Fake(mutate)
 with patch.object(w,'put',lambda *a:None):reject(lambda:c.resume_original(t,'unchanged prompt'))
 assert not any(m in {'thread/start','turn/start'} for m,p in c.calls)
test('actual_failed_attempt_lock_input_and_frozen_version',r.old_failure)
test('valid_resume_same_thread_only_no_fresh_context',valid_resume)
for name,method,fn in [
 ('active_thread','thread/read',lambda d:d['thread']['status'].update(type='active')),
 ('changed_latest_turn','thread/turns/list',lambda d:d['data'][0].update(id='new-turn')),
 ('latest_turn_not_failed','thread/turns/list',lambda d:d['data'][0].update(status='inProgress')),
 ('wrong_model','thread/resume',lambda d:d.update(model='other')),
 ('wrong_effort','thread/resume',lambda d:d.update(reasoningEffort='high')),
 ('forked_thread','thread/resume',lambda d:d['thread'].update(forkedFromId='parent')),
 ('changed_thread_id','thread/resume',lambda d:d['thread'].update(id='different')),
 ('unexpected_workspace','thread/resume',lambda d:d.update(runtimeWorkspaceRoots=['private'])),
 ('enabled_capability','experimentalFeature/list',lambda d:d['data'][0].update(enabled=True))]:
 test('reject_'+name,lambda method=method,fn=fn:invalid(lambda m,d:fn(d) if m==method else None))
def duplicate():
 with patch.object(r,'old_failure',lambda:t),patch.object(r,'OUT',B),patch.object(w.review,'exclusive',lambda p:contextlib.nullcontext()),patch.object(w,'module',side_effect=AssertionError('transport must not initialize')) as init:
  reject(r.main);assert init.call_count==0
test('existing_output_prevents_transport_or_dispatch',duplicate)
def input_only():
 c=r.ContinuedReviewer.__new__(r.ContinuedReviewer);c.output=B;seen=[]
 params={'threadId':tid,'input':[{'type':'text','text':'WOULD HAVE REPEATED INITIAL'}],'model':'gpt-6-astra','effort':'xhigh'}
 with patch.object(w,'put',lambda *a:None),patch.object(w.review.Reviewer,'rpc',lambda self,m,p,private=False:seen.append((m,p))):c.rpc('turn/start',params)
 assert params['input'][0]['text']=='WOULD HAVE REPEATED INITIAL'
 p=seen[0][1];assert p['threadId']==tid and p['input']==[{'type':'text','text':r.NOTE}] and p['model']=='gpt-6-astra' and p['effort']=='xhigh'
 assert 'R01' not in r.NOTE and 'mapping' not in r.NOTE
 assert len(p['input'])==1
test('continuation_input_only_neutral_note_same_thread',input_only)
def cumulative_usage():
 c=w.review.OfficialCodex.__new__(w.review.OfficialCodex);c.pending=queue.Queue();c.usage={tid:{'total':{'totalTokens':100}}};c.record=lambda *args:None
 c.pending.put({'method':'thread/tokenUsage/updated','params':{'threadId':tid,'tokenUsage':{'total':{'totalTokens':125}}}})
 c.receive();assert len(c.usage)==1 and c.usage[tid]['total']['totalTokens']==125
 src=(B/'resume_e10.py').read_text(encoding='utf8');assert "client.usage=copy.deepcopy(w.read(OLD/'USAGE.json')['threads'])" in src
 assert 'do not add old total to resumed total' in src
test('same_thread_cumulative_usage_replaces_not_adds',cumulative_usage)
def path_fix():
 src=(B/'resume_e10.py').read_text(encoding='utf8');assert 'relative_to(ROOT)' not in src and src.count('relative_to(w.ROOT)')==2
 for p in [r.OLD,r.OUT]:assert str(p.relative_to(w.ROOT))
test('completion_index_paths_resolve',path_fix)
print(json.dumps(results,indent=2));(B/'ENGINEERING_RECOVERY_TEST_RESULTS.json').write_text(json.dumps(results,indent=2),encoding='utf8')
assert all(x['status']=='PASS' for x in results)
