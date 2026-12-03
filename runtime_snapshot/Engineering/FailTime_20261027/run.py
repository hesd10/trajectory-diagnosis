"""Isolated Direct/S1 runner. Existing official subscription transport, no API keys.

Exclusive per-batch lock; immutable attempt dirs; dispatch receipt BEFORE turn/start.
One retry of a saved terminal service failure; at most one pre-dispatch infra attempt.
Unknown, completed, protocol-invalid or budget-exhausted results never redispatch.
"""
from common import *
import argparse
import base64
import contextlib
import math
import os
import shutil
import time
from adapter import FailTimeAdapter
from prompts import direct_prompt,harness_prompt,FIELDS
from s1_subscription_transport import OfficialCodex
from s1_diagnostics.core import Journal
from s1_diagnostics.chain import DiagnosticSession
from s1_diagnostics.subscription_binding import SubscriptionBinding,SPEC
from eligibility import FORBIDDEN_ITEMS,proven_no_dispatch
from transport_images import pack,logical_sha,compact_unlocked_turn_snapshot

class BudgetReached(RuntimeError):pass
class IsolationViolation(RuntimeError):pass

# These are thread-local overrides; frozen P1 transport and global user config stay unchanged.
ISOLATED_FEATURES = {name: False for name in (
    'multi_agent','multi_agent_v2','multi_agent_v2_dynamic_tools','code_mode',
    'code_mode_host','code_mode_only','shell_tool','unified_exec','view_image',
    'apps','plugins','browser_use','browser_use_external','computer_use',
    'memories','goals','hooks','image_generation','skill_search',
    'skill_mcp_dependency_install','remote_plugin','tool_suggest',
    'unbounded_connection_retries','sleep_tool')}

@contextlib.contextmanager
def exclusive(path):
    import msvcrt
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+b') as f:
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

