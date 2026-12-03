from common import *
from pathlib import Path
import transport
BASE=B

def check_remote_terminal(client,terminal):
 tid=terminal['threadId'];old=terminal['turn']
 pre=client.rpc('thread/read',{'threadId':tid,'includeTurns':False});put(client.output/'PRE_RESUME.json',pre)
 assert pre['thread']['id']==tid and pre['thread']['status']['type'] in ['idle','notLoaded'],'Original Thread active or unknown'
 turns=client.rpc('thread/turns/list',{'threadId':tid,'limit':2,'sortDirection':'desc','itemsView':'notLoaded'});put(client.output/'PRE_TURNS.json',turns)
 latest=turns['data'][0]
 assert latest['id']==old['id'] and latest['status']=='failed','Original latest turn changed; no redispatch'
 return tid

class ContinuedClient(transport.Client):
 def resume_original(self,terminal,prompt):
  tid=check_remote_terminal(self,terminal)
  result=self.rpc('thread/resume',{'threadId':tid,'excludeTurns':True,'model':'gpt-6-astra','modelProvider':'openai','cwd':str(self.cwd),'runtimeWorkspaceRoots':[],'approvalPolicy':'never','approvalsReviewer':'user','sandbox':'read-only','baseInstructions':prompt,'developerInstructions':'','config':{'model_reasoning_effort':'high','features':transport.FEATURES,'agents':{'max_depth':0,'max_concurrent_threads_per_session':1},'project_doc_max_bytes':0,'memories':{'use_memories':False,'generate_memories':False}}})
  put(self.output/'thread_resume.json',result);t=result['thread'];policy=read(BASE/'ISOLATION_POLICY.json')
  assert t['id']==tid and not t.get('forkedFromId') and not t.get('parentThreadId'),'ISOLATION wrong Thread'
  assert result['model']=='gpt-6-astra' and result['reasoningEffort']=='high','ISOLATION model/effort'
  assert result['instructionSources']==[policy['global_agents_path']] and sha(Path(policy['global_agents_path']))==policy['global_agents_sha256'],'ISOLATION instructions'
  assert result['runtimeWorkspaceRoots']==[] and result['approvalPolicy']=='never' and result['sandbox']=={'type':'readOnly','networkAccess':False},'ISOLATION sandbox'
  assert t['environments'] in [[],[{'environmentId':'local','cwd':str(self.cwd),'runtimeWorkspaceRoots':[]}]],'ISOLATION environment'
  features=self.rpc('experimentalFeature/list',{'threadId':tid,'limit':500});put(self.output/'EFFECTIVE_FEATURES.json',features)
  actual={x['name']:x['enabled'] for x in features['data']}
  assert not features.get('nextCursor') and all(actual.get(k) is False for k in set(transport.FEATURES)-{'unified_exec'}),'ISOLATION features'
  self.tid=tid;return tid
