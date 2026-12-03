"""Reuse serial V2 lifecycle; two fixed phases, explicit locked pilot gate."""
import argparse,os,time,json
from run_v2 import *
from settings import members
from gate_v21 import assert_authorized
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--phase',required=True,choices=['pilot','development24']);a=ap.parse_args()
    group=a.phase;required=members(group);frozen()
    for c in required:assert_authorized(c)
    RUN.mkdir(parents=True,exist_ok=True)
    with review.exclusive(RUN/'controller.lock'):
        log=RUN/('controller_'+group+'_'+time.strftime('%Y%m%d_%H%M%S')+'.json')
        put(log,{'pid':os.getpid(),'utc':now(),'scope':required,'serial':True});install();errors=[]
        try:
            for entry in read(H/'DEVELOPMENT_MANIFEST.json')['cases']:
                if entry['case_id'] not in required:continue
                try:
                    try:generation(entry)
                    except Exception:
                        paths=sorted((RUN/'generation'/entry['case_id']).glob('attempt_*'))
                        assert paths,'No model attempt to recover'
                        recoverable(paths[-1]);time.sleep(30);generation(entry)
                except Exception as e:
                    errors.append({'case_id':entry['case_id'],'error':str(e)});print('CASE_STOP',entry['case_id'],str(e),flush=True)
                    paths=sorted((RUN/'generation'/entry['case_id']).glob('attempt_*'))
                    ex=read(paths[-1]/'EXECUTION.json') if paths and (paths[-1]/'EXECUTION.json').exists() else {}
                    detail=str(e)+json.dumps(ex)
                    if not ex.get('confirmed_turn_terminals') or ex.get('unresolved_active_turn') or any(k in detail for k in ['usageLimit','ISOLATION','login','401','Official CLI','Frozen source']):break
            if not errors:
                marker=H/('GENERATION_COMPLETE_'+group+'.json')
                if not marker.exists():put(marker,{'utc':now(),'locks':{c:sha(generation_path(c)/'RESULT_LOCK.json') for c in required}})
                import score_v2
                errors+=score_v2.execute(group)
        finally:put(log.with_name(log.stem+'_EXIT.json'),{'utc':now(),'errors':errors,'no_more_dispatch':True,'phase':group})
if __name__=='__main__':main()
