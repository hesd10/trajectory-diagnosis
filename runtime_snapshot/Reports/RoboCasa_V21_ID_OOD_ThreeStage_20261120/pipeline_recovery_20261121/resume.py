"""One real pending reference, then the existing four-slot stage-1 queue."""
from runtime import *
import controller,assess,os,traceback

def main():
    verify_freeze()
    checked=read(CODE/'INDEPENDENT_REVIEW.json')
    assert checked['status']=='PASS' and checked['freeze_sha256']==sha(CODE/'FREEZE.json')
    assert not (H/'PAUSE_VALIDATION_DISPATCH.json').exists(),'Unresolved dispatch hold'
    RUN.mkdir(parents=True,exist_ok=True)
    cid=read(CODE/'RUN_PLAN.json')['case_order'][0]
    assert cid=='C001'
    with review.exclusive(LEGACY_RUN/'controller.lock'),review.exclusive(RUN/'controller.lock'),controller.model_slot(),review.exclusive(LEGACY_RUN/f'{cid}.run.lock'),review.exclusive(RUN/f'{cid}.run.lock'):
        verify_freeze()
        prepare_base(cid);install_transport()
        assess.assess(cid,'reference')
        assert assess.check_target(cid,'reference')
        assert not (H/'PAUSE_VALIDATION_DISPATCH.json').exists(),'Real result saved, but a dispatch hold remains'
        if not (CODE/'REAL_STAGE_VALIDATED.json').exists():
            put(CODE/'REAL_STAGE_VALIDATED.json',{'case_id':cid,'stage':'reference','pid':os.getpid(),'utc':now(),'source_lock_sha256':sha(H/'references'/f'{cid}.lock.json'),'freeze_sha256':sha(CODE/'FREEZE.json')})
        print('REAL_STAGE_VALIDATED',cid,'reference',now(),flush=True)
    controller.run(4)

if __name__=='__main__':
    try:main()
    except Exception as e:
        path=CODE/('RESUME_ERROR_'+str(os.getpid())+'.json')
        if not path.exists():put(path,{'utc':now(),'type':type(e).__name__,'error':str(e),'traceback':traceback.format_exc(),'new_dispatch':'STOPPED; inspect before retry'})
        raise
