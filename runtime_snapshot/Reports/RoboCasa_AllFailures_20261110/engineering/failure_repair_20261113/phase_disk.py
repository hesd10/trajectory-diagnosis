"""One bounded recovery for locked disk failures proven to precede inference."""
import sys,pathlib,json,shutil,time
HERE=pathlib.Path(__file__).resolve().parent
# Keep the repair-local binding and transport wrappers ahead of the historical
# Reports-root modules. The latter remain the frozen implementation fallback;
# they must not shadow the reviewed recovery binding.
sys.path.insert(0,str(HERE.parents[1]))
sys.path.insert(0,str(HERE))
from common import *
import stage_runner_patch
import phase as original
V=B/'engineering/resume_20261110_2015'
sys.path.insert(0,str(V))
sys.path.insert(0,str(HERE))
import phase_resume as prior
# phase_resume imports the historical Reports-root path at index 0. Restore
# the reviewed repair directory before any binding/transport import below.
while str(HERE) in sys.path:
    sys.path.remove(str(HERE))
sys.path.insert(0, str(HERE))
K=ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110'
SAFE_SENT={'initialize','initialized','account/read','thread/read','thread/turns/list'}

def pre_dispatch_failure(p):
    assert verify_lock(p)['status']=='INCOMPLETE','Not an incomplete locked attempt'
    assert read(p/'PROCESS_EXIT.json')['exited'] is True,'Process exit unknown'
    assert not list(p.glob('DISPATCH*.json')) and not (p/'thread_start.json').exists() and not (p/'thread_resume.json').exists(),'Possible model dispatch'
    assert not list(p.glob('*TERMINAL.json')) and not list(p.glob('terminal_*.json')) and not list(p.glob('turn_input_*.json')),'Possible model work'
    lines=(p/'app_server.jsonl').read_text(encoding='utf-8').splitlines()
    messages=[json.loads(s) for s in lines]
    sent=[x.get('message',{}).get('method') for x in messages if x.get('direction')=='send']
    assert sent and set(sent)<=SAFE_SENT and sent[0]=='initialize','Unexpected outgoing RPC'
    assert not any(str(x.get('message',{}).get('method','')).startswith(('turn/','item/')) for x in messages if x.get('direction')=='receive'),'Unexpected inference notification'
    for name in ['RAW_REVIEW.md','REPORT.md','RAW.txt','STREAM.jsonl','ACCESS.jsonl','IMAGE_ACCESS.jsonl','USAGE_EVENTS.jsonl']:
        f=p/name
        assert not f.exists() or not f.read_text(encoding='utf-8').strip(),'Unexpected model/evidence artifact: '+name
    assert not (p/'delivered_images').exists() or not any((p/'delivered_images').rglob('*.png')),'Unexpected image delivery'
    err=read(p/'EXECUTION.json')['error'];stderr=(p/'app_server.stderr.txt').read_text(encoding='utf-8',errors='replace')
    assert err and ('(os error 112)' in stderr or 'disk I/O error' in str(err)),'Not the preserved disk failure'
    return {'source':str(p.relative_to(ROOT)),'source_lock_sha256':sha(p/'RESULT_LOCK.json'),'sent_methods':sent,'status':'INFRA_FAILURE_BEFORE_DISPATCH','usage':None}

def pause_disk(reason):
    try:write(B/'PAUSE_NEW_DISPATCH',json.dumps({'utc':now(),'reason':reason,'token_budget_gate':False}))
    except FileExistsError:pass

def check_space():
    for p in [pathlib.Path.home()/'.codex',ROOT]:
        if shutil.disk_usage(p).free < 5*1024**3:
            pause_disk('Insufficient free filesystem space (<5 GiB) at '+str(p))
            raise RuntimeError('Storage capacity low; no new stage dispatch')

def verify_repair():
    prior.verify_repair();verify_freeze()
    f=HERE/'FREEZE.json';d=read(f);assert sha(f)==read(HERE/'FREEZE.lock.json')['sha256']
    for name,h in d['files'].items():assert sha(HERE/name)==h,'Disk recovery source changed'
    for rel,h in read(HERE/'SOURCE_HASHES.json').items():assert sha(ROOT/rel)==h,'Original runtime changed'

