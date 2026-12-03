"""One bounded continuation of E10's confirmed overloaded scoring Thread.
Preserve frozen main runner/failed attempt; no new reviewer and no diagnosis calls.
"""
import sys,copy,os
sys.dont_write_bytecode=True
import workflow as w
B=w.B;RUN=w.RUN;OLD=RUN/'score/E10/attempt_01';OUT=RUN/'score/E10/attempt_resume_01'
NOTE=('The preceding turn terminated with a confirmed serverOverloaded service error while streaming its final answer. '
      'This is a continuation of the SAME assessment, not a new vote or a request to improve scores. '
      'Reuse the original evidence inspections and complete reports already in this thread; preserve the judgments already reached. '
      'Finish the original assignment by returning one complete valid JSON object under the unchanged schema, including all six labels, '
      'critical errors, revisions and limitations. Do not re-investigate already resolved items or change decisions to obtain a different ranking. '
      'Do not treat a partial transmitted JSON as an accepted result. Only inspect a source again if a genuine unresolved gap requires it. '
      'No new method information, reference edits or score feedback is supplied.')
def old_failure():
 w.verify_freeze();assert w.verify_lock(OLD)['status']=='INCOMPLETE'
 t=w.read(OLD/'TERMINAL.json');assert t['turn']['status']=='failed' and t['turn']['error']['codexErrorInfo']=='serverOverloaded'
 assert w.read(OLD/'PROCESS_EXIT.json')['exited'] and not (B/'scores/E10.json').exists()
 assert w.read(OLD/'CLAIM.json')['freeze_sha256']==w.sha(w.FREEZE)
 assert w.read(OLD/'INPUT_HASHES.json')==w.check(B/'inputs/score/E10')
 return t
class ContinuedReviewer(w.review.Reviewer):
 def rpc(self,method,params,private=False):
  if method=='turn/start':
   params=copy.deepcopy(params);params['input']=[{'type':'text','text':NOTE}]
   w.put(self.output/'CONTINUATION_INPUT.json',params)
  return super().rpc(method,params,private)
 def resume_original(self,t,prompt):
  tid=t['threadId'];pre=self.rpc('thread/read',{'threadId':tid,'includeTurns':False});w.put(self.output/'PRE_RESUME.json',pre)
  assert pre['thread']['id']==tid and pre['thread']['status']['type'] in ['idle','notLoaded'],'Thread active or unknown'
  turns=self.rpc('thread/turns/list',{'threadId':tid,'limit':2,'sortDirection':'desc','itemsView':'notLoaded'});w.put(self.output/'PRE_TURNS.json',turns)
  latest=turns['data'][0];assert latest['id']==t['turn']['id'] and latest['status']=='failed','Latest Turn changed; no duplicate dispatch'
  result=self.rpc('thread/resume',{'threadId':tid,'excludeTurns':True,'model':'gpt-6-astra','modelProvider':'openai','cwd':str(self.cwd),'runtimeWorkspaceRoots':[],'approvalPolicy':'never','approvalsReviewer':'user','sandbox':'read-only','baseInstructions':prompt,'developerInstructions':'','config':{'model_reasoning_effort':'xhigh','features':w.review.FEATURES,'agents':{'max_depth':0,'max_concurrent_threads_per_session':1},'project_doc_max_bytes':0,'memories':{'use_memories':False,'generate_memories':False}}})
  w.put(self.output/'thread_resume.json',result);thread=result['thread'];policy=w.read(w.FORMAL/'ISOLATION_POLICY.json')
  assert thread['id']==tid and not thread.get('forkedFromId') and not thread.get('parentThreadId')
  assert result['model']=='gpt-6-astra' and result['reasoningEffort']=='xhigh'
  assert result['instructionSources']==[policy['global_agents_path']] and w.sha(policy['global_agents_path'])==policy['global_agents_sha256']
  assert result['runtimeWorkspaceRoots']==[] and result['approvalPolicy']=='never' and result['sandbox']=={'type':'readOnly','networkAccess':False}
  assert thread['environments'] in [[],[{'environmentId':'local','cwd':str(self.cwd),'runtimeWorkspaceRoots':[]}]]
  features=self.rpc('experimentalFeature/list',{'threadId':tid,'limit':500});w.put(self.output/'EFFECTIVE_FEATURES.json',features)
  actual={x['name']:x['enabled'] for x in features['data']}
  assert not features.get('nextCursor') and all(actual.get(k) is False for k in set(w.review.FEATURES)-{'unified_exec'})
  w.put(self.output/'ISOLATION_RECEIPT.json',{'thread':tid,'same_case_original_independent_context':True,'not_new_judge':True,'model':result['model'],'effort':result['reasoningEffort'],'instructions':result['instructionSources'],'only_dynamic_tool':'case_evidence','original_isolation_receipt_sha256':w.sha(OLD/'ISOLATION_RECEIPT.json')})
  return tid
