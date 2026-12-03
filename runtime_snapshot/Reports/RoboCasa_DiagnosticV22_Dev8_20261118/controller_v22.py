"""Existing serial lifecycle with fixed/active capability on each of eight cases."""
import os,time,json
from run_v2 import *
from settings import MODES
def main():
 frozen();RUN.mkdir(parents=True,exist_ok=True)
 with review.exclusive(RUN/'controller.lock'):
  log=RUN/('controller_'+time.strftime('%Y%m%d_%H%M%S')+'.json')
  put(log,{'pid':os.getpid(),'utc':now(),'cases':CASES,'modes':MODES,'serial':True});install();errors=[]
  try:
   for entry in read(H/'DEVELOPMENT_MANIFEST.json')['cases']:
    shared_stop=False
    for mode in MODES:
     try:
      try:generation(entry,mode)
      except Exception:
       paths=sorted((RUN/'generation'/(entry['case_id']+'_'+mode)).glob('attempt_*'))
       assert paths,'No attempt to reconcile'
       recoverable(paths[-1]);time.sleep(30);generation(entry,mode)
     except Exception as e:
      errors.append({'case_id':entry['case_id'],'mode':mode,'error':str(e)});print('PATH_STOP',entry['case_id'],mode,str(e),flush=True)
      paths=sorted((RUN/'generation'/(entry['case_id']+'_'+mode)).glob('attempt_*'))
      ex=read(paths[-1]/'EXECUTION.json') if paths and (paths[-1]/'EXECUTION.json').exists() else {}
      detail=str(e)+json.dumps(ex)
      if not ex.get('confirmed_turn_terminals') or ex.get('unresolved_active_turn') or any(k in detail for k in ['usageLimit','ISOLATION','login','401','Official CLI','Frozen source']):shared_stop=True;break
    if shared_stop:break
   if not errors:
    marker=H/'GENERATION_COMPLETE_development8.json'
    locks={c+'_'+m:sha(generation_path(c,m)/'RESULT_LOCK.json') for c in CASES for m in MODES}
    if marker.exists():assert read(marker)['locks']==locks
    else:put(marker,{'utc':now(),'locks':locks})
    import score_v2
    errors+=score_v2.execute('development8')
  finally:put(log.with_name(log.stem+'_EXIT.json'),{'utc':now(),'errors':errors,'no_more_dispatch':True})
  if not errors:
   import finish_v22
   finish_v22.main()
if __name__=='__main__':main()