def run_candidate(row,record):
    import evaluate,materials,review
    cid=row['case_id'];old=ROOT/record['source'];out=RUNROOT/'reference'/cid/'attempt_infra_02';target=B/'references'/f'{cid}.json'
    if target.exists():
        l=read(target.with_suffix('.lock.json'));assert sha(target)==l['sha256'] and l['source_lock_sha256']==sha(out/'RESULT_LOCK.json')
        assert verify_lock(out)['status']=='COMPLETE';evaluate.validate_reference(read(target),cid);return target
    assert pre_dispatch_failure(old)==record
    claim=read(old/'CLAIM.json');assert claim['case_id']==cid and claim['phase']=='reference' and claim['selection_sha256']==sha(B/'SELECTION.json')
    assert read(old/'INPUT_HASHES.json')==materials.check(materials.prepare_reference(row))
    assert (old/'PROMPT.txt').read_text(encoding='utf-8')==(B/'REFERENCE_PROMPT.txt').read_text(encoding='utf-8')
    original_failed=RUNROOT/'reference'/cid/'attempt_01';terminal=prior.failed(original_failed)
    # These original quota requests have an explicit failed provider terminal
    # and exited local process. Their only later attempt had no inference RPC.
    # A current history lookup reports a missing rollout for an old request;
    # use explicit saved failed receipts rather than infer that it is in flight.
    turn=read(original_failed/'TURN.json');dispatch=read(original_failed/'DISPATCH.json')
    assert turn['threadId']==dispatch['thread']==terminal['threadId'] and turn['turnId']==terminal['turn']['id']
    assert read(original_failed/'CLAIM.json')['case_id']==cid
    assert not (original_failed/'RAW_REVIEW.md').read_text(encoding='utf-8').strip()
    access=original_failed/'ACCESS.jsonl'
    assert not access.exists() or not access.read_text(encoding='utf-8').strip(),'Partial reference work requires separate reconciliation'
    assert read(original_failed/'INPUT_HASHES.json')==read(old/'INPUT_HASHES.json')
    assert (original_failed/'PROMPT.txt').read_text(encoding='utf-8')==(old/'PROMPT.txt').read_text(encoding='utf-8')
    assert read(original_failed/'CLAIM.json')['selection_sha256']==sha(B/'SELECTION.json')
    Parent=review.Reviewer
    class Retry(Parent):
        def new_thread(self,prompt):
            put(self.output/'RECOVERY_SOURCE.json',{**record,'original_quota_terminal_sha256':sha(original_failed/'TERMINAL.json'),'original_exit_sha256':sha(original_failed/'PROCESS_EXIT.json'),'original_thread':terminal['threadId'],'decision_basis':'confirmed failed terminal plus exited process; subsequent attempt has no inference RPC; no previous reference output or tool investigation'})
            return super().new_thread(prompt)
    review.Reviewer=Retry
    try:return module('disk_candidate',HERE/'evaluate_disk.py').run(row,'reference')
    finally:review.Reviewer=Parent

def run_chain(row,kind,record):
    old=ROOT/record['source'];cid=row['case_id'];out=RUNROOT/kind/cid/'attempt_infra_02'
    effective=original.method_path(cid,kind)
    if effective:return original.save_method(cid,kind,effective)
    assert pre_dispatch_failure(old)==record
    original.verify_method_binding(cid,kind,old)
    assert read(old/'PARTIAL_STAGES.json')=={} and read(old/'QUESTION_LEDGER.json')=={},'Partial chain cannot be restarted'
    import retry_transport
    mod=module('disk_chain',HERE/'pilot_disk.py');mod.Client=retry_transport.Client
    mod.generation(row,kind)
    assert verify_lock(out)['status']=='COMPLETE';original.save_method(cid,kind,out)

