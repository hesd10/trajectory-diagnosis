"""Fixed roster, 2-to-4 isolated case processes; no model/token budget changes."""
import os,sys,time,subprocess,traceback,uuid
from common import *
import review
K=ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110'
PHASES=('base','candidate','reference','direct','reflect','fixed','active','score')

def shared_faults(cid):
 result=[]
 for root in [RUNROOT,ROOT/'p1/runs/robocasa-keyprocess-allfailures-20261110']:
  for p in root.glob(f'*/{cid}/**/*.json'):
   if not (p.name.endswith('TERMINAL.json') or p.name.startswith(('terminal_','turn_completed_'))):continue
   d=read(p);t=d.get('turn',{});code=(t.get('error') or {}).get('codexErrorInfo');codes=set(code) if isinstance(code,dict) else {code} if isinstance(code,str) else set()
   if t.get('status')=='failed' and codes&{'serverOverloaded','httpConnectionFailed','responseStreamConnectionFailed','responseStreamDisconnected'}:result.append(str(p.relative_to(ROOT)))
 return result

def unresolved_dispatches(cid):
 unknown=[]
 roots=[RUNROOT,ROOT/'p1/runs/robocasa-keyprocess-allfailures-20261110']
 for root in roots:
  for p in root.glob(f'*/{cid}/**/DISPATCH*.json'):
   d=read(p);stage=d.get('stage');term=p.parent/(f'{stage}_TERMINAL.json' if stage else 'TERMINAL.json')
   if not term.exists() or read(term).get('turn',{}).get('status') not in {'completed','failed','interrupted'}:unknown.append(str(p.relative_to(ROOT)));continue
   exitfile=p.parent/'PROCESS_EXIT.json'
   if not exitfile.exists() or not read(exitfile).get('exited'):unknown.append(str(p.relative_to(ROOT)))
 return unknown

def case_job(cid,pass_index):
 verify_freeze();assert cid in {r['case_id'] for r in selected()}
 case_lock=B/'case_locks'/f'{cid}.lock';case_lock.parent.mkdir(exist_ok=True)
 with review.exclusive(case_lock):
  logroot=B/'logs'/cid;logroot.mkdir(parents=True,exist_ok=True)
  for phase in PHASES:
   if (B/'PAUSE_NEW_DISPATCH').exists():return 2
   unknown=unresolved_dispatches(cid)
   if unknown:
    review.append(B/'RUN_EVENTS.jsonl',{'utc':now(),'event':'UNKNOWN_DISPATCH','case':cid,'records':unknown});return 3
   rec={'utc':now(),'event':'STAGE_START','case':cid,'phase':phase,'controller_pid':os.getpid(),'pass':pass_index}
   review.append(logroot/'events.jsonl',rec);print(json.dumps(rec),flush=True)
   stamp=uuid.uuid4().hex[:10]
   with (logroot/f'{phase}_{stamp}.stdout').open('xb') as stdout,(logroot/f'{phase}_{stamp}.stderr').open('xb') as stderr:
    child=subprocess.Popen([sys.executable,'-B','-u',str(B/'phase.py'),cid,phase],cwd=ROOT,stdout=stdout,stderr=stderr,env={**os.environ,'PYTHONUTF8':'1'})
    put(logroot/f'{phase}_{stamp}.process.json',{'pid':child.pid,'case':cid,'phase':phase,'utc':now()})
    rc=child.wait()
   review.append(logroot/'events.jsonl',{'utc':now(),'event':'STAGE_EXIT','case':cid,'phase':phase,'returncode':rc,'log':f'{phase}_{stamp}.stdout','error_log':f'{phase}_{stamp}.stderr'})
   faults=shared_faults(cid)
   if faults:put(logroot/f'CAPACITY_{stamp}.json',{'utc':now(),'case':cid,'phase':phase,'source_terminals':faults,'reduce_future_parallelism_to':1})
   if rc:
    detail=(logroot/f'{phase}_{stamp}.stdout').read_text(encoding='utf-8',errors='replace')+(logroot/f'{phase}_{stamp}.stderr').read_text(encoding='utf-8',errors='replace')
    if any(s in detail for s in ['ISOLATION_VIOLATION','Instruction sources changed','Model/effort mismatch','Frozen source changed','Official CLI binding changed']):
     pause=B/'PAUSE_NEW_DISPATCH'
     if not pause.exists():write(pause,f'Systemic runtime/input check requires repair: {cid}/{phase}; see {logroot}\n')
    if not faults and any(s in detail.lower() for s in ['serveroverloaded','model is at capacity','responseStreamDisconnected'.lower(),'httpConnectionFailed'.lower()]):
     put(logroot/f'CAPACITY_{stamp}.json',{'utc':now(),'case':cid,'phase':phase,'reduce_future_parallelism_to':1})
    # Keep the exact failure, don't re-score semantic concerns or start a new vote.
    return rc
  marker=B/'completed'/f'{cid}.json'
  if not marker.exists():put(marker,{'case_id':cid,'utc':now(),'score_sha256':sha(K/'scores'/f'{cid}.json'),'reference_sha256':sha(K/'references'/f'{cid}.json'),'scope':'four generation paths and six key-process scored outputs'})
  return 0

