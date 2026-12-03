"""Fixed-scope quota recovery: Q07 fixed L3/L4, Q08 reference; no completed inference repeats."""
import sys,time,copy,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
sys.path.insert(0,str(BASE/'repairs/q03_native_boundary_v1'))
import recovery as PREVIOUS
from common import *
import controller,pilot,evaluate,materials,transport,review
OLD_GEN=pilot.generation
OLD_EVAL=evaluate.run

def verify_version():
 PREVIOUS.verify_version()
 f=read(HERE/'FREEZE.json')
 assert sha(HERE/'FREEZE.json')==read(HERE/'FREEZE.lock.json')['sha256']
 for name,h in f['files'].items():assert sha(HERE/name)==h,'Recovery code changed'
 for rel,h in f['original_locks'].items():assert sha(ROOT/rel)==h,'Original failed lock changed'

def old_path(kind,cid):return RUNROOT/kind/cid/'attempt_01'
def new_path(kind,cid):return RUNROOT/kind/cid/'attempt_resume_01'

def assert_old_failure(kind,cid):
 assert (kind,cid) in [('fixed','Q07'),('reference','Q08')]
 p=old_path(kind,cid);assert verify_lock(p)['status']=='INCOMPLETE'
 terminal=read(p/('L3_TERMINAL.json' if kind=='fixed' else 'TERMINAL.json'))
 t=terminal['turn'];assert t['status']=='failed' and t['error']['codexErrorInfo']=='usageLimitExceeded'
 assert not t.get('items'),'Unexpected failed-turn content; reconcile instead of resending'
 assert read(p/'PROCESS_EXIT.json')['exited'] is True
 if kind=='fixed':
  assert list(read(p/'PARTIAL_STAGES.json'))==['L1','L2']
  assert not (p/'L4_TERMINAL.json').exists()
  assert (p/'L3_RAW.md').read_text(encoding='utf-8')==''
  for s in ['L1','L2']:assert read(p/f'{s}_TERMINAL.json')['turn']['status']=='completed'
 else:assert not (p/'RAW_REVIEW.md').read_text(encoding='utf-8').strip()
 return terminal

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

class ReferenceRetry(review.Reviewer):
 def new_thread(self,prompt):
  check_remote_terminal(self,assert_old_failure('reference','Q08'))
  return super().new_thread(prompt)

def restore_session(row,out,old):
 session=pilot.session_for(row['entry']['case'],out);pilot.install_base_access(session,row,'fixed')
 questions=read(old/'QUESTION_LEDGER.json');stages=read(old/'PARTIAL_STAGES.json')
 # Revalidate existing structures offline using the original contract; no generation or rewording.
 session.questions=copy.deepcopy(questions)
 for stage,answer in stages.items():session.submit(stage,copy.deepcopy(answer))
 assert session.outputs==stages and session.questions==questions and session.stage=='L3'
 assert all(e in session.adapter.delivered for q in questions.values() for e in q['evidence_refs'])
 session.journal.record('resumed_locked_stages',source_lock_sha256=sha(old/'RESULT_LOCK.json'),stages=['L1','L2'],original_journal_sha256=sha(old/'journal/access_and_chain.jsonl'))
 return session