class BoundedCodex(OfficialCodex):
    def __init__(self,out,cwd,config):
        self.bounds=config;self.deadline=time.monotonic()+config['timeout_s'];self.active_turn=None;self.monitor=True;self.turn_count=0;self.usage_updates=0
        super().__init__(out,cwd)

    def record(self,direction,obj):
        # Provider send() still serializes the original obj; only the local log is packed.
        row={'elapsed_s':time.monotonic()-self.started,'direction':direction,
            'message':pack(obj,self.output.parent),'image_encoding':'failtime-png-reference-v1',
            'logical_message_sha256':logical_sha(obj)}
        self.log.write(json.dumps(row,ensure_ascii=False)+'\n');self.log.flush()

    def rpc(self,method,params,private=False):
        if method=='thread/start':
            params=dict(params)
            params['config']={**params.get('config',{}),'features':ISOLATED_FEATURES,
                'agents':{'max_depth':0,'max_concurrent_threads_per_session':1},'project_doc_max_bytes':0}
        if method=='turn/start':
            if params.get('environments') != []:
                raise IsolationViolation('No environment access is permitted')
            if self.turn_count>=self.bounds['max_turns']:raise BudgetReached('turn_budget')
            snapshot=self.output/f'turn_input_{self.seq+1}.json'
            if snapshot.exists():compact_unlocked_turn_snapshot(snapshot,self.output.parent)
            self.turn_count+=1
            put(self.output/f'DISPATCH_{self.turn_count:02d}.json',{'thread':params['threadId'],'time':time.time(),'meaning':'intent before send; uncertainty is never a safe retry'})
        result=super().rpc(method,params,private)
        if method=='turn/start':self.active_turn=(params['threadId'],result['turn']['id'])
        return result

    def new_thread(self,instructions,tools):
        tid=super().new_thread(instructions,tools)
        listing=self.rpc('experimentalFeature/list',{'threadId':tid,'limit':500})
        put(self.output/'EFFECTIVE_FEATURES.json',listing)
        actual={x['name']:x['enabled'] for x in listing.get('data',[])}
        # unified_exec is a runtime feature flag, not a grant of environment access.
        # Thread/Turn environments=[] disables that access (local API schema).
        required=set(ISOLATED_FEATURES)-{'unified_exec'}
        if listing.get('nextCursor') or any(actual.get(k) is not False for k in required):
            raise IsolationViolation('Required isolation feature disabled state not verified')
        response=read(self.output/'thread_start.json')
        if response.get('thread',{}).get('environments') != [] or response.get('runtimeWorkspaceRoots') != []:
            raise IsolationViolation('Empty environment and workspace selection not confirmed')
        if response.get('approvalPolicy')!='never' or response.get('sandbox')!={'type':'readOnly','networkAccess':False}:
            raise IsolationViolation('Read-only/no-network permissions not confirmed')
        put(self.output/'ISOLATION_RECEIPT.json',{'environments':[], 'runtime_workspace_roots':[],
            'required_features_disabled':sorted(required), 'unified_exec_feature':actual.get('unified_exec'),
            'limitations':'No actual tool-inventory API; feature flags are not tool grants. Unexpected runtime tool activity invalidates the attempt.',
            'thread_start_sha256':sha(self.output/'thread_start.json')})
        return tid

    def receive(self,timeout=1,private=False):
        obj=super().receive(timeout,private)
        item=obj.get('params',{}).get('item',{})
        if item.get('type') in FORBIDDEN_ITEMS:
            raise IsolationViolation('Unexpected runtime capability: '+item['type'])
        if obj.get('method')=='thread/tokenUsage/updated':self.usage_updates+=1
        total=max([u.get('total',{}).get('totalTokens',0) for u in self.usage.values()]+[0])
        if self.monitor and (total>=self.bounds['max_total_tokens'] or time.monotonic()>self.deadline):
            raise BudgetReached('observed_usage_or_walltime_limit')
        return obj

    def interrupt_active(self):
        self.monitor=False
        if self.active_turn:
            tid,turn=self.active_turn
            try:self.rpc('turn/interrupt',{'threadId':tid,'turnId':turn})
            except Exception as e:put(self.output/'INTERRUPT_UNCONFIRMED.json',{'error':type(e).__name__,'detail':str(e)})

    def close(self):
        # Also safe when the inherited constructor failed during initialize/account.
        proc=getattr(self,'proc',None)
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=10)
            except Exception:proc.kill();proc.wait(timeout=10)
        for name in ['stderr','log']:
            f=getattr(self,name,None)
            if f is not None and not f.closed:f.close()

def response_text(result):
    return '\n'.join(item.get('text','') for item in result['turn'].get('items',[]) if item.get('type')=='agentMessage')

def parse_prediction(text,adapter):
    value=text.strip()
    if value.startswith('```'):
        value=value.split('\n',1)[1];value=value.rsplit('```',1)[0].strip()
    p=json.loads(value)
    if set(p)!={'result','type','onset_t','reason','avoidance','evidence','unknowns'}:raise ValueError('prediction_fields')
    if p['result'] not in ['success','failure','unknown']:raise ValueError('prediction_verdict')
    taxonomy={'wrong_sequence','wrong_object','wrong_gripper','wrong_placement','closing_error','open_error','translation_error','orientation_error','avoidable_intervention','unavoidable_intervention'}
    if p['type'] is not None and p['type'] not in taxonomy:raise ValueError('prediction_type')
    if p['onset_t'] is not None and (type(p['onset_t']) not in (int,float) or not math.isfinite(p['onset_t']) or not 0<=p['onset_t']<=adapter.case['duration_s']+.05):raise ValueError('prediction_onset')
    if not isinstance(p['reason'],dict) or set(p['reason'])!={'expected','observed','result'} or not all(isinstance(x,str) for x in p['reason'].values()):raise ValueError('prediction_reason')
    if not isinstance(p['avoidance'],str) or not isinstance(p['unknowns'],list) or not all(isinstance(x,str) for x in p['unknowns']):raise ValueError('prediction_text')
    if not isinstance(p['evidence'],list):raise ValueError('prediction_evidence')
    for e in p['evidence']:
        if set(e)!={'evidence_id','claim'} or e['evidence_id'] not in adapter.delivered or not isinstance(e['claim'],str):raise ValueError('prediction_reference')
    return p

