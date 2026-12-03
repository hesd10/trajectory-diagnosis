"""Four frozen paths. Existing session/transport contracts; finite terminal-specific recovery."""
from runtime import *
import base64,copy,time,traceback,inspect,types,uuid
import baseline_contract as V

def receipt(row):
 items=pilot.base_items(row)
 return items,{'base_input_lock':sha(H/'base_inputs'/row['case_id']/'INPUT_LOCK.json'),'image_blocks':sum(x['type']=='image' for x in items),'image_sha256':[hashlib.sha256(base64.b64decode(x['url'].split(',',1)[1])).hexdigest() for x in items if x['type']=='image'],'text_sha256':[hashlib.sha256(x['text'].encode()).hexdigest() for x in items if x['type']=='text']}
def failure_is_retryable(out):
 assert read(out/'PROCESS_EXIT.json')['exited'] is True,'Unconfirmed child exit'
 ex=read(out/'EXECUTION.json');terms=list(ex.get('confirmed_turn_terminals',{}).values())
 if not terms and not ex.get('unresolved_active_turn') and (ex.get('error') or {}).get('message')=='Official Codex process exited':raise RuntimeError('LOCAL_INITIALIZATION_FAILURE: '+str(ex['error']))
 assert terms and not ex.get('unresolved_active_turn'),'No confirmed service terminal'
 turn=terms[-1]['turn'];code=(turn.get('error') or {}).get('codexErrorInfo')
 return turn['status']=='failed' and (code=='serverOverloaded' or isinstance(code,dict) and any(k in code for k in ['httpConnectionFailed','responseStreamConnectionFailed','responseStreamDisconnected']))
