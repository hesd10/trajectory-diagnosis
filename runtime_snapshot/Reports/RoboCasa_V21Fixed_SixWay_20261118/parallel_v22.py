"""Four independent process slots over unchanged frozen generation/review functions.
No new cases, models, prompts, scores, token limits or credentials.
"""
import pathlib,sys,json,os,time,subprocess,uuid,argparse,traceback
HERE=pathlib.Path(__file__).resolve().parent;H=HERE
sys.path.insert(0,str(H));sys.dont_write_bytecode=True
import run_v2 as gen
from run_v2 import ROOT,RUN,CASES,read,put,sha,now,review,verify_lock
from settings import MODES
MAX_SLOTS=4
def verify_version():
 f=read(HERE/'PARALLEL_FREEZE.json')
 assert sha(HERE/'PARALLEL_FREEZE.json')==read(HERE/'PARALLEL_FREEZE.lock.json')['sha256']
 assert f['max_slots']==MAX_SLOTS and f['cases']==CASES and f['modes']==MODES
 assert sha(H/'FREEZE.json')==f['parent_freeze_sha256']
 for n,h in f['files'].items():assert sha(HERE/n)==h,'Parallel source changed'
 gen.frozen()
def key(job):return '_'.join(job)
def jobs(phase):
 assert phase in ['generation','score']
 return [(phase,c,m) for i,c in enumerate(CASES) for m in (MODES if i%2==0 else list(reversed(MODES)))] if phase=='generation' else [(phase,c,'review') for c in CASES]
def complete(job,entries):
 phase,c,mode=job
 if phase=='generation':
  index=H/'generation_index'/f'{c}_{mode}.json'
  if not index.exists():
   attempts=existing_attempts(job)
   if not attempts:return False
   assert all(p.is_dir() for p in attempts) and [p.name for p in attempts]==[f'attempt_{i:02d}' for i in range(1,len(attempts)+1)],'Invalid or noncontiguous generation attempts'
   latest=attempts[-1]
   if not (latest/'RESULT_LOCK.json').exists():return False
   if verify_lock(latest)['status']!='COMPLETE':return False
   gen.verify_generation_binding(entries[c],latest,mode)
   # Recover a deterministic missing index only; never select an older answer
   # across a later incomplete/unknown Attempt, and never invoke a model here.
   put(index,{'path':str(latest.relative_to(ROOT)),'lock_sha256':sha(latest/'RESULT_LOCK.json')})
   audit=RUN/'parallel4/index_recovery';audit.mkdir(parents=True,exist_ok=True)
   put(audit/(key(job)+'_'+uuid.uuid4().hex+'.json'),{'job':job,'utc':now(),'path':str(latest.relative_to(ROOT)),'lock_sha256':sha(latest/'RESULT_LOCK.json'),'reason':'COMPLETE source verified; missing index reconstructed without model dispatch'})
  p=gen.generation_path(c,mode);assert verify_lock(p)['status']=='COMPLETE';gen.verify_generation_binding(entries[c],p,mode);return True
 p=H/'scores'/f'{c}.json'
 if not p.exists():return False
 import score_v2
 # score() takes its frozen, COMPLETE fast path; it never dispatches with a
 # valid target. Invalid targets raise; absence is checked before this call.
 score_v2.score(entries[c]);return True
def existing_attempts(job):
 phase,c,mode=job
 return sorted((RUN/phase/(c+'_'+mode if phase=='generation' else c)).glob('attempt_*'))
def terminal_problem(job,p,d):
 if d.get('unresolved_active_turn'):return 'unresolved turn'
 if job[0]=='generation':
  terms=d.get('confirmed_turn_terminals',{})
  dispatched=d.get('thread') or list(p.glob('DISPATCH_*.json'))
  if dispatched and not terms:return 'known Thread/dispatch without server terminal'
  active=d.get('active_turn')
  if active and active not in terms:return 'latest Turn has no server terminal'
 else:
  if (p/'DISPATCH.json').exists() or (p/'TURN.json').exists():
   if not (p/'TERMINAL.json').exists() or not (p/'OUTCOME.json').exists():return 'review terminal/outcome missing'
   t=read(p/'TERMINAL.json');o=read(p/'OUTCOME.json')
   if o.get('status') not in ['completed','failed','interrupted'] or t.get('turn',{}).get('status')!=o['status']:return 'review terminal unknown/inconsistent'
   if (p/'DISPATCH.json').exists() and read(p/'DISPATCH.json')['thread']!=t.get('threadId'):return 'review Thread mismatch'
   if (p/'TURN.json').exists() and read(p/'TURN.json')['turnId']!=t['turn']['id']:return 'review Turn mismatch'
 return None