def direct_input(adapter,frames,state_samples):
    items=[]
    requests=[('task',{}),('video_info',{}),('state',{'start_s':0,'end_s':adapter.case['duration_s'],'samples':state_samples})]
    requests += [('video_frames',{'start_s':0,'end_s':adapter.case['duration_s'],'frames':frames,'camera':v}) for v in adapter.meta['cameras']]
    for op,args in requests:
        wire=json.loads(adapter.deliver(op,args,'DIRECT_DETERMINISTIC_INPUT'))
        for b in wire['content']:
            if b['type']=='text':items.append({'type':'text','text':b['text']})
            else:items.append({'type':'image','url':'data:image/png;base64,'+b['data']})
    items.append({'type':'text','text':FIELDS})
    return items

def next_attempt(unit):
    attempts=sorted(unit.glob('attempt_*'))
    if not attempts:return 1
    dispatched=0;infra=0
    for attempt in attempts:
        lock=attempt/'RESULT_LOCK.json'
        if not lock.exists():return None # unknown dispatch; manual inspection required
        r=read(lock);verify_files(attempt,r['files'])
        if r['status']=='INFRA_FAILURE_BEFORE_DISPATCH':
            if not proven_no_dispatch(attempt):return None
            infra+=1
        elif r['status']=='PROVIDER_FAILED_NO_AUTOMATIC_RETRY':
            # A provider error alone is insufficient: require the saved terminal Turn.
            terminal=[read(p).get('turn',{}) for p in attempt.glob('*_turn.json')]
            if not any(t.get('status')=='failed' and (t.get('error') or {}).get('codexErrorInfo') in
                       ['serverOverloaded','usageLimitExceeded'] for t in terminal):return None
            dispatched+=1
        else:return None  # Complete, invalid, budget or unknown: never redispatch.
    # One confirmed service retry plus at most one pre-dispatch infrastructure failure.
    if dispatched<2 and infra<=1 and len(attempts)<3:
        return len(attempts)+1
    return None

def batch_usage(batch,max_unit_tokens):
    spent=0;unknown=[]
    for attempt in batch.glob('*/attempt_*'):
        usage=attempt/'USAGE.json';lock=attempt/'RESULT_LOCK.json'
        observed=sum(x.get('total',{}).get('totalTokens',0) for x in read(usage)['threads'].values()) if usage.exists() else 0
        if not lock.exists() or read(lock)['status']=='UNKNOWN_DISPATCH':
            unknown.append(str(attempt));spent+=max(observed,max_unit_tokens)
        elif list(attempt.glob('transport/DISPATCH_*.json')) and (read(lock)['status']!='COMPLETE' or observed==0):
            # An interrupted/failed request may have unreported in-flight usage.
            # Reserve its envelope, never interpret absent usage as free execution.
            spent+=max(observed,max_unit_tokens)
        else:spent+=observed
    return spent,unknown

def subscription_limit_terminal(attempt):
    return any(read(p).get('turn',{}).get('status')=='failed' and
        (read(p).get('turn',{}).get('error') or {}).get('codexErrorInfo')=='usageLimitExceeded'
        for p in attempt.glob('*_turn.json'))