def run():
 verify_freeze();stamp=now().replace(':','').replace('+','_');logs=B/'controllers'/stamp;logs.mkdir(parents=True)
 with review.exclusive(B/'CONTROLLER.lock'):
  put(logs/'START.json',{'pid':os.getpid(),'utc':now(),'initial_parallel_cases':2,'maximum_parallel_cases':4,'promotion':'first two real candidate stages completed without capacity/connection failures','per_case_model_requests':1,'scope':'frozen all-failed B0 roster','token_limits_enabled':False})
  cases=[r['case_id'] for r in selected()];pending=cases[:];active={};exit_status='STOPPED';error=None;parallel=2;throttled=False
  try:
   for pass_index in [1,2]:
    queue=pending[:];pending=[]
    while queue or active:
     if list((B/'logs').glob('*/CAPACITY_*.json')):
      parallel=1;throttled=True
     if parallel==2 and not throttled:
      probes=[RUNROOT/'reference'/cid/'attempt_01' for cid in cases[:2]]
      ready=all((p/'RESULT_LOCK.json').exists() and read(p/'RESULT_LOCK.json')['status']=='COMPLETE' and (p/'TERMINAL.json').exists() and read(p/'TERMINAL.json')['turn']['status']=='completed' and read(p/'PROCESS_EXIT.json')['exited'] for p in probes)
      if ready:
       parallel=4;review.append(B/'RUN_EVENTS.jsonl',{'utc':now(),'event':'PARALLEL_RAMP','from':2,'to':4,'basis':'first two actual candidate reference requests completed; no extra test calls'})
     while queue and len(active)<parallel and not (B/'PAUSE_NEW_DISPATCH').exists():
      cid=queue.pop(0)
      if (B/'completed'/f'{cid}.json').exists():
       completed=read(B/'completed'/f'{cid}.json')
       assert sha(K/'scores'/f'{cid}.json')==completed['score_sha256'] and sha(K/'references'/f'{cid}.json')==completed['reference_sha256'],'Completed result changed'
       continue
      out=(logs/f'{cid}_pass{pass_index}.log').open('xb')
      p=subprocess.Popen([sys.executable,'-B','-u',str(B/'controller.py'),'case',cid,str(pass_index)],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1'})
      active[cid]=(p,out);review.append(B/'RUN_EVENTS.jsonl',{'utc':now(),'event':'CASE_DISPATCH','case':cid,'pid':p.pid,'pass':pass_index,'active_cases':list(active)})
     for cid,(p,out) in list(active.items()):
      rc=p.poll()
      if rc is None:continue
      out.close();del active[cid]
      review.append(B/'RUN_EVENTS.jsonl',{'utc':now(),'event':'CASE_EXIT','case':cid,'pid':p.pid,'returncode':rc,'pass':pass_index})
      if rc:
       pending.append(cid)
       if list((B/'logs'/cid).glob('CAPACITY_*.json')):parallel=1;throttled=True
     if (B/'PAUSE_NEW_DISPATCH').exists():
      pending+=queue;queue=[]
     if queue or active:time.sleep(5)
    if not pending or (B/'PAUSE_NEW_DISPATCH').exists():break
    # One later pass only. Existing locks/terminals remain the authority, not directory existence.
    time.sleep(60)
   exit_status='COMPLETE' if not pending else 'PARTIAL_PENDING'
   put(logs/'OUTCOME.json',{'utc':now(),'status':exit_status,'pending':pending,'known_complete_count':48+len(list((B/'completed').glob('*.json'))),'all_execution_count':len(read(B/'FULL_MANIFEST.json')['cases'])})
   # Final export is offline, never dispatches a model or adds a case.
   subprocess.run([sys.executable,'-B',str(B/'summarize.py')],cwd=ROOT,check=True)
  except Exception as e:error={'error':str(e),'traceback':traceback.format_exc()};raise
  finally:
   # Do not kill valid children; wait for case boundaries before this controller exits.
   for cid,(p,out) in active.items():p.wait();out.close()
   put(logs/'EXIT.json',{'utc':now(),'pid':os.getpid(),'status':exit_status,'error':error,'active_case_processes':[]})

if __name__=='__main__':
 if len(sys.argv)>1 and sys.argv[1]=='case':sys.exit(case_job(sys.argv[2],int(sys.argv[3])))
 else:run()