def assert_no_unknown_inflight(all_jobs):
 from exit_check import process_birth
 for job in all_jobs:
  for p in existing_attempts(job):
   assert p.is_dir(),'Unremoved dispatch barrier or invalid attempt path: '+str(p)
   ex=p/'EXECUTION.json';px=p/'PROCESS_EXIT.json';pr=p/'PROCESS.json'
   if not ex.exists():raise RuntimeError('UNKNOWN_INFLIGHT: no execution terminal '+str(p))
   d=read(ex)
   issue=terminal_problem(job,p,d)
   if issue:raise RuntimeError('UNKNOWN_INFLIGHT: '+issue+' '+str(p))
   if pr.exists():
    assert px.exists() and read(px).get('exited') is True,'UNKNOWN_INFLIGHT: missing process exit '+str(p)
    birth=process_birth(read(pr)['pid'])
    if birth is not None:
     import datetime
     ended=datetime.datetime.fromisoformat(read(px)['utc']).timestamp()
     assert birth>ended+1,'UNKNOWN_INFLIGHT: original model process alive '+str(p)
def shared_failure(detail):
 return any(x in detail for x in ['usageLimit','usage limit','ISOLATION','login','401','Official CLI','Frozen source','UNKNOWN_INFLIGHT','serverOverloaded'])
def failure_sources(job):
 paths=existing_attempts(job)
 if not paths:return {'attempt':None}
 p=paths[-1];ex=p/'EXECUTION.json'
 if not ex.exists():return {'attempt':str(p),'state':'UNKNOWN_INFLIGHT'}
 d=read(ex)
 issue=terminal_problem(job,p,d)
 return {'attempt':str(p),'error':d.get('error'),'unresolved_active_turn':d.get('unresolved_active_turn'),
         'state':'UNKNOWN_INFLIGHT' if issue else 'TERMINAL_CHECKED','terminal_problem':issue,
         'terminal_errors':[v.get('turn',{}).get('error') for v in d.get('confirmed_turn_terminals',{}).values()],
         'review_terminal_error':read(p/'TERMINAL.json').get('turn',{}).get('error') if (p/'TERMINAL.json').exists() else None}
def worker(lease_path):
 verify_version();lease_path=lease_path.resolve()
 assert lease_path.is_relative_to((RUN/'parallel4').resolve()) and lease_path.name.endswith('.lease.json')
 lease=read(lease_path);assert lease['controller_pid']==os.getppid(),'Worker must be launched by owning controller'
 assert lease['parallel_freeze_sha256']==sha(HERE/'PARALLEL_FREEZE.json')
 controller=read(lease_path.parent/'CONTROLLER.json')
 assert controller['pid']==lease['controller_pid'] and controller['run_id']==lease['run_id']==lease_path.parent.name,'Lease/controller identity mismatch'
 assert controller['parallel_freeze_sha256']==lease['parallel_freeze_sha256'] and controller['max_slots']==MAX_SLOTS,'Lease/controller configuration mismatch'
 job=tuple(lease['job']);assert job in jobs(job[0]),'Job outside authorized scope'
 entries={e['case_id']:e for e in read(H/'DEVELOPMENT_MANIFEST.json')['cases']}
 result=lease_path.with_name(lease_path.name.replace('.lease.json','.result.json'));assert not result.exists()
 phase,c,mode=job;error=None;ok=False
 locks=RUN/'parallel_path_locks';locks.mkdir(exist_ok=True)
 with review.exclusive(locks/(key(job)+'.lock')):
  try:
   assert_no_unknown_inflight([job]);gen.install()
   if phase=='generation':
    try:gen.generation(entries[c],mode)
    except Exception:
     paths=existing_attempts(job);assert paths
     gen.recoverable(paths[-1]);time.sleep(30);gen.generation(entries[c],mode)
   else:
    import score_v2
    score_v2.score(entries[c])
   assert complete(job,entries),'Result did not meet original completion conditions'
   ok=True
  except Exception as e:error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
  finally:
   sources=failure_sources(job) if error else {}
   detail=json.dumps({'error':error,'sources':sources})
   put(result,{'job':job,'pid':os.getpid(),'utc':now(),'success':ok,'error':error,'failure_sources':sources,'shared_failure':(shared_failure(detail) or bool(sources.get('unresolved_active_turn'))) if error else False})
 return 0 if ok else 2
