"""Bounded, serial REFLECT-adapted generation. No Gold/scoring imports or path access tools.
Reuses the tested official subscription transport, feature isolation and usage monitor unchanged.
"""
import sys,pathlib,json,hashlib,time,base64,datetime,os
ROOT=pathlib.Path(__file__).resolve().parents[2]
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'Engineering/FailTime_20261027'))
sys.path.insert(0,str(ROOT/'p1/code'))
from run import BoundedCodex,BudgetReached,IsolationViolation,exclusive,response_text
sys.path.insert(0,str(HERE))
import importlib.util
spec=importlib.util.spec_from_file_location('reflect_prompts',HERE/'prompts.py');P=importlib.util.module_from_spec(spec);spec.loader.exec_module(P)
OUT=ROOT/'Reports/RoboCasa_Process_Baseline_20261029'
RUNS=OUT/'runs'
LIMIT=5_000_000
ENVELOPE=650_000
CASE_OBSERVED_STOP=400_000
CALL_OBSERVED_STOP=250_000
ORDER=['E01','E02','E03','E14','E16','E17','E18']
def read(p):return json.loads(pathlib.Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def put(p,d):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:json.dump(d,f,ensure_ascii=False,indent=2)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def ledger(root=RUNS):
 observed=0;charged=0;unknown=[];integrity_errors=[];seen_threads=set()
 for a in root.glob('*/attempt_*'):
  u=sum(sum(t.get('total',{}).get('totalTokens',0) for t in read(p).get('threads',{}).values()) for p in a.glob('call_*/USAGE.json'))
  observed+=u
  lock=a/'RESULT_LOCK.json'
  complete=False
  if lock.exists() and read(lock).get('status')=='COMPLETE':
   try:
    l=read(lock)
    if not l.get('files'):raise ValueError('missing lock file inventory')
    for rel,digest in l['files'].items():
     p=(a/rel).resolve()
     if not p.is_relative_to(a.resolve()) or p.is_symlink() or sha(p)!=digest:raise ValueError('locked file mismatch')
    calls=list(a.glob('call_*'))
    if not calls:raise ValueError('no calls')
    for c in calls:
     terminal=read(c/'TERMINAL.json');usage=read(c/'USAGE.json')
     if terminal['turn']['status']!='completed':raise ValueError('missing completed receipt')
     threads=usage['threads']
     if not threads or any(x['total'].get('totalTokens',0)<=0 for x in threads.values()):raise ValueError('missing/nonpositive usage')
     if seen_threads.intersection(threads):raise ValueError('duplicate thread accounting')
     seen_threads.update(threads)
    complete=True
   except Exception as e:integrity_errors.append({'attempt':str(a),'error':str(e)})
  if complete:charged+=u
  else:
   charged+=max(u,ENVELOPE);unknown.append(str(a))
 return {'observed':observed,'charged_including_reserves':charged,'unresolved_or_failed_reserves':unknown,'integrity_errors':integrity_errors}
def parse(text):
 t=text.strip()
 if t.startswith('```'):t=t.split('\n',1)[1].rsplit('```',1)[0].strip()
 d=json.loads(t)
 if not isinstance(d,dict):raise ValueError('object required')
 return d
def validate_refs(value,allowed):
 if isinstance(value,dict):
  for k,v in value.items():
   if k in {'refs','plan_refs','end_refs'}:
    if not isinstance(v,list) or any(x not in allowed for x in v):raise ValueError('unknown reference')
   else:validate_refs(v,allowed)
 elif isinstance(value,list):
  for v in value:validate_refs(v,allowed)
def nonempty(d,key):
 if not isinstance(d.get(key),str) or not d[key].strip():raise ValueError('missing text: '+key)
def references(d,key,allowed,required=True):
 v=d.get(key)
 if not isinstance(v,list) or (required and not v) or any(x not in allowed for x in v):raise ValueError('missing/invalid refs: '+key)
def validate_summary(s,allowed):
 for k in ['sensory_input','events','subgoals']:
  if not isinstance(s.get(k),list) or not s[k]:raise ValueError('missing hierarchy: '+k)
 for x in s['sensory_input']:
  nonempty(x,'observation');references(x,'refs',allowed)
  if not isinstance(x.get('objects_relations'),list) or not isinstance(x.get('uncertainty'),str):raise ValueError('sensory fields')
 for x in s['events']:
  nonempty(x,'description');nonempty(x,'native_locator');references(x,'refs',allowed)
  if not isinstance(x.get('uncertainty'),str):raise ValueError('event uncertainty')
 gs=s['subgoals']
 if not 1<=len(gs)<=32 or len({g['id'] for g in gs})!=len(gs):raise ValueError('subgoal count or duplicate')
 for g in gs:
  nonempty(g,'id');nonempty(g,'goal');nonempty(g,'end_observation');references(g,'end_refs',allowed);references(g,'plan_refs',allowed,False)
  if g.get('origin') not in ['explicit_planner','task_derived','inferred_boundary']:raise ValueError('goal origin')
  ix=g.get('event_indices')
  if not isinstance(ix,list) or not ix or any(type(i)!=int or not 0<=i<len(s['events']) for i in ix):raise ValueError('goal event boundary')
  if not isinstance(g.get('uncertainty'),str):raise ValueError('goal uncertainty')
 nonempty(s,'recorded_plan');nonempty(s,'final_state')
 if not isinstance(s.get('limitations'),list):raise ValueError('missing limitations')
def validate_verifier(v,g,allowed):
 if v.get('goal_id')!=g['id'] or v.get('status') not in ['YES','NO','UNKNOWN']:raise ValueError('verifier contract')
 nonempty(v,'reason');references(v,'refs',allowed, v['status']!='UNKNOWN')
 if not isinstance(v.get('uncertainty'),str):raise ValueError('verifier uncertainty')
def validate_final(f,branch,allowed):
 if f.get('branch')!=branch or not isinstance(f.get('claims'),list):raise ValueError('branch/output mismatch')
 nonempty(f,'process_summary');nonempty(f,'diagnosis')
 for c in f['claims']:
  nonempty(c,'statement');references(c,'refs',allowed, c.get('strength')!='hypothesis')
  if c.get('strength') not in ['observation','reported_feedback','hypothesis','asserted_cause']:raise ValueError('claim strength')
  if not all(isinstance(c.get(k),str) for k in ['counterevidence','uncertainty']):raise ValueError('claim qualifiers')
 if not all(isinstance(f.get(k),list) for k in ['relevant_native_times','unresolved']):raise ValueError('final fields')
def wire_record(r):
 return {k:r[k] for k in ['id','kind','visibility','locator','payload'] if k in r}
def verify_freeze():
 frozen=read(OUT/'FREEZE_v2.json')
 for rel,h in frozen['files'].items():
  if sha(ROOT/rel)!=h:raise ValueError('frozen source changed: '+rel)
def attempt_path(cid):return RUNS/cid/('attempt_02' if cid=='E01' else 'attempt_01')
def already_started(cid):return attempt_path(cid).exists()
def execution_context(summary,failed,records):
 """Only evidence within each provable native-clock boundary; never array-order time."""
 byid={r['id']:r for r in records};bounds={}
 for ref in failed['end_refs']:
  loc=byid[ref]['locator']
  for k in ['tool_step','stream_line','video_time_s']:
   if isinstance(loc.get(k),(int,float)):bounds[k]=max(bounds.get(k,float('-inf')),loc[k])
  # Historical image receipts explicitly join a tool step to its stream result lines.
  # This is a real recorded join, not a video-to-tool time interpolation.
  if loc.get('historically_delivered') and loc.get('stream_lines'):
   bounds['stream_line']=max(bounds.get('stream_line',float('-inf')),*loc['stream_lines'])
 if not bounds:raise ValueError('no native boundary; cannot fabricate temporal relation')
 allowed=set()
 for r in records:
  loc=r['locator']
  known=[(k,loc[k]) for k in ['tool_step','stream_line','video_time_s'] if isinstance(loc.get(k),(int,float))]
  # At least one same-clock relationship, and no contrary later coordinate.
  comparable=[(k,v) for k,v in known if k in bounds]
  if comparable and all(v<=bounds[k] for k,v in comparable):allowed.add(r['id'])
 selected=dict(summary)
 kept=[i for i,e in enumerate(summary['events']) if e.get('refs') and set(e['refs'])<=allowed]
 selected['events']=[dict(summary['events'][i],original_event_index=i) for i in kept]
 selected['sensory_input']=[s for s in summary['sensory_input'] if s.get('refs') and set(s['refs'])<=allowed]
 mapped=[kept.index(i) for i in failed['event_indices'] if i in kept]
 if not mapped:raise ValueError('selected subgoal has no event inside the provable boundary')
 selected['subgoals']=[dict(failed,event_indices=mapped,original_event_indices=failed['event_indices'])];selected.pop('final_state',None)
 selected['recorded_plan']='Only recorded actions in the selected same-clock history; later or unaligned observations withheld.'
 selected['limitations']=summary.get('limitations',[])+['Execution explanation excludes unaligned time domains and mixed-reference groups. Their observations remain in the full process summary for coverage review.']
 if not selected['events']:raise ValueError('no provably preceding events; explanation must not invent history')
 return selected,{'native_boundaries':bounds,'allowed_record_ids':sorted(allowed),'events_retained':len(selected['events']),'events_excluded':len(summary['events'])-len(selected['events']),'sensory_retained':len(selected['sensory_input'])}
def call(a,name,prompt,items,allowed):
 # Case envelope reserved BEFORE any model dispatch; all call/thread totals share it.
 budget=ledger()
 if budget['integrity_errors']:raise ValueError('budget ledger integrity failure')
 if budget['charged_including_reserves']>LIMIT:raise BudgetReached('batch envelope exceeded')
 used=sum(sum(t.get('total',{}).get('totalTokens',0) for t in read(p).get('threads',{}).values()) for p in a.glob('call_*/USAGE.json'))
 if used>=CASE_OBSERVED_STOP:raise BudgetReached('case threshold; no next call')
 out=a/name;out.mkdir();transport=out/'transport';transport.mkdir();cwd=out/'empty_workspace';cwd.mkdir()
 # Existing lossless logger requires byte-identical PNGs in its per-call journal.
 for item in items:
  if item.get('type')=='image':
   raw=base64.b64decode(item['url'].split(',',1)[1],validate=True)
   p=out/'journal/delivered_images'/(hashlib.sha256(raw).hexdigest()+'.png')
   p.parent.mkdir(parents=True,exist_ok=True)
   if not p.exists():p.write_bytes(raw)
 put(out/'RESERVATION.json',{'at':now(),'batch':budget,'case_observed':used,'case_envelope':ENVELOPE,'call_observed_stop':CALL_OBSERVED_STOP,'hard_provider_cap':False})
 client=BoundedCodex.__new__(BoundedCodex);result=None
 try:
  client.__init__(transport,cwd,{'timeout_s':900,'max_total_tokens':min(CALL_OBSERVED_STOP,CASE_OBSERVED_STOP-used),'max_turns':1})
  tid=client.new_thread(P.BASE+prompt,[])
  result=client.turn(tid,items,timeout_s=850)
  put(out/'TERMINAL.json',result)
  if result['turn']['status']!='completed':raise RuntimeError('confirmed provider terminal failure')
  if not client.usage or any(u.get('total',{}).get('totalTokens',0)<=0 for u in client.usage.values()):
   raise RuntimeError('completed text without positive usage receipt; reserve and stop')
  raw=response_text(result);(out/'RAW.txt').write_text(raw,encoding='utf-8')
  d=parse(raw);validate_refs(d,allowed);put(out/'OUTPUT.json',d);return d
 except Exception:
  if hasattr(client,'proc'):client.interrupt_active()
  raise
 finally:
  put(out/'USAGE.json',{'threads':getattr(client,'usage',{}),'turns_started':getattr(client,'turn_count',0),'provider_internal_requests':'UNKNOWN','aggregation':'final cumulative per unique thread; cache/reasoning subsets NOT added'})
  client.close()
def run_one(cid):
 if already_started(cid):return {'case':cid,'status':'SKIP_EXISTING_ATTEMPT'}
 budget=ledger()
 if budget['charged_including_reserves']+ENVELOPE>LIMIT:raise BudgetReached('cannot reserve next case')
 a=attempt_path(cid);a.mkdir(parents=True);start=time.monotonic();status='UNKNOWN_DISPATCH';err=None
 put(a/'CLAIM.json',{'case':cid,'at':now(),'protocol':'REFLECT-adapted-v2','envelope':ENVELOPE,'freeze_sha256':sha(OUT/'FREEZE_v2.json')})
 try:
  bundle=read(OUT/'inputs'/cid/'bundle.json');records=bundle['records'];allowed={r['id'] for r in records}
  # No model-visible access to source paths, Gold, output directories or evaluation materials.
  meta={k:v for k,v in bundle.items() if k!='records'}
  textrecords=[wire_record(r) for r in records if 'payload' in r]
  text=json.dumps({'metadata':meta,'raw_records':textrecords},ensure_ascii=False)
  if len(text.encode('utf-8'))>500_000:raise ValueError('fixed input text capacity; no truncation')
  images=[r for r in records if 'image' in r]
  if len(images)>180:raise ValueError('fixed image capacity; no truncation')
  items=[{'type':'text','text':text}]
  for r in images:
   path=OUT/'inputs'/cid/r['image'];assert sha(path)==r['original_payload_sha256']
   items.extend([{'type':'text','text':json.dumps(wire_record(r),ensure_ascii=False)}, {'type':'image','url':'data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()}])
  put(a/'DELIVERY_INDEX.json',{'records_available':len(records),'images':[{'id':r['id'],'sha256':r['original_payload_sha256']} for r in images] if cid!='E01' else [],'inherited_source_image_count':len(images) if cid=='E01' else 0,'text_utf8_bytes_available':len(text.encode('utf-8')),'truncation':False,'note':'E01 repair reuses locked summaries/verifiers and does not redeliver images; all actual inputs recorded under call transport.'})
  inherited=None
  if cid=='E01':
   # The only changed operation is deterministic explanation-context selection.
   # Do not regenerate successful perception or verifier outputs to seek a better answer.
   old=RUNS/cid/'attempt_01';review=read(OUT/'preparation/V1_PILOT_TECHNICAL_REVIEW.json')
   if review.get('source_lock_sha256')!=sha(old/'RESULT_LOCK.json') or review.get('status')!='PROTOCOL_NONCONFORMANT_NATIVE_CLOCK_FILTER':raise ValueError('missing bounded technical-repair authority')
   inherited=read(old/'DIAGNOSIS.json');summary=inherited['hierarchy']
   put(a/'INHERITED_INTERMEDIATES.json',{'source':str(old.relative_to(ROOT)),'lock_sha256':sha(old/'RESULT_LOCK.json'),'fields':['hierarchy','verification'],'reason':'unchanged prompts and intermediate contracts; only explanation context filter repaired','original_attempt_cost_still_in_shared_ledger':True})
  else:summary=call(a,'call_00_summary',P.SUMMARY,items,allowed)
  validate_summary(summary,allowed)
  goals=summary['subgoals']
  if not 1<=len(goals)<=32 or len({g['id'] for g in goals})!=len(goals):raise ValueError('subgoal count or duplicate')
  verified=[];failed=None
  for i,g in enumerate(goals):
   if time.monotonic()-start>1800:raise BudgetReached('case timeout')
   sourceids=set(g.get('end_refs',[])+g.get('plan_refs',[]))
   context={'task':bundle['task_language'],'goal':g,'source_records':[wire_record(r) for r in records if r['id'] in sourceids], 'sensory_observations':[s for s in summary['sensory_input'] if sourceids.intersection(s.get('refs',[]))]}
   v=inherited['verification'][i] if inherited else call(a,f'call_{i+1:02d}_verify',P.VERIFY,[{'type':'text','text':json.dumps(context,ensure_ascii=False)}],allowed)
   validate_verifier(v,g,allowed)
   verified.append(v)
   if v['status']=='NO':failed=g;break
  branch='EXECUTION' if failed else ('PLANNING' if all(v['status']=='YES' for v in verified) else 'UNRESOLVED')
  # First NO selects only history up to the explicit summary event boundary for explanation.
  selected=summary
  if failed:
   selected,filter_record=execution_context(summary,failed,records)
   put(a/'NATIVE_TIME_FILTER.json',filter_record)
  if time.monotonic()-start>1800:raise BudgetReached('case timeout before explanation')
  final=call(a,f'call_{len(verified)+1:02d}_explain',P.EXPLAIN,[{'type':'text','text':json.dumps({'branch':branch,'task':bundle['task_language'],'verification':verified,'summary':selected},ensure_ascii=False)}],allowed)
  validate_final(final,branch,allowed)
  put(a/'DIAGNOSIS.json',{'protocol':'REFLECT-adapted-v2','hierarchy':summary,'verification':verified,'explanation':final,'status':'MODEL_GENERATED_UNREVIEWED'})
  status='COMPLETE'
 except Exception as e:
  err={'type':type(e).__name__,'detail':str(e)}
  if isinstance(e,BudgetReached):status='BUDGET_STOP'
  elif isinstance(e,IsolationViolation):status='ISOLATION_VIOLATION'
  elif isinstance(e,(ValueError,AssertionError,KeyError)):status='INVALID_OR_INCOMPLETE'
  elif str(e)=='confirmed provider terminal failure':status='CONFIRMED_SERVICE_FAILURE'
  elif not list(a.glob('call_*/transport/DISPATCH_*.json')):status='PRE_DISPATCH_INFRA_FAILURE'
 finally:
  put(a/'RESULT_LOCK.json',{'case':cid,'status':status,'error':err,'elapsed_s':time.monotonic()-start,'finished_at':now(),'files':{str(p.relative_to(a)):sha(p) for p in a.rglob('*') if p.is_file()}})
 return {'case':cid,'status':status,'error':err}
def main():
 RUNS.mkdir(parents=True,exist_ok=True)
 with exclusive(RUNS/'BATCH.lock'):
  verify_freeze()
  idle=read(OUT/'FAILTIME_IDLE_RECEIPT.json')
  if time.time()-idle['checked_unix']>900 or not idle.get('no_failtime_model_processes') or idle.get('unlocked_attempts')!=0:raise RuntimeError('FailTime idle receipt absent/stale')
  if ledger()['integrity_errors']:raise ValueError('budget ledger integrity failure')
  continue_run='--continue' in sys.argv
  for i,cid in enumerate(ORDER):
   if i:
    if not continue_run:break
    pilot=attempt_path(ORDER[0])/'RESULT_LOCK.json'
    if not pilot.exists() or read(pilot)['status']!='COMPLETE':break
    gate=read(OUT/'PILOT_VALIDATION.json')
    if gate.get('pilot_lock_sha256')!=sha(pilot) or gate.get('decision')!='CONTINUE_WITHIN_FROZEN_ENVELOPES':raise RuntimeError('pilot technical/resource review not satisfied')
    # Conservative remaining reservation, not winner-dependent selection or token extrapolation alone.
    remaining=sum(not already_started(x) for x in ORDER[i:])
    if ledger()['charged_including_reserves']+remaining*ENVELOPE>LIMIT:
     print(json.dumps({'stop':'remaining conservative envelopes do not fit','ledger':ledger()}),flush=True);break
   result=run_one(cid);print(json.dumps(result),flush=True)
   if result['status'] not in ['COMPLETE','SKIP_EXISTING_ATTEMPT']:break
  print(json.dumps({'final_ledger':ledger()}),flush=True)
if __name__=='__main__':main()
