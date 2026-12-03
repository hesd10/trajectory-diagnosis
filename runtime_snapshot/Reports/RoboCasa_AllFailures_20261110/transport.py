"""Existing official subscription API, explicit isolation, accounting only. No credentials handled."""
import base64,json,pathlib,queue,sys,time
from common import B,ROOT,read,put,sha,now
sys.path.insert(0,str(ROOT/'p1/code'))
from s1_subscription_transport import OfficialCodex
FEATURES={k:False for k in ('multi_agent','multi_agent_v2','multi_agent_v2_dynamic_tools','code_mode','code_mode_host','code_mode_only','shell_tool','unified_exec','view_image','apps','plugins','browser_use','browser_use_external','computer_use','memories','goals','hooks','image_generation','skill_search','skill_mcp_dependency_install','remote_plugin','tool_suggest','unbounded_connection_retries','sleep_tool')}
FORBIDDEN={'subAgentActivity','collabAgentToolCall','commandExecution','mcpToolCall','webSearch','fileChange'}
class Client(OfficialCodex):
 def __init__(self,out,cwd,effort='high'):
  self.effort=effort;self.active=None;self.tid=None;self.terminals={}
  super().__init__(out,cwd);put(out/'PROCESS.json',{'pid':self.proc.pid,'utc':now()})
 def record(self,direction,obj):
  def pack(x):
   if isinstance(x,dict):return {k:pack(v) for k,v in x.items()}
   if isinstance(x,list):return [pack(v) for v in x]
   if isinstance(x,str) and x.startswith('data:image/png;base64,'):
    data=base64.b64decode(x.split(',',1)[1],validate=True);import hashlib
    h=hashlib.sha256(data).hexdigest();p=self.output/'delivered_images'/f'{h}.png';p.parent.mkdir(exist_ok=True)
    if not p.exists():p.write_bytes(data)
    assert sha(p)==h
    return {'image_file':str(p.relative_to(self.output)),'sha256':h,'original_url_sha256':hashlib.sha256(x.encode()).hexdigest()}
   return x
  self.log.write(json.dumps({'elapsed_s':time.monotonic()-self.started,'direction':direction,'message':pack(obj)},ensure_ascii=False)+'\n');self.log.flush()
  if direction=='receive':
   m=obj.get('method');p=obj.get('params',{})
   if m=='turn/started':self.active=p['turn']['id'];self.tid=p['threadId']
   if m=='turn/completed':
    self.terminals[p['turn']['id']]=p
    target=self.output/('terminal_'+p['turn']['id']+'.json')
    if not target.exists():put(target,p)
   if m in {'item/agentMessage/delta','thread/tokenUsage/updated'}:
    with (self.output/('STREAM.jsonl' if m.startswith('item') else 'USAGE_EVENTS.jsonl')).open('a',encoding='utf-8') as f:f.write(json.dumps(p,ensure_ascii=False)+'\n')
 def receive(self,timeout=1,private=False):
  obj=super().receive(timeout,private)
  if obj.get('method')=='model/rerouted' or obj.get('params',{}).get('item',{}).get('type') in FORBIDDEN:raise RuntimeError('ISOLATION_VIOLATION')
  return obj
 def new_thread(self,prompt,tools):
  r=self.rpc('thread/start',{'model':'gpt-6-astra','modelProvider':'openai','allowProviderModelFallback':False,'cwd':str(self.cwd),'environments':[],'runtimeWorkspaceRoots':[],'selectedCapabilityRoots':[],'ephemeral':False,'dynamicTools':tools,'baseInstructions':prompt,'developerInstructions':'','approvalPolicy':'never','approvalsReviewer':'user','sandbox':'read-only','config':{'model_reasoning_effort':self.effort,'features':FEATURES,'agents':{'max_depth':0,'max_concurrent_threads_per_session':1},'project_doc_max_bytes':0,'memories':{'use_memories':False,'generate_memories':False}},'experimentalRawEvents':False})
  put(self.output/'thread_start.json',r);t=r['thread'];policy=read(B/'ISOLATION_POLICY.json')
  assert r['model']=='gpt-6-astra' and r['reasoningEffort']==self.effort
  assert not t.get('forkedFromId') and not t.get('parentThreadId') and t.get('turns')==[]
  assert r.get('instructionSources')==[policy['global_agents_path']] and sha(pathlib.Path(policy['global_agents_path']))==policy['global_agents_sha256']
  assert r.get('runtimeWorkspaceRoots')==[] and t.get('environments')==[] and r.get('approvalPolicy')=='never' and r.get('sandbox')=={'type':'readOnly','networkAccess':False}
  features=self.rpc('experimentalFeature/list',{'threadId':t['id'],'limit':500});put(self.output/'EFFECTIVE_FEATURES.json',features)
  actual={x['name']:x['enabled'] for x in features['data']}
  assert not features.get('nextCursor') and all(actual.get(k) is False for k in set(FEATURES)-{'unified_exec'})
  self.tid=t['id'];return self.tid
 def turn(self,tid,inputs,tool_handler=None,timeout_s=2400):
  # Same high generation setting as the original transport. Reviewer uses the existing xhigh runner.
  assert self.effort=='high'
  try:return super().turn(tid,inputs,tool_handler,timeout_s)
  except Exception:
   if self.active and self.active not in self.terminals:
    put(self.output/('interrupt_'+self.active+'.json'),{'reason':'execution exception or finite timeout; not token-triggered','utc':now()})
    try:self.rpc('turn/interrupt',{'threadId':tid,'turnId':self.active})
    except Exception:pass
    end=time.monotonic()+45
    while self.active not in self.terminals and time.monotonic()<end:
     try:self.receive()
     except queue.Empty:continue
     except Exception:break
   raise
 def close(self):
  if getattr(self,'proc',None) is not None:
   if self.proc.poll() is None:
    self.proc.terminate()
    try:self.proc.wait(timeout=10)
    except Exception:self.proc.kill();self.proc.wait(timeout=10)
   if not (self.output/'PROCESS_EXIT.json').exists():put(self.output/'PROCESS_EXIT.json',{'pid':self.proc.pid,'exited':self.proc.poll() is not None,'returncode':self.proc.poll(),'utc':now()})
  for n in ['stderr','log']:
   f=getattr(self,n,None)
   if f and not f.closed:f.close()