def run_pool(work,entries,session):
 pending=list(work);running={};failures=[];stop=False
 while pending or running:
  try:
   while pending and len(running)<MAX_SLOTS and not stop:
    job=pending.pop(0)
    if complete(job,entries):print('REUSE',key(job),flush=True);continue
    lease=session/(key(job)+'.lease.json');put(lease,{'job':job,'controller_pid':os.getpid(),'run_id':session.name,'utc':now(),'parallel_freeze_sha256':sha(HERE/'PARALLEL_FREEZE.json')})
    stdout=open(session/(key(job)+'.stdout.log'),'x',encoding='utf-8');stderr=open(session/(key(job)+'.stderr.log'),'x',encoding='utf-8')
    try:
     proc=subprocess.Popen([sys.executable,'-u',str(pathlib.Path(__file__).resolve()),'worker','--lease',str(lease)],cwd=str(ROOT),stdout=stdout,stderr=stderr,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except Exception:
     stdout.close();stderr.close();raise
    running[proc.pid]=(proc,job,lease,stdout,stderr)
    put(session/(key(job)+'.process.json'),{'pid':proc.pid,'utc':now(),'job':job})
    print('SLOT_START',proc.pid,key(job),'active_slots',len(running),now(),flush=True)
  except Exception as e:
   failures.append({'job':job,'status':'LOCAL_SCHEDULER_ERROR','error':str(e),'traceback':traceback.format_exc()});stop=True
  for pid,item in list(running.items()):
   proc,job,lease,stdout,stderr=item;rc=proc.poll()
   if rc is None:continue
   stdout.close();stderr.close();del running[pid]
   result=lease.with_name(lease.name.replace('.lease.json','.result.json'))
   if not result.exists():
    failures.append({'job':job,'status':'UNKNOWN_WORKER_EXIT','returncode':rc});stop=True
   else:
    try:
     d=read(result);assert tuple(d['job'])==job and d['pid']==pid,'Worker result identity mismatch'
     if not d['success'] or rc!=0:failures.append(d);stop=stop or d['shared_failure']
     else:assert complete(job,entries),'Worker success missing original valid result'
    except Exception as e:failures.append({'job':job,'status':'RESULT_VALIDATION_ERROR','error':str(e)});stop=True
   print('SLOT_EXIT',pid,key(job),'returncode',rc,'active_slots',len(running),now(),flush=True)
  if stop and not running:break
  if running:time.sleep(3)
 return failures,pending
def main():
 verify_version();RUN.mkdir(parents=True,exist_ok=True)
 with review.exclusive(RUN/'controller.lock'):
  entries={e['case_id']:e for e in read(H/'DEVELOPMENT_MANIFEST.json')['cases']}
  assert_no_unknown_inflight(jobs('generation')+jobs('score'))
  session=RUN/'parallel4'/('run_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]);session.mkdir(parents=True)
  put(session/'CONTROLLER.json',{'pid':os.getpid(),'run_id':session.name,'utc':now(),'max_slots':MAX_SLOTS,'parent_freeze_sha256':sha(H/'FREEZE.json'),'parallel_freeze_sha256':sha(HERE/'PARALLEL_FREEZE.json')})
  failures=[];pending=[]
  try:
   failures,pending=run_pool(jobs('generation'),entries,session)
   if failures or pending:return
   assert all(complete(j,entries) for j in jobs('generation'))
   marker=H/'GENERATION_COMPLETE_development8.json';locks={c+'_'+m:sha(gen.generation_path(c,m)/'RESULT_LOCK.json') for c in CASES for m in MODES}
   if marker.exists():assert read(marker)['locks']==locks
   else:put(marker,{'utc':now(),'locks':locks})
   failures,pending=run_pool(jobs('score'),entries,session)
   if failures or pending:return
   assert all(complete(j,entries) for j in jobs('score'))
   marker=H/'ANONYMOUS_COMPLETE_development8.json';locks={c:sha(H/'scores'/f'{c}.lock.json') for c in CASES}
   if marker.exists():assert read(marker)['locks']==locks
   else:put(marker,{'utc':now(),'locks':locks})
   import finish_sixway
   finish_sixway.main()
  finally:put(session/'CONTROLLER_EXIT.json',{'utc':now(),'failures':failures,'not_dispatched':pending,'no_more_dispatch':True,'parent_exit_does_not_terminate_inflight_workers':True})
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('role',choices=['controller','worker']);ap.add_argument('--lease',type=pathlib.Path);a=ap.parse_args()
 if a.role=='worker':
  assert a.lease;sys.exit(worker(a.lease))
 else:main()