def main():
 with w.review.exclusive(RUN/'controller.lock'):
  t=old_failure();assert not OUT.exists(),'Resume already attempted; do not dispatch twice'
  OUT.mkdir(parents=True);w.put(OUT/'CLAIM.json',{'case_id':'E10','phase':'score','utc':w.now(),'freeze_sha256':w.sha(w.FREEZE),'old_lock_sha256':w.sha(OLD/'RESULT_LOCK.json'),'recovery_code_sha256':w.sha(__file__),'reason':'confirmed serverOverloaded','max_continuations':1})
  w.module('keyprocess_recovery_isolation',w.FORMAL/'repairs/isolation_resume_20261102/isolation_transport.py').install()
  dest=B/'inputs/score/E10';h=w.check(dest);w.put(OUT/'INPUT_HASHES.json',h)
  prompt=(B/'SCORE_PROMPT.txt').read_text(encoding='utf-8');assert prompt==(OLD/'PROMPT.txt').read_text(encoding='utf-8');w.write(OUT/'PROMPT.txt',prompt)
  adapter=w.LoopCheckedEvidence(dest,OUT,w.video(w.rows()['E10']),h);client=None;complete=False;error=None
  print('CONTINUE E10 original scoring Thread',t['threadId'],w.now(),flush=True)
  try:
   client=ContinuedReviewer.__new__(ContinuedReviewer);client.__init__(OUT,dest,adapter.handle)
   client.usage=copy.deepcopy(w.read(OLD/'USAGE.json')['threads'])
   tid=client.resume_original(t,prompt);complete=client.run_review(tid)
  except Exception as e:error={'type':type(e).__name__,'message':str(e)}
  finally:
   if client:client.close()
   if (OUT/'RESULT_LOCK.json').exists():(OUT/'RESULT_LOCK.json').rename(OUT/'REVIEWER_RESULT_LOCK.json')
   w.put(OUT/'EXECUTION.json',{'complete':complete,'error':error,'prior_attempt':str(OLD),'prior_active_s':w.read(OLD/'OUTCOME.json')['elapsed_s'],'usage_policy':'Same Thread cumulative receipts: do not add old total to resumed total. Failed streaming request final delta may remain unknown.'})
   w.lock(OUT,'COMPLETE' if complete else 'INCOMPLETE')
  assert complete,'Continuation failed; keep both attempts and stop, no repeated recovery loop'
  d=w.parser.parse((OUT/'RAW_REVIEW.md').read_text(encoding='utf-8'));w.validate_score(d,'E10',w.read(dest/'REFERENCE.json'),w.read(dest/'OUTPUT_RANGES.json'))
  assert not d['protocol_issues'],'Substantive protocol issue; stop'
  target=B/'scores/E10.json';w.put(target,d);w.put(target.with_suffix('.lock.json'),{'sha256':w.sha(target),'raw_sha256':w.sha(OUT/'RAW_REVIEW.md'),'source_lock_sha256':w.sha(OUT/'RESULT_LOCK.json'),'utc':w.now(),'status':d['status'],'schema_check_only_not_semantic_acceptance':True})
  w.put(B/'RECOVERY_RESULT_INDEX.json',{'E10_score':str(OUT.relative_to(w.ROOT)),'old_attempt':str(OLD.relative_to(w.ROOT)),'old_lock_sha256':w.sha(OLD/'RESULT_LOCK.json'),'same_thread':t['threadId'],'old_turn_status':'failed','failed_turn_final_usage':'UNKNOWN','no_scores_unblinded_before_completion':True})
  w.put(B/'ANONYMOUS_COMPLETION.json',{'utc':w.now(),'files':{str(p.relative_to(B)):w.sha(p) for p in sorted((B/'scores').glob('*'))},'unblinding_permitted':True})
  w.put(RUN/'RECOVERY_EXIT.json',{'utc':w.now(),'pid':os.getpid(),'status':'COMPLETE','no_further_dispatch':True,'old_controller_exit_retained':True})
  print('ALL FOUR CONTEXTS COMPLETE; no further dispatch',flush=True)
if __name__=='__main__':main()