def resume_fixed(row):
 verify_version();old=old_path('fixed','Q07');out=new_path('fixed','Q07')
 if out.exists():
  assert verify_lock(out)['status']=='COMPLETE','Existing incomplete recovery; reconcile, no redispatch'
  return
 terminal=assert_old_failure('fixed','Q07')
 assert not controller.unknown_dispatches(),'Unknown in-flight request'
 pilot.base(row);out.mkdir(parents=True,exist_ok=False)
 client=None;session=None;status='INCOMPLETE';error=None;start=time.monotonic()
 old_elapsed=read(old/'EXECUTION.json')['elapsed_s']
 try:
  reuse=[]
  for name in ['L1_RAW.md','L2_RAW.md','L1_COST.json','L2_COST.json','L1_TERMINAL.json','L2_TERMINAL.json']:
   shutil.copyfile(old/name,out/name);assert sha(old/name)==sha(out/name);reuse.append({'source':str((old/name).relative_to(ROOT)),'sha256':sha(old/name)})
  put(out/'REUSED_STAGES.json',{'source_lock_sha256':sha(old/'RESULT_LOCK.json'),'files':reuse,'prior_failed_stage':'L3','new_stages':['L3','L4']})
  session=restore_session(row,out,old);binding=pilot.SubscriptionBinding(session,out/'tool_evidence')
  prompt=(old/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')
  assert pilot.workflow_instructions(session,'fixed')==prompt,'Original prompt changed'
  write(out/'MODEL_INSTRUCTIONS.md',prompt);put(out/'CLAIM.json',{'utc':now(),'case':'Q07','scope':'resume original Thread; L3/L4 only','freeze_sha256':sha(HERE/'FREEZE.json')})
  cwd=out/'empty_workspace';cwd.mkdir();client=ContinuedClient.__new__(ContinuedClient);client.__init__(out,cwd)
  client.usage=copy.deepcopy(read(old/'USAGE.json')['threads'])
  tid=client.resume_original(terminal,prompt)
  while session.stage!='complete':
   stage=session.stage;assert stage in ['L3','L4'];binding.turn_stage=stage
   inputs=[{'type':'text','text':f'Complete and submit {stage} only, in English. Preserve the established evidence, uncertainty, attribution and question-ledger contract. End this turn after submission. Case key: '+row['execution_id']}]
   put(out/f'DISPATCH_{stage}.json',{'thread':tid,'stage':stage,'utc':now()});started=time.monotonic()
   done=client.turn(tid,inputs,binding.call,timeout_s=2400)
   put(out/f'{stage}_TERMINAL.json',done);write(out/f'{stage}_RAW.md','\n\n'.join(i['text'] for i in done['turn'].get('items',[]) if i.get('type')=='agentMessage'))
   put(out/f'{stage}_COST.json',{**pilot.usage(client),'stage_elapsed_s':time.monotonic()-started,'prefix_elapsed_s':old_elapsed+time.monotonic()-start,'includes_prior_failed_attempt_duration':True})
   assert done['turn']['status']=='completed' and stage in session.outputs,'Incomplete resumed workflow stage'
   put(out/('PRE_L4.json' if stage=='L3' else 'POST_L4.json'),{'stages':copy.deepcopy(session.outputs),'question_ledger':copy.deepcopy(session.questions),'delivered_evidence':copy.deepcopy(session.adapter.delivered),'revision_policy':'Earlier text retained. Only explicitly linked later revisions supersede; hypotheses remain conditional.'})
  status='COMPLETE'
 except Exception as e:error={'type':type(e).__name__,'message':str(e)};raise
 finally:
  if client:client.close()
  put(out/'USAGE.json',pilot.usage(client));put(out/'EXECUTION.json',{'status':status,'error':error,'elapsed_s':old_elapsed+time.monotonic()-start,'recovery_elapsed_s':time.monotonic()-start,'thread':getattr(client,'tid',None),'confirmed_turn_terminals':getattr(client,'terminals',{}),'elapsed_policy':'Original attempt active duration plus recovery; stopped waiting excluded'})
  if session:put(out/'PARTIAL_STAGES.json',session.outputs);put(out/'QUESTION_LEDGER.json',session.questions)
  lock(out,status);verify_lock(old)
  print(json.dumps({'case':'Q07','method':'fixed','recovery':status,'error':error}),flush=True)

def result_path(cid,kind):
 if (cid,kind)==('Q07','fixed'):
  p=new_path(kind,cid)
  if (p/'RESULT_LOCK.json').exists() and verify_lock(p)['status']=='COMPLETE':return p
 return PREVIOUS.result_path(cid,kind)

def generation(row,method):
 verify_version()
 return resume_fixed(row) if row['case_id']=='Q07' and method=='fixed' else OLD_GEN(row,method)

def evaluation(row,phase):
 verify_version()
 if row['case_id']=='Q08' and phase=='reference':
  assert_old_failure('reference','Q08')
  return module('quota_q08_reference',HERE/'evaluate_q08.py').run(row,phase)
 return OLD_EVAL(row,phase)

def main():
 verify_version();PREVIOUS.install()
 prior_outcome=materials.outcome
 def outcome(row,kind):
  if row['case_id']=='Q07' and kind=='fixed':
   p=result_path('Q07','fixed');assert verify_lock(p)['status']=='COMPLETE';return p
  return prior_outcome(row,kind)
 materials.outcome=outcome;pilot.generation=generation;evaluate.run=evaluation
 sys.modules['summarize']=module('quota_summary',HERE/'summarize_resume.py')
 controller.main()
 module('quota_package',BASE/'repairs/q03_native_boundary_v1/package_resume.py').main()

if __name__=='__main__':main()