def run_key(cid,phase,record,key):
    out=key.RUN/phase/cid/'attempt_infra_02'
    if out.exists() and (not (out/'RESULT_LOCK.json').exists() or verify_lock(out)['status']!='COMPLETE'):
        n=3
        while (key.RUN/phase/cid/f'attempt_repair_{n:02d}').exists():n+=1
        out=key.RUN/phase/cid/f'attempt_repair_{n:02d}'
    if (out/'RESULT_LOCK.json').exists() and verify_lock(out)['status']=='COMPLETE':
        return key.register(cid,phase,out)
    if key.accepted(cid,phase):return
    old=ROOT/record['source'];assert pre_dispatch_failure(old)==record
    claim=read(old/'CLAIM.json');assert claim['case_id']==cid and claim['phase']==phase and claim['freeze_sha256']==sha(key.w.FREEZE)
    dest=key.w.prepare_reference(cid) if phase=='reference' else key.w.prepare_score(cid)
    assert read(old/'INPUT_HASHES.json')==key.w.check(dest)
    prompt=(key.B/('REFERENCE_PROMPT.txt' if phase=='reference' else 'SCORE_PROMPT.txt')).read_text(encoding='utf-8')
    assert (old/'PROMPT.txt').read_text(encoding='utf-8')==prompt
    # Exact frozen function body, only its output attempt name differs.
    namespace=dict(vars(key.w));exec(compile((HERE/'key_stage_disk.py').read_text(encoding='utf-8'),str(HERE/'key_stage_disk.py'),'exec'),namespace)
    namespace['run_stage'](cid,phase)
    # key_stage_disk may have selected a fresh repair attempt when the legacy
    # infra path was incomplete; bind registration to that exact directory.
    if not (out/'RESULT_LOCK.json').exists():
        candidates=sorted((key.RUN/phase/cid).glob('attempt_repair_*'))
        complete=[p for p in candidates if (p/'RESULT_LOCK.json').exists() and verify_lock(p)['status']=='COMPLETE']
        if complete:out=complete[-1]
    return key.register(cid,phase,out)

def main(cid,stage):
    while str(HERE) in sys.path:
        sys.path.remove(str(HERE))
    sys.path.insert(0, str(HERE))
    verify_repair()
    assert not (B/'PAUSE_NEW_DISPATCH').exists(),'Shared pause, no stage dispatch'
    check_space()
    # Apply the task-local SQLite routing before both repair-local and frozen
    # stage paths.  Each stage is a fresh process, so installing only inside
    # the manifest branch would leave delegated stages on the full D: state.
    import task_sqlite_env; task_sqlite_env.install()
    entries=read(HERE/'RECOVERY_MANIFEST.json')['entries'];entry=entries.get(cid)
    if not entry or entry['phase']!=stage:
        return prior.main(cid,stage)
    import binding;binding.install()
    prior.install_quota_notice()
    import retry_transport,baseline_contract
    retry_transport.install();key=original.key_setup(cid);baseline_contract.parse=key.parse
    row=next(r for r in selected() if r['case_id']==cid)
    if stage=='candidate':return run_candidate(row,entry['record'])
    if stage in {'active','fixed'}:return run_chain(row,stage,entry['record'])
    if stage in {'reference','score'}:return run_key(cid,stage,entry['record'],key)
    raise AssertionError('Unapproved recovery stage')

def recent_storage_error(cid,stage,since):
    roots=[RUNROOT,ROOT/'p1/runs/robocasa-keyprocess-allfailures-20261110']
    kind='reference' if stage=='candidate' else stage
    for root in roots:
        for p in (root/kind/cid).glob('*/**/app_server.stderr.txt'):
            if p.stat().st_mtime < since:continue
            text=p.read_text(encoding='utf-8',errors='replace')
            if any(s in text for s in ['(os error 112)','disk I/O error','failed to initialize sqlite','database disk image is malformed']):return str(p)
    return None

if __name__=='__main__':
    started=time.time()
    try:
        with original.live_slots(sys.argv[1]):main(sys.argv[1],sys.argv[2])
    except Exception as e:
        # Confirm physical resource exhaustion from logs/capacity, not every
        # local parsing or semantic failure. Other cases remain independent.
        try:
            if any(shutil.disk_usage(p).free<5*1024**3 for p in [pathlib.Path.home()/'.codex',ROOT]):pause_disk('Filesystem space exhausted during stage')
            source=recent_storage_error(sys.argv[1],sys.argv[2],started)
            if source:pause_disk('Confirmed storage startup failure: '+source)
        except OSError:pass
        raise