def run_one(cid,arm,config,batch):
    unit=batch/(cid+'__'+arm);unit.mkdir(parents=True,exist_ok=True)
    n=next_attempt(unit)
    if n is None:return {'unit':unit.name,'action':'SKIP_LOCKED_OR_UNKNOWN'}
    out=unit/f'attempt_{n:02d}';out.mkdir()
    put(out/'CONFIG.json',config);started=time.monotonic();client=None;status='UNKNOWN_DISPATCH';error=None;adapter=None
    try:
        j=Journal(ROOT,out/'journal');adapter=FailTimeAdapter(cid,j,config['max_images'],config.get('input_manifest_name','MANIFEST.json'))
        cwd=out/'empty_workspace';cwd.mkdir();transport=out/'transport';transport.mkdir()
        if arm=='Harness':
            session=DiagnosticSession(adapter,mode='codex_subscription_pilot');instructions=harness_prompt(session)
            binding=SubscriptionBinding(session,out/'tool_evidence')
            count=0
            def handler(params):
                nonlocal count
                count+=1
                if count>config['max_tool_calls']:raise BudgetReached('tool_budget')
                return binding.call(params)
            specs=[SPEC]
        else:instructions=direct_prompt();specs=[]
        (out/'instructions.txt').write_text(instructions,encoding='utf8')
        client=BoundedCodex.__new__(BoundedCodex)
        client.__init__(transport,cwd,config)
        tid=client.new_thread(instructions,specs)
        if arm=='Direct':
            result=client.turn(tid,direct_input(adapter,config['direct_frames_per_camera'],config['direct_state_samples']),timeout_s=max(1,client.deadline-time.monotonic()))
        else:
            for stage in ['L1','L2','L3','L4']:
                assert session.stage==stage
                binding.turn_stage=stage
                result=client.turn(tid,[{'type':'text','text':f'执行并提交 {stage}。Case Key: {cid}。任务: {adapter.task_language}。保持来源与不确定性，成功提交后结束本 Turn。'}],handler,timeout_s=max(1,client.deadline-time.monotonic()))
                put(out/(stage+'_turn.json'),result)
                if result['turn']['status']!='completed':raise RuntimeError('provider_terminal_failure')
                if stage not in session.outputs:raise ValueError('stage_not_submitted')
            result=client.turn(tid,[{'type':'text','text':'L1–L4 已锁定。只将本次已有结论映射为下面的共同结果 JSON；不调用工具、不重新调查、不修改已锁定阶段。\n'+FIELDS}],timeout_s=max(1,client.deadline-time.monotonic()))
        put(out/'final_turn.json',result)
        if result['turn']['status']!='completed':raise RuntimeError('provider_terminal_failure')
        raw=response_text(result);(out/'raw_answer.txt').write_text(raw,encoding='utf8')
        prediction=parse_prediction(raw,adapter);put(out/'prediction.json',prediction);status='COMPLETE'
    except Exception as e:
        error={'type':type(e).__name__,'detail':str(e)}
        dispatched=bool(list(out.glob('transport/DISPATCH_*.json')))
        if isinstance(e,BudgetReached):status='BUDGET_EXHAUSTED'
        elif not dispatched:status='INFRA_FAILURE_BEFORE_DISPATCH'
        elif isinstance(e,IsolationViolation):status='PROTOCOL_VIOLATION'
        elif isinstance(e,(ValueError,AssertionError)):status='INVALID_OR_INCOMPLETE_OUTPUT'
        elif str(e)=='provider_terminal_failure':status='PROVIDER_FAILED_NO_AUTOMATIC_RETRY'
        else:status='UNKNOWN_DISPATCH'
        if client and hasattr(client,'proc'):client.interrupt_active()
    finally:
        if client:
            put(out/'USAGE.json',{'threads':getattr(client,'usage',{}),'turns_started':getattr(client,'turn_count',0),'usage_notifications':getattr(client,'usage_updates',0),
                'aggregation':'use final cumulative total per unique thread; cached subset of input, reasoning subset of output; do not add subsets',
                'provider_internal_requests':'UNKNOWN; turns and tool calls are reported separately'})
            client.close()
        if adapter:put(out/'EVIDENCE_INDEX.json',{'images':adapter.image_count,'evidence':adapter.delivered})
        files={str(p.relative_to(out)).replace('\\','/'):sha(p) for p in out.rglob('*') if p.is_file()}
        put(out/'RESULT_LOCK.json',{'status':status,'case_key':cid,'arm':arm,'attempt':n,'elapsed_s':time.monotonic()-started,'error':error,'files':files,'human_accepted':False})
    return {'unit':unit.name,'attempt':n,'status':status,'elapsed_s':time.monotonic()-started}

