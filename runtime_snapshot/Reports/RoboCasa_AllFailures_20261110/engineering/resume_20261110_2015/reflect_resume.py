"""Original REFLECT-adapted hierarchy/verification/branching; new isolated accounting-only batch."""
import sys,time,json,base64
from common import *
from transport import Client
import baseline_contract as V
P=module('additional_reflect_prompts',ROOT/'Engineering/RoboCasa_Process_Baseline_20261029/prompts.py')
def call(out,name,prompt,items,allowed):
 c=out/name;c.mkdir();put(c/'CLAIM.json',{'name':name,'utc':now(),'token_policy':'ACCOUNTING_ONLY'})
 cwd=c/'empty_workspace';cwd.mkdir();client=None;done=None;error=None;start=time.monotonic()
 try:
  write(c/'MODEL_INSTRUCTIONS.md',P.BASE+prompt)
  client=Client.__new__(Client);client.__init__(c,cwd);tid=client.new_thread(P.BASE+prompt,[])
  put(c/'DISPATCH.json',{'thread':tid,'utc':now()})
  done=client.turn(tid,items,timeout_s=2400);put(c/'TERMINAL.json',done)
  raw='\n\n'.join(i['text'] for i in done['turn'].get('items',[]) if i['type']=='agentMessage' and i.get('phase')=='final_answer')
  write(c/'RAW.txt',raw)
  if done['turn']['status']!='completed':raise RuntimeError('Confirmed service failure')
  if not raw.strip():raise ValueError('Missing final answer')
  d=V.parse(raw);V.validate_refs(d,allowed);put(c/'OUTPUT.json',d);return d
 except Exception as e:error={'type':type(e).__name__,'message':str(e)};raise
 finally:
  if client:client.close()
  usage=getattr(client,'usage',{})
  put(c/'USAGE.json',{'threads':usage,'known_total_tokens':sum(u['total']['totalTokens'] for u in usage.values()) if usage else None,'missing_receipt':not bool(usage),'accounting_only':True})
  put(c/'OUTCOME.json',{'terminal':done['turn']['status'] if done else (client.terminals.get(client.active,{}).get('turn',{}).get('status') if client else None),'error':error,'elapsed_s':time.monotonic()-start})
def run(row):
 verify_freeze()
 cid=row['case_id'];out=RUNROOT/'reflect'/cid/'attempt_resume_01'
 if out.exists():
  assert verify_lock(out)['status']=='COMPLETE','Existing failed/unknown attempt requires reconciliation';return
 root=B/'base_inputs'/cid;l=read(root/'INPUT_LOCK.json')
 for rel,h in l['files'].items():assert sha(root/rel)==h
 bundle=read(root/'bundle.json');records=bundle['records'];allowed={r['id'] for r in records}
 out.mkdir(parents=True);put(out/'CLAIM.json',{'case':cid,'utc':now(),'selection_sha256':sha(B/'SELECTION.json'),'input_lock_sha256':sha(root/'INPUT_LOCK.json'),'protocol':'REFLECT-adapted-v2; raw common-field adaptation'})
 start=time.monotonic();status='INCOMPLETE';error=None
 try:
  meta={k:v for k,v in bundle.items() if k!='records'}
  items=[{'type':'text','text':json.dumps({'metadata':meta,'raw_records':[V.wire_record(r) for r in records if 'payload'in r]},ensure_ascii=False)}]
  for r in records:
   if 'image' in r:
    p=root/r['image'];assert sha(p)==r['original_payload_sha256']
    items.extend([{'type':'text','text':json.dumps(V.wire_record(r),ensure_ascii=False)},{'type':'image','url':'data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()}])
  put(out/'DELIVERY_INDEX.json',{'records_available':len(records),'images':[{'id':r['id'],'sha256':r['original_payload_sha256']} for r in records if 'image'in r],'raw_only':True,'success_retained':True,'truncation':False})
  summary=call(out,'call_00_summary',P.SUMMARY,items,allowed);V.validate_summary(summary,allowed)
  verified=[];failed=None
  for i,goal in enumerate(summary['subgoals']):
   sourceids=set(goal.get('end_refs',[])+goal.get('plan_refs',[]))
   context={'task':bundle['task_language'],'goal':goal,'source_records':[V.wire_record(r) for r in records if r['id'] in sourceids],'sensory_observations':[s for s in summary['sensory_input'] if sourceids.intersection(s.get('refs',[]))]}
   v=call(out,f'call_{i+1:02d}_verify',P.VERIFY,[{'type':'text','text':json.dumps(context,ensure_ascii=False)}],allowed);V.validate_verifier(v,goal,allowed);verified.append(v)
   if v['status']=='NO':failed=goal;break
  branch='EXECUTION' if failed else ('PLANNING' if all(v['status']=='YES' for v in verified) else 'UNRESOLVED')
  selected_summary=summary
  if failed:
   selected_summary,record=V.execution_context(summary,failed,records);put(out/'NATIVE_TIME_FILTER.json',record)
  final=call(out,f'call_{len(verified)+1:02d}_explain',P.EXPLAIN,[{'type':'text','text':json.dumps({'branch':branch,'task':bundle['task_language'],'verification':verified,'summary':selected_summary},ensure_ascii=False)}],allowed);V.validate_final(final,branch,allowed)
  put(out/'DIAGNOSIS.json',{'protocol':'REFLECT-adapted-v2','hierarchy':summary,'verification':verified,'explanation':final,'status':'MODEL_GENERATED_UNREVIEWED'});status='COMPLETE'
 except Exception as e:error={'type':type(e).__name__,'message':str(e)}
 finally:
  lock(out,status,error=error,elapsed_s=time.monotonic()-start);print(json.dumps({'method':'reflect','case':cid,'status':status,'error':error}),flush=True)
 if status!='COMPLETE':raise RuntimeError('Preserved attempt requires review: '+cid)