def one_request(root,prompt,items,tools=None,handler=None):
 """Baseline calls have no successful prefix within this single Turn to regenerate."""
 for attempt in range(1,4):
  out=root/f'attempt_{attempt:02d}'
  if out.exists():
   assert (out/'RESULT_LOCK.json').exists(),'Unknown prior request, no redispatch'
   assert (out/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')==prompt
   assert read(out/'CLAIM.json')['input_hash']==hashlib.sha256(json.dumps(items,ensure_ascii=False).encode()).hexdigest()
   assert read(out/'CLAIM.json')['freeze_sha256']==sha(CODE/'FREEZE.json')
   if verify_lock(out)['status']=='COMPLETE':return out,read(out/'TERMINAL.json')
   if not failure_is_retryable(out):raise RuntimeError('Nonretryable/unknown prior terminal: '+str(out))
   continue
  if attempt>1:time.sleep(60*(attempt-1))
  out.mkdir(parents=True);put(out/'CLAIM.json',{'utc':now(),'input_hash':hashlib.sha256(json.dumps(items,ensure_ascii=False).encode()).hexdigest(),'freeze_sha256':sha(CODE/'FREEZE.json')});write(out/'MODEL_INSTRUCTIONS.md',prompt)
  cwd=out/'empty_workspace';cwd.mkdir();client=None;done=None;ok=False;err=None;t0=time.monotonic()
  try:
   client=pilot.Client.__new__(pilot.Client);client.__init__(out,cwd);tid=client.new_thread(prompt,tools or [])
   put(out/'DISPATCH.json',{'thread':tid,'utc':now()});done=client.turn(tid,items,handler,timeout_s=2400);put(out/'TERMINAL.json',done)
   raw='\n\n'.join(i['text'] for i in done['turn'].get('items',[]) if i.get('type')=='agentMessage' and i.get('phase')=='final_answer');write(out/'RAW.txt',raw)
   assert done['turn']['status']=='completed' and raw.strip(),'No completed final response';ok=True
  except Exception as e:err={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
  finally:
   if client:client.close()
   put(out/'USAGE.json',pilot.usage(client));put(out/'EXECUTION.json',{'complete':ok,'error':err,'elapsed_s':time.monotonic()-t0,'confirmed_turn_terminals':getattr(client,'terminals',{}),'unresolved_active_turn':bool(getattr(client,'active',None) and client.active not in client.terminals)})
   lock(out,'COMPLETE' if ok else 'INCOMPLETE')
  if ok:return out,done
  if not failure_is_retryable(out):raise RuntimeError(str(err))
 raise RuntimeError('Finite infrastructure attempts exhausted; preserve and investigate')

def baseline(cid,kind):
 verify_freeze();row=rows()[cid];out=RUN/kind/cid/'result';index=H/'generation_index'/f'{cid}_{kind}.json'
 if index.exists():
  d=read(index);assert verify_lock(out)['status']=='COMPLETE' and sha(out/'RESULT_LOCK.json')==d['lock_sha256'];return out
 out.mkdir(parents=True,exist_ok=True);items,rec=receipt(row)
 if not (out/'INPUT_RECEIPT.json').exists():put(out/'INPUT_RECEIPT.json',rec)
 else:assert read(out/'INPUT_RECEIPT.json')==rec
 if kind=='direct':
  source,_=one_request(RUN/kind/cid/'call', (H/'DIRECT_PROMPT.txt').read_text(encoding='utf-8'),items)
  if not (out/'REPORT.md').exists():shutil.copyfile(source/'RAW.txt',out/'REPORT.md')
  provenance=[source]
 else:
  P=generate_baseline.P;_,bundle=pilot.base(row);records=bundle['records'];allowed={r['id'] for r in records};provenance=[]
  def call(name,prompt,data):
   source,_=one_request(RUN/kind/cid/name,P.BASE+prompt,data);d=V.parse((source/'RAW.txt').read_text(encoding='utf-8'));V.validate_refs(d,allowed)
   dest=out/name
   if not dest.exists():dest.mkdir();shutil.copyfile(source/'RAW.txt',dest/'RAW.txt');put(dest/'OUTPUT.json',d)
   else:assert read(dest/'OUTPUT.json')==d
   provenance.append(source);return d
  summary=call('call_00_summary',P.SUMMARY,items);V.validate_summary(summary,allowed)
  verified=[];failed=None
  for i,goal in enumerate(summary['subgoals']):
   ids=set(goal.get('end_refs',[])+goal.get('plan_refs',[]));context={'task':bundle['task_language'],'goal':goal,'source_records':[V.wire_record(r) for r in records if r['id'] in ids],'sensory_observations':[s for s in summary['sensory_input'] if ids.intersection(s.get('refs',[]))]}
   v=call(f'call_{i+1:02d}_verify',P.VERIFY,[{'type':'text','text':json.dumps(context,ensure_ascii=False)}]);V.validate_verifier(v,goal,allowed);verified.append(v)
   if v['status']=='NO':failed=goal;break
  branch='EXECUTION' if failed else ('PLANNING' if all(v['status']=='YES' for v in verified) else 'UNRESOLVED');chosen=summary
  if failed:
   chosen,record=V.execution_context(summary,failed,records)
   if not (out/'NATIVE_TIME_FILTER.json').exists():put(out/'NATIVE_TIME_FILTER.json',record)
   else:assert read(out/'NATIVE_TIME_FILTER.json')==record
  final=call(f'call_{len(verified)+1:02d}_explain',P.EXPLAIN,[{'type':'text','text':json.dumps({'branch':branch,'task':bundle['task_language'],'verification':verified,'summary':chosen},ensure_ascii=False)}]);V.validate_final(final,branch,allowed)
  if not (out/'DIAGNOSIS.json').exists():put(out/'DIAGNOSIS.json',{'protocol':'REFLECT-adapted-v2','hierarchy':summary,'verification':verified,'explanation':final,'status':'MODEL_GENERATED_UNREVIEWED'})
 sources=[{'path':str(p.relative_to(ROOT)),'lock_sha256':sha(p/'RESULT_LOCK.json')} for p in provenance]
 if (out/'SOURCE_CALLS.json').exists():assert read(out/'SOURCE_CALLS.json')==sources
 else:put(out/'SOURCE_CALLS.json',sources)
 if (out/'RESULT_LOCK.json').exists():assert verify_lock(out)['status']=='COMPLETE'
 else:lock(out,'COMPLETE')
 put(index,{'path':str(out.relative_to(ROOT)),'lock_sha256':sha(out/'RESULT_LOCK.json')});return out

def chain(cid,kind):
 verify_freeze();assert kind in ['v1_fixed','v21_fixed'];row=rows()[cid]
 owner=ROOT/'Reports/RoboCasa_V21Fixed_SixWay_20261118'
 version='V1' if kind=='v1_fixed' else 'V2.1'
 if kind=='v1_fixed':
  # Original prompt construction depends only on raw case metadata/contract.
  metadata_session=session_for(row['entry']['case'],RUN/'prompt_metadata'/cid/uuid.uuid4().hex)
  prompt=pilot.workflow_instructions(metadata_session,'fixed');capability=None;sessmod=None
 else:
  sessmod=module('frozen_session_'+kind,owner/'v2_session.py');prompt=sessmod.PROMPT
  capability=(owner/'CAPABILITY_NOTICE.txt').read_text(encoding='utf-8')
 items,rec=receipt(row);index=H/'generation_index'/f'{cid}_{kind}.json'
 if index.exists():
  d=read(index);p=ROOT/d['path'];assert sha(p/'RESULT_LOCK.json')==d['lock_sha256'] and verify_lock(p)['status']=='COMPLETE';assert read(p/'INPUT_RECEIPT.json')==rec;return p
 ns=dict(globals());ns.update(pilot=pilot,inspect=inspect,types=types)
 base_access=pilot.install_base_access if kind=='v1_fixed' else function_from(owner/'run_v2.py','base_access',ns);save_state=function_from(owner/'run_v2.py','save_state',ns)
 recoverable=function_from(owner/'run_v2.py','recoverable',ns)
 previous=None
 for attempt in range(1,4):
  out=RUN/kind/cid/f'attempt_{attempt:02d}'
  if out.exists():
   assert (out/'RESULT_LOCK.json').exists(),'Unknown prior stage attempt'
   l=verify_lock(out);assert read(out/'CLAIM.json')['execution_id']==row['execution_id'];assert read(out/'INPUT_RECEIPT.json')==rec
   assert read(out/'CLAIM.json')['freeze_sha256']==sha(CODE/'FREEZE.json') and (out/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')==prompt
   if l['status']=='COMPLETE':put(index,{'path':str(out.relative_to(ROOT)),'lock_sha256':sha(out/'RESULT_LOCK.json')});return out
   recoverable(out);previous=out;continue
  state=terminal=None
  if previous:state,terminal=recoverable(previous);time.sleep(60*(attempt-1))
  out.mkdir(parents=True);put(out/'CLAIM.json',{'case_id':cid,'execution_id':row['execution_id'],'freeze_sha256':sha(CODE/'FREEZE.json'),'utc':now(),'evidence_capability':'fixed','method':kind});put(out/'INPUT_RECEIPT.json',rec);write(out/'MODEL_INSTRUCTIONS.md',prompt);write(out/'CAPABILITY_NOTICE.txt',capability or 'Original V1 fixed capability is contained in unchanged MODEL_INSTRUCTIONS.md.')
  client=None;session=None;ok=False;err=None;t0=time.monotonic()
  try:
   cat=CollectionCatalog(H/'catalog.json',sha(H/'catalog.json'),ROOT);c=cat.select(row['catalog']['cohort'],row['catalog']['identity']);session=(DiagnosticSession(EvidenceAdapter(cat,c,Journal(ROOT,out/'journal')),mode='codex_subscription_pilot') if kind=='v1_fixed' else sessmod.V2Session(EvidenceAdapter(cat,c,Journal(ROOT,out/'journal'))));base_access(session,row,'fixed');session.evidence_capability='fixed'
   if previous:
    session.questions=copy.deepcopy(state['questions']);session.adapter.delivered.update(copy.deepcopy(state['delivered']))
    for st,d in state['stages'].items():session.submit(st,copy.deepcopy(d))
    for name in ['DRAFT.json','PRE_L4.json']+[s+suffix for s in state['stages'] for suffix in ['_TERMINAL.json','_RAW.md','_COST.json']]:
     if (previous/name).exists():shutil.copyfile(previous/name,out/name)
    if (previous/'journal/delivered_images').exists():shutil.copytree(previous/'journal/delivered_images',out/'journal/delivered_images',dirs_exist_ok=True)
    put(out/'RECOVERY.json',{'previous':str(previous.relative_to(ROOT)),'previous_lock_sha256':sha(previous/'RESULT_LOCK.json'),'thread':terminal['threadId'],'reused_stages':list(state['stages'])})
   binding=pilot.SubscriptionBinding(session,out/'tool_evidence');original=binding.call
   def call(params):
    result=original(params);save_state(out,session);return result
   cwd=out/'empty_workspace';cwd.mkdir();Client=pilot.Client if not previous else module('continued_validation',OLD/'engineering/resume_20261110_2015/continued_client.py').ContinuedClient
   client=Client.__new__(Client);client.__init__(out,cwd)
   if previous:client.usage=copy.deepcopy(read(previous/'USAGE.json')['threads']);tid=client.resume_original(terminal,prompt)
   else:tid=client.new_thread(prompt,[pilot.SPEC])
   put(out/'SESSION_IDENTITY.json',{'thread':tid,'case_id':cid,'model':'gpt-6-astra','effort':'high','parent_context':None,'continued_original_thread':bool(previous),'evidence_capability':'fixed'})
   while session.stage!='complete':
    stage=session.stage;binding.turn_stage=stage;inputs=[{'type':'text','text':f'Complete and submit {stage} only, in English, under the supplied {version} contract. End the turn after successful submission. Case key: '+row['execution_id']}]
    if kind=='v1_fixed':inputs=[{'type':'text','text':f'Complete and submit {stage} only, in English. Preserve the established evidence, uncertainty, attribution and question-ledger contract. End this turn after submission. Case key: '+row['execution_id']}]
    if stage=='L1' and not previous:
     if kind=='v21_fixed':inputs+=[{'type':'text','text':'Evidence capability for this run: fixed. '+capability}]
     inputs+=items
    put(out/f'DISPATCH_{stage}.json',{'thread':tid,'stage':stage,'utc':now()});st=time.monotonic();print('DISPATCH',cid,kind,stage,tid,now(),flush=True)
    done=client.turn(tid,inputs,call,timeout_s=2400);put(out/f'{stage}_TERMINAL.json',done);write(out/f'{stage}_RAW.md','\n\n'.join(i.get('text','') for i in done['turn'].get('items',[]) if i.get('type')=='agentMessage'))
    put(out/f'{stage}_COST.json',{**pilot.usage(client),'stage_elapsed_s':time.monotonic()-st,'prefix_elapsed_s':time.monotonic()-t0});assert done['turn']['status']=='completed' and stage in session.outputs,'No completed accepted stage';save_state(out,session)
    if stage in ['L1','L3','L4']:put(out/({'L1':'DRAFT','L3':'PRE_L4','L4':'POST_L4'}[stage]+'.json'),{'stages':copy.deepcopy(session.outputs),'question_ledger':copy.deepcopy(session.questions),'delivered_evidence':copy.deepcopy(session.adapter.delivered),'revision_policy':'Explicit event revisions update final judgments; original stages retained.'})
    print('LOCKED_STAGE',cid,kind,stage,now(),flush=True)
   write(out/'FINAL_REPORT.md',session.outputs['L4'].get('final_report',json.dumps(session.outputs['L4'],ensure_ascii=False,indent=2)));ok=True
  except Exception as e:err={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
  finally:
   if client:client.close()
   put(out/'USAGE.json',pilot.usage(client));put(out/'EXECUTION.json',{'complete':ok,'error':err,'elapsed_s':time.monotonic()-t0,'thread':getattr(client,'tid',None),'active_turn':getattr(client,'active',None),'unresolved_active_turn':bool(getattr(client,'active',None) and client.active not in client.terminals),'confirmed_turn_terminals':getattr(client,'terminals',{})})
   if session:put(out/'PARTIAL_STAGES.json',session.outputs);put(out/'QUESTION_LEDGER.json',session.questions);save_state(out,session)
   lock(out,'COMPLETE' if ok else 'INCOMPLETE')
  if ok:put(index,{'path':str(out.relative_to(ROOT)),'lock_sha256':sha(out/'RESULT_LOCK.json')});return out
  if (err or {}).get('message')=='Official Codex process exited':raise RuntimeError('LOCAL_INITIALIZATION_FAILURE: '+str(err))
  recoverable(out);previous=out
 raise RuntimeError('Finite stage recovery exhausted')