def run_batch(config_path,phase,only=None):
    config=read(config_path)
    verify_files(ROOT,config['source_hashes'])
    manifest_name=config.get('input_manifest_name','MANIFEST.json')
    if not isinstance(manifest_name,str) or Path(manifest_name).name!=manifest_name or not manifest_name.startswith('MANIFEST') or not manifest_name.endswith('.json'):
        raise ValueError('invalid_manifest_name')
    if sha(INPUTS/manifest_name)!=config['input_manifest_sha256']:raise ValueError('input_manifest_changed')
    if phase=='formal' and not config.get('formal_resources_authorized',False):raise RuntimeError('Formal resource envelope not frozen/authorized; no dispatch')
    manifest=read(INPUTS/manifest_name)
    rows=[x for x in manifest['cases'] if x['split']==('pilot' if phase=='pilot' else 'test')]
    if only:
        rows=[x for x in rows if x['case_key']==only]
        if len(rows)!=1:raise ValueError('Unknown --only case')
    batch=RUNS/phase;batch.mkdir(parents=True,exist_ok=True)
    with exclusive(batch/'BATCH.lock'):
        for i,row in enumerate(rows):
            for arm in (['Direct','Harness'] if i%2==0 else ['Harness','Direct']):
                free=shutil.disk_usage(batch).free
                if next_attempt(batch/(row['case_key']+'__'+arm)) is not None and free<config.get('min_free_disk_bytes',2*1024**3):
                    print('BATCH_DISK_STOP '+json.dumps({'free_bytes':free,'unit':row['case_key']+'__'+arm}),flush=True);return
                # Batch budget is checked before every new logical unit; worst-case
                # remaining per-unit reserve must fit, not merely past actual usage.
                spent,unknown=batch_usage(batch,config['max_total_tokens'])
                if unknown and not only:
                    print('UNKNOWN_DISPATCH_STOP '+json.dumps(unknown),flush=True);return
                # A targeted recovery may isolate unrelated unknown cells. Their full
                # envelopes remain reserved above; next_attempt still blocks each one.
                if spent+config['max_total_tokens']>config['batch_total_tokens']:
                    print('BATCH_RESOURCE_STOP',spent,flush=True);return
                if next_attempt(batch/(row['case_key']+'__'+arm)) not in [None,1]:
                    time.sleep(config.get('retry_policy',{}).get('backoff_s',[30])[0])
                result=run_one(row['case_key'],arm,config,batch);print(json.dumps(result),flush=True)
                if result.get('status')=='PROVIDER_FAILED_NO_AUTOMATIC_RETRY' and subscription_limit_terminal(
                        batch/(row['case_key']+'__'+arm)/f"attempt_{result['attempt']:02d}"):
                    print('SUBSCRIPTION_LIMIT_STOP: preserve terminal attempt; wait for official quota recovery.',flush=True);return
                if result.get('status') in ['INFRA_FAILURE_BEFORE_DISPATCH','UNKNOWN_DISPATCH']:
                    print('Shared initialization or unknown dispatch: preserve state and inspect before continuation.',flush=True);return

def main():
    ap=argparse.ArgumentParser();ap.add_argument('phase',choices=['pilot','formal']);ap.add_argument('--config',type=Path,required=True);ap.add_argument('--only');a=ap.parse_args()
    # Defense against accidental evaluation imports/read paths in this Python runner.
    private=str(PRIVATE.resolve()).casefold()
    def audit(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            p=str(Path(os.fsdecode(args[0])).resolve()).casefold()
            if p==private or p.startswith(private+os.sep):raise PermissionError('scoring tree denied in inference')
    sys.addaudithook(audit)
    run_batch(a.config,a.phase,a.only)

if __name__=='__main__':main()
