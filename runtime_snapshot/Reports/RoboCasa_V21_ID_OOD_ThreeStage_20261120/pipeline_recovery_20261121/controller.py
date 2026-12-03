"""Four existing worker slots, one execution per process; no quality feedback scheduling."""
from runtime import *
import os,subprocess,time,traceback,datetime,contextlib,msvcrt

@contextlib.contextmanager
def model_slot():
 # Worker-owned OS locks survive a controller exit; the OS releases them only
 # when that worker exits. A new controller cannot add a fifth active worker.
 files=[];chosen=None
 try:
  while chosen is None:
   for i in range(4):
    p=LEGACY_RUN/f'model_slot_{i}.lock';f=p.open('a+b')
    if not f.tell():f.write(b'0');f.flush()
    f.seek(0)
    try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:f.close();continue
    chosen=f;break
   if chosen is None:
    if (H/'PAUSE_VALIDATION_DISPATCH.json').exists():raise RuntimeError('New worker waiting for slot; dispatch paused')
    time.sleep(5)
  yield
 finally:
  if chosen is not None:chosen.seek(0);msvcrt.locking(chosen.fileno(),msvcrt.LK_UNLCK,1);chosen.close()

def atomic(p,data):
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.pending');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)

def worker(cid):
 from generate import baseline,chain
 from assess import assess,check_target,generation_path
 verify_freeze();assert cid in rows();RUN.mkdir(parents=True,exist_ok=True)
 with model_slot(),review.exclusive(LEGACY_RUN/f'{cid}.run.lock'),review.exclusive(RUN/f'{cid}.run.lock'):
  verify_freeze()
  prepare_base(cid);install_transport();fail=[]
  for stage in ['reference']+read(CODE/'RUN_PLAN.json')['method_order'][cid]+['score']+(['repeat'] if cid in selection()['repeat_review_case_ids'] else []):
   if (H/'PAUSE_VALIDATION_DISPATCH.json').exists():break
   atomic(H/'status'/f'{cid}.json',{'case_id':cid,'pid':os.getpid(),'stage':stage,'state':'RUNNING','utc':now(),'failures':fail})
   try:
    assert shutil.disk_usage(ROOT).free>512*1024**2,'Insufficient disk for reliable persistence'
    if stage in ['reference','score','repeat']:assess(cid,stage)
    elif stage in ['direct','reflect']:baseline(cid,stage)
    else:chain(cid,stage)
   except Exception as e:
    fail.append({'stage':stage,'type':type(e).__name__,'error':str(e),'traceback':traceback.format_exc()});print('STAGE_ISOLATED',cid,stage,type(e).__name__,str(e),flush=True)
    # An unknown turn or configuration/identity drift is not retried here.
    # Other independent cases remain eligible; global auth/disk issues stop
    # only new workers, leaving active requests to obtain their terminals.
    if any(t in str(e) for t in ['LOCAL_INITIALIZATION_FAILURE','usageLimit','usage limit','401','invalid_jwt','Insufficient disk','ISOLATION','Frozen source changed','Model/effort mismatch']):
     note=H/'PAUSE_VALIDATION_DISPATCH.json'
     if not note.exists():put(note,{'utc':now(),'case_id':cid,'stage':stage,'error':str(e)})
     break
  try:
   for method in METHODS:generation_path(cid,method)
   complete=check_target(cid,'reference') and check_target(cid,'score') and (cid not in selection()['repeat_review_case_ids'] or check_target(cid,'repeat'))
  except Exception as e:
   complete=False;fail.append({'stage':'completion_verification','type':type(e).__name__,'error':str(e)})
  atomic(H/'status'/f'{cid}.json',{'case_id':cid,'pid':os.getpid(),'state':'COMPLETE' if complete else 'NEEDS_RECOVERY','utc':now(),'failures':fail})
  return 0 if complete else 1

def run(slots,case_ids=None):
 assert 1<=slots<=4;verify_freeze();RUN.mkdir(parents=True,exist_ok=True)
 from assess import check_target
 with review.exclusive(LEGACY_RUN/'controller.lock'),review.exclusive(RUN/'controller.lock'):
  queue=list(rows()) if case_ids is None else list(case_ids);assert queue and len(queue)==len(set(queue)) and set(queue)<=set(rows());active={};finished=[];began=now()
  while queue or active:
   while queue and len(active)<slots and not (H/'PAUSE_VALIDATION_DISPATCH.json').exists():
    if not (H/'base_inputs'/queue[0]/'INPUT_LOCK.json').exists():break
    cid=queue.pop(0);logdir=H/'logs';logdir.mkdir(exist_ok=True);stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S');p=logdir/f'{cid}_{stamp}.log';f=p.open('xb')
    proc=subprocess.Popen([sys.executable,str(CODE/'controller.py'),'worker',cid],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));active[cid]=(proc,f,p)
    print('WORKER_STARTED',cid,proc.pid,str(p),flush=True)
   for cid,(proc,f,p) in list(active.items()):
    if proc.poll() is not None:f.close();finished.append({'case_id':cid,'exit_code':proc.returncode,'log':str(p.relative_to(ROOT))});del active[cid]
   atomic(H/'CONTROLLER_STATUS.json',{'pid':os.getpid(),'started':began,'utc':now(),'slots':slots,'active':{c:{'pid':v[0].pid,'log':str(v[2].relative_to(ROOT))} for c,v in active.items()},'queued':queue,'finished':finished,'state':'RUNNING' if active or queue else 'EXITING'})
   if not active and (H/'PAUSE_VALIDATION_DISPATCH.json').exists():break
   if active or queue:time.sleep(10)
  atomic(H/'CONTROLLER_EXIT.json',{'pid':os.getpid(),'utc':now(),'finished':finished,'queued':queue,'active':[],'state':'EXITED'})
  # The summarizer exports all assigned PENDING stages before its quality gate.
  # Failure/pause closeout must retain those rows as well as successful cases.
  from summarize import main
  main()

if __name__=='__main__':
 if sys.argv[1]=='worker':sys.exit(worker(sys.argv[2]))
 elif sys.argv[1]=='run':run(int(sys.argv[2]),sys.argv[3:] or None)
