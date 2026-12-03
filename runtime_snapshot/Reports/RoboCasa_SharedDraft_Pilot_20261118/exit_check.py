"""Unchanged process-exit verification from V2.1 exporter; no process mutations."""
import ctypes,datetime
from run_v2 import RUN,ROOT,read
def process_birth(pid):
    kernel=ctypes.windll.kernel32
    kernel.OpenProcess.restype=ctypes.c_void_p
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle:return None
    try:
        code=ctypes.c_ulong();assert kernel.GetExitCodeProcess(ctypes.c_void_p(handle),ctypes.byref(code))
        if code.value!=259:return None
        times=[ctypes.c_ulonglong() for _ in range(4)]
        assert kernel.GetProcessTimes(ctypes.c_void_p(handle),*[ctypes.byref(t) for t in times])
        return times[0].value/10_000_000-11644473600
    finally:kernel.CloseHandle(ctypes.c_void_p(handle))

def terminal_check():
    missing=[];reused=[]
    for p in RUN.glob('*/*/attempt_*/PROCESS.json'):
        e=p.parent/'PROCESS_EXIT.json'
        if not e.exists() or not read(e).get('exited'):missing.append(str(p.relative_to(ROOT)))
        else:
            born=process_birth(read(p)['pid'])
            if born is not None:
                ended=datetime.datetime.fromisoformat(read(e)['utc']).timestamp()
                if born>ended+1:reused.append({'original_process':str(p.relative_to(ROOT)),'note':'PID now belongs to a later process; original exit receipt preserved'})
                else:missing.append(str(p.relative_to(ROOT))+': original process may still be alive')
    for p in RUN.glob('*/*/attempt_*/EXECUTION.json'):
        if read(p).get('unresolved_active_turn'):missing.append(str(p.relative_to(ROOT))+': unresolved turn')
    assert not missing,'Unverified process/turn state: '+str(missing)
    return {'checked_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'missing':missing,'reused_pids':reused,'model_dispatch_performed_by_exporter':False}

