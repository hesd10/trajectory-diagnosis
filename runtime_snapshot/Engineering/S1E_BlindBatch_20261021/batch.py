"""Minimal L1 batch wrapper around unchanged A/B/D modules. Default commands are offline."""
import argparse
import base64
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
import shlex
from pathlib import Path
import subprocess
import sys
import time

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
ENG=Path(__file__).parent
REPORT=ROOT/'Reports/S1E_BlindBatch_20261021'
MANIFEST=REPORT/'S1E_BLIND_RUN_MANIFEST.json'
LIVE=ROOT/'p1/runs/s1e-blind-20261021-live'
sys.path.insert(0,str(ROOT/'Engineering/S1C_CrossTask_20261020'))
sys.path.insert(0,str(ROOT/'Engineering/S1D_TaskGrounded_20261020'))
from run_cross import prompts
from run_d import FixedBinding, FIXED_SPEC
from s1_diagnostics.core import Catalog, Journal
from s1_diagnostics.evidence import EvidenceAdapter
from s1_diagnostics.chain import DiagnosticSession
from s1_diagnostics.subscription_binding import SubscriptionBinding, SPEC
from s1_diagnostics.observation_history import HistoryBinding, observation_history

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def now():return datetime.now(timezone.utc).isoformat()
def put(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    data=x if isinstance(x,bytes) else (json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    with p.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
def rel(p):return Path(p).relative_to(ROOT).as_posix()
def need(ok,message):
    if not ok:raise ValueError(message)

def validate_manifest(path=MANIFEST):
    m=read(path);lock=read(path.with_suffix('.lock.json'))
    need(sha(path)==lock['sha256'],'batch_manifest_changed')
    for p,h in m['code_sha256'].items():need(sha(ROOT/p)==h,'code_changed:'+p)
    for p,h in m['config_sha256'].items():need(sha(ROOT/p)==h,'config_changed:'+p)
    need(len(m['cases'])==24 and len(m['jobs'])==72,'wrong_batch_size')
    return m

def session_for(c,out):
    cat=Catalog(ENG/'catalog.json',sha(ENG/'catalog.json'),ROOT)
    case=cat.select(c['cohort'],c['identity'])
    need(case==c['catalog_entry'],'catalog_case_mismatch')
    j=Journal(ROOT,out/'journal')
    return DiagnosticSession(EvidenceAdapter(cat,case,j),mode='codex_subscription_pilot')

def freeze():
    prepared=read(ENG/'prepared_inputs.json')
    need(not MANIFEST.exists(),'manifest_already_frozen')
    source=prepared['source_versions']
    need(all(sha(ROOT/p)==h for p,h in source.items()),'prior_candidate_changed')
    promptfiles={}
    # Existing prompt function sees the same original task, geometry and state-step metadata.
    from types import SimpleNamespace
    from s1_diagnostics.chain import PROMPT
    contract=PROMPT.replace('本版本处于 S1-A 无模型工程模式；测试 fixture 不构成真实诊断。真实 Astra 模型、effort、预算和传输需 S1-B 单独授权。本轮没有模型 backend。工程结构检查不等于语义正确或人工 Accepted。',
        '本次为已授权的 Codex 订阅探索性 Pilot，模型 gpt-6-astra，effort high。不是严格盲测或独立 Heldout。结构检查不等于语义正确或人工 Accepted。')
    for c in prepared['cases']:
        states=read(ROOT/next(f['relative_path'] for f in c['catalog_entry']['files'] if f['name']=='states.json'))['steps']
        langs={s['extras']['task_language'] for s in states if s.get('extras',{}).get('task_language')}
        language=c['task_language'];language=language[0] if isinstance(language,list) else language
        need(langs=={language},'task_text_mismatch')
        stub=SimpleNamespace(contract=contract,adapter=SimpleNamespace(case=c['catalog_entry'],state_map={s['step_idx']:s for s in states},task_language=language))
        base,ai,initial=prompts(stub,'A');_,bi,ib=prompts(stub,'B');need(initial==ib,'AB_initial_diff')
        di=base+(ENG/'D_FIXED_OVERRIDE.md').read_text(encoding='utf-8')+'\n\n'+(ROOT/'Engineering/S1D_TaskGrounded_20261020/captioning_delta.md').read_text(encoding='utf-8')
        paths={}
        for v,ins in [('A',ai),('B',bi),('D',di)]:
            p=ENG/'prompts'/c['candidate_id']/(v+'.md');put(p,ins.encode('utf-8'));paths[v]={'path':rel(p),'sha256':sha(p)};promptfiles[rel(p)]=sha(p)
        p=ENG/'prompts'/c['candidate_id']/'AB_INITIAL.txt';put(p,initial.encode('utf-8'));paths['initial']={'path':rel(p),'sha256':sha(p)};promptfiles[rel(p)]=sha(p)
        c['prompts']=paths
    own=[ENG/n for n in ['batch.py','prepare.py','evaluate.py','test_batch.py']]
    code=source|{rel(p):sha(p) for p in own}
    config={rel(ENG/n):sha(ENG/n) for n in ['catalog.json','transport_config.json','D_FIXED_OVERRIDE.md','prepared_inputs.json']}|promptfiles
    m={'schema':'s1e-blind-batch-v1','created_at':now(),'authorization':'PREPARATION_ONLY_NO_MODEL_RUN_AUTHORIZED',
       'model':'gpt-6-astra','effort':'high','transport':'Windows official Codex ChatGPT subscription; no API key',
       'max_concurrency':1,'turn_timeout_s':1800,'automatic_retry':False,'token_hard_cap':None,
       'source_manifest':prepared['source_manifest'],'selection':prepared['selection'],
       'cases':prepared['cases'],'jobs':prepared['jobs'],'code_sha256':code,'config_sha256':config,
       'variants':{'A':'Original S1-B L1, metadata substitutions from existing S1-C cross-task wrapper',
                   'B':'A + frozen observation_policy + current-case observation_history',
                   'D':'Frozen S1-D fixed-image captioning: all A-delivered images upfront; no new retrieval'},
       'D_dependency':'Same-case completed A: images and original evidence locators only; no questions, answers, history or judgments',
       'comparison':'Whole Harness comparison, not prompt-only ablation; D depends on A evidence acquisition',
       'live_root':rel(LIVE),'order':'case SHA256 order; rotate ABD/BAD/ADB so A always precedes D',
       'memory':'fresh ephemeral thread per cell; none inherited','Gold_input':False}
    put(MANIFEST,m);put(MANIFEST.with_suffix('.lock.json'),{'sha256':sha(MANIFEST)})
    print(json.dumps({'frozen_cases':24,'jobs':72,'manifest_sha256':sha(MANIFEST)}))

def tree_hashes(folder):
    return {p.relative_to(folder).as_posix():sha(p) for p in sorted(folder.rglob('*')) if p.is_file() and p.name!='RESULT_LOCK.json'}
def lock_result(out):
    put(out/'RESULT_LOCK.json',{'locked_at':now(),'files':tree_hashes(out),'Gold_evaluation_started':False})
def claim_binding(claim,m,job,fixture=None):
    need(claim.get('manifest_sha256')==sha(MANIFEST),'claim_manifest_mismatch')
    need(claim.get('job')==job,'claim_job_mismatch')
    need(type(claim.get('fixture')) is bool,'claim_mode_missing')
    if fixture is not None:need(claim['fixture']==fixture,'claim_mode_mismatch')
    if not claim['fixture']:need(bool(claim.get('owner_authorization','').strip()),'claim_missing_owner_authorization')

def verify_result(out,m=None,fixture=None):
    lock=read(out/'RESULT_LOCK.json');need(tree_hashes(out)==lock['files'],'locked_result_changed:'+str(out))
    m=m or read(MANIFEST)
    need(sha(MANIFEST)==read(MANIFEST.with_suffix('.lock.json'))['sha256'],'manifest_changed')
    job=next((j for j in m['jobs'] if j['job_id']==out.name),None);need(job is not None,'unknown_result_job')
    claim=read(out/'CLAIM.json');claim_binding(claim,m,job,fixture)
    c=next(c for c in m['cases'] if c['candidate_id']==job['candidate_id'])
    result=read(out/'execution_status.json')
    expected={'job_id':job['job_id'],'candidate_id':c['candidate_id'],'case_key':c['case_key'],'variant':job['variant'],
              'fixture':claim['fixture'],'manifest_sha256':sha(MANIFEST)}
    need(all(result.get(k)==v for k,v in expected.items()),'result_identity_or_version_mismatch')
    if result['status']=='COMPLETED':
        answer=read(out/'stage_outputs.json')
        need(list(answer)==['L1'] and answer['L1']['case_key']==c['case_key'],'completed_L1_identity_mismatch')
        need(bool((out/'L1_ASTRA_RAW_OUTPUT.md').read_text(encoding='utf-8').strip()),'completed_raw_missing')
    return result
def state(out,m=None,fixture=None):
    if not out.exists():return 'NOT_STARTED'
    if (out/'RESULT_LOCK.json').exists():return verify_result(out,m,fixture)['status']
    return 'UNKNOWN_STARTED_NO_VALID_LOCK'

def extract_fixed(source,dest,c):
    """Controller only: mechanically select actual A image sends, never diagnostic text."""
    st=verify_result(source);need(st['status']=='COMPLETED','A_not_completed')
    need(st['candidate_id']==c['candidate_id'] and st['variant']=='A','wrong_A_source')
    wire=[]
    for line in (source/'app_server.jsonl').open(encoding='utf-8'):
        row=json.loads(line)
        if row['direction']=='send':
            wire += [hashlib.sha256(base64.b64decode(b['imageUrl'].split(',',1)[1],validate=True)).hexdigest()
                     for b in row['message'].get('result',{}).get('contentItems',[]) if b['type']=='inputImage']
    result=[]
    for p in sorted((source/'tool_evidence').glob('*_response.json')):
        r=read(p);blocks=[b for b in r.get('contentItems',[]) if b['type']=='inputImage']
        if not r['success'] or not blocks:continue
        refs=json.loads(r['contentItems'][0]['text'])['evidence'];need(len(refs)==len(blocks),'image_ref_count')
        for ref,b in zip(refs,blocks):
            need(ref['case_key']==c['case_key'],'cross_case_image')
            need(ref['kind'] in ['video_frame','state_image'],'nonvisual_fixed_input')
            # Validate raw source against the same exact locked episode file set.
            allowed={f['sha256'] for f in c['catalog_entry']['files']}
            need(ref['source_sha256'] in allowed,'foreign_image_source')
            data=base64.b64decode(b['imageUrl'].split(',',1)[1],validate=True)
            need(hashlib.sha256(data).hexdigest()==ref['payload_sha256'] and len(data)==ref['payload_bytes'],'fixed_image_hash')
            name=f'fixed_images/{len(result)+1:04d}.png';put(dest/name,data)
            # Whitelist original reference metadata; no A questions / captions / results.
            clean={k:ref[k] for k in ['case_key','source_name','source_sha256','origin','kind','visibility','locator','payload_sha256','payload_bytes','evidence_id']}
            result.append({'ordinal':len(result)+1,'file':name,'reference':clean})
    need(bool(result) and [r['reference']['payload_sha256'] for r in result]==wire,'fixed_images_not_actual_A_wire')
    put(dest/'FIXED_EVIDENCE.json',result)
    put(dest/'FIXED_SOURCE.json',{'A_result_lock_sha256':sha(source/'RESULT_LOCK.json'),'selection':'All actually delivered visual blocks, original order and duplicates; no semantic selection',
        'state_image_note':'Same fixed-image protocol preserves any A-requested legal sparse image; no new retrieval by D.'})

def audit_guard(event,args,out,allowed,fixture):
    if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
        p=Path(os.fsdecode(args[0])).resolve();mode=args[1];flags=args[2]
        writing=(isinstance(mode,str) and any(x in mode for x in 'wax+')) or bool(flags & (os.O_WRONLY|os.O_RDWR))
        if p.is_relative_to(ROOT):
            if p.is_relative_to(out):return
            if writing or p not in allowed:raise PermissionError('Blind worker file boundary: '+str(p))
    if fixture and event in ['socket.connect','socket.getaddrinfo']:raise PermissionError('No-model fixture forbids network')
    if event=='subprocess.Popen':
        executable=args[0]
        if executable is None:
            command=args[1]
            executable=command[0] if isinstance(command,(list,tuple)) else shlex.split(command,posix=False)[0].strip('"')
        exe=Path(str(executable)).name.lower()
        allowedexe=['ffmpeg','ffmpeg.exe','ffprobe','ffprobe.exe']+([] if fixture else ['codex.exe'])
        if exe not in allowedexe:raise PermissionError('Worker subprocess not permitted: '+exe)

def fixture_turn(s,binding,out,variant):
    counter=0;wire=[]
    def call(action,parameters):
        nonlocal counter
        counter+=1
        r=binding.call({'tool':SPEC['name'],'callId':f'fixture-{counter}','arguments':{'action':action,'parameters':parameters}})
        wire.append({'direction':'send','message':{'id':counter,'result':r}})
        need(r['success'],'fixture_tool_failed:'+str(r)[:300]);return r
    q=call('question_add',{'question':'SYNTHETIC fixture only','gap':'Engineering evidence check, not a diagnosis','priority':1,'alternatives':[]})
    qid=json.loads(q['contentItems'][0]['text'])['question_id']
    if variant!='D':
        call('evidence',{'question_id':qid,'operation':'video_frames','arguments':{'start_s':0,'end_s':.1,'frames':2}})
        # Exercise the unchanged sparse camera join for every one of the 24 cases.
        call('evidence',{'question_id':qid,'operation':'state_image','arguments':{'step':0,'camera':'wrist'}})
    answer={'case_key':s.adapter.case['case_key'],'stage':'L1','mode':s.mode,'task_grounding':'SYNTHETIC NOT GOLD',
            'segments':[],'coverage_gaps':['SYNTHETIC fixture; no semantic diagnosis performed']}
    call('stage_submit',{'stage':'L1','answer':answer})
    put(out/'app_server.jsonl',''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in wire).encode('utf-8'))
    return {'turn':{'status':'completed','items':[{'type':'agentMessage','text':'SYNTHETIC FIXTURE ONLY — NOT A MODEL DIAGNOSIS'}]}}

def worker(batchroot,job_id,fixture=False):
    m=validate_manifest();job=next(j for j in m['jobs'] if j['job_id']==job_id)
    c=next(c for c in m['cases'] if c['candidate_id']==job['candidate_id']);out=batchroot/job_id
    claim=read(out/'CLAIM.json');claim_binding(claim,m,job,fixture)
    need(not (out/'RESULT_LOCK.json').exists() and not (out/'execution_status.json').exists(),'worker_refuses_terminal_cell')
    # Parent owns atomic claims. Worker also claims once so direct duplicate worker calls cannot dispatch.
    put(out/'WORKER_STARTED.json',{'at':now(),'pid':os.getpid(),'fixture':fixture})
    allowed={ (ROOT/p).resolve() for p in m['code_sha256'] }|{(ROOT/p).resolve() for p in m['config_sha256']}
    allowed|={(ROOT/f['relative_path']).resolve() for f in c['catalog_entry']['files']}
    sys.addaudithook(lambda event,args:audit_guard(event,args,out.resolve(),allowed,fixture))
    s=None;binding=None;client=None;tid=None;result=None;failure=None;status='FAILED_BEFORE_DISPATCH';elapsed=time.monotonic();dispatched=False
    try:
        s=session_for(c,out);binding=SubscriptionBinding(s,out/'tool_evidence')
        if job['variant']=='B':binding.binding=HistoryBinding(s)
        if job['variant']=='D':binding.binding=FixedBinding(s);s.contract+='\n本轮固定图片，仅 L1；不可请求新证据。'
        ins=(ROOT/c['prompts'][job['variant']]['path']).read_text(encoding='utf-8')
        put(out/'MODEL_INSTRUCTIONS.md',ins.encode('utf-8'))
        inputs=[{'type':'text','text':(ROOT/c['prompts']['initial']['path']).read_text(encoding='utf-8')}]
        if job['variant']=='D':
            inputs=[{'type':'text','text':'完成本轮固定图像 L1。任务原文：'+s.adapter.task_language+'\nCase Key：'+c['case_key']+f"\n视频时长 {c['duration_s']} 秒。以下为全部固定图片及原始时间。只提交 L1。"}]
            for item in read(out/'FIXED_EVIDENCE.json'):
                ref=item['reference'];data=(out/item['file']).read_bytes()
                need(hashlib.sha256(data).hexdigest()==ref['payload_sha256'],'D_payload_changed')
                inputs += [{'type':'text','text':json.dumps({'ordinal':item['ordinal'],**{k:ref[k] for k in ['evidence_id','source_sha256','kind','locator']}},ensure_ascii=False)},
                           {'type':'image','url':'data:image/png;base64,'+base64.b64encode(data).decode()}]
                s.adapter.delivered[ref['evidence_id']]=ref
        put(out/'INPUT.json',inputs)
        if fixture:result=fixture_turn(s,binding,out,job['variant'])
        else:
            need(batchroot==LIVE and bool(claim['owner_authorization'].strip()),'live_not_authorized')
            from s1_subscription_transport import OfficialCodex, CODEX
            put(out/'CLIENT_FINGERPRINT.json',{'path':str(CODEX),'sha256':sha(CODEX),'bytes':CODEX.stat().st_size,
                'requested_model':m['model'],'requested_effort':m['effort'],'service_revision':'unknown'})
            cwd=out/'empty_workspace';cwd.mkdir()
            client=OfficialCodex(out,cwd)
            tid=client.new_thread(ins,[FIXED_SPEC if job['variant']=='D' else SPEC])
            put(out/'DISPATCH_INTENT.json',{'thread':tid,'at':now(),'no_retry':True});dispatched=True
            result=client.turn(tid,inputs,binding.call,timeout_s=m['turn_timeout_s'])
        raw='\n\n'.join(i['text'] for i in result['turn'].get('items',[]) if i['type']=='agentMessage')
        put(out/'L1_ASTRA_RAW_OUTPUT.md',(raw+'\n').encode('utf-8'))
        status='COMPLETED' if result['turn']['status']=='completed' and list(s.outputs)==['L1'] and raw.strip() else 'PARTIAL'
    except BaseException as e:
        failure={'type':type(e).__name__,'message':str(e)}
        status='UNKNOWN_AFTER_DISPATCH' if dispatched else 'FAILED_BEFORE_DISPATCH'
    finally:
        if client:
            try:client.close()
            except Exception as e:failure={'type':type(e).__name__,'message':'close: '+str(e)};status='UNKNOWN_AFTER_DISPATCH'
        if not (out/'L1_ASTRA_RAW_OUTPUT.md').exists():
            partial=[]
            if (out/'app_server.jsonl').exists():
                for line in (out/'app_server.jsonl').open(encoding='utf-8'):
                    try:row=json.loads(line);msg=row.get('message',{});item=msg.get('params',{}).get('item',{})
                    except (ValueError,TypeError):continue
                    if row.get('direction')=='receive' and msg.get('method')=='item/completed' and item.get('type')=='agentMessage':partial.append(item.get('text',''))
            put(out/'L1_ASTRA_RAW_OUTPUT.md','\n\n'.join(partial).encode('utf-8'))
        if s:
            put(out/'stage_outputs.json',s.outputs);put(out/'QUESTION_LEDGER.json',s.questions)
            put(out/'OBSERVATION_HISTORY.json',observation_history(s))
        put(out/'image_deliveries.json',binding.delivery if binding else [])
        put(out/'execution_status.json',{'status':status,'job_id':job_id,'candidate_id':c['candidate_id'],'case_key':c['case_key'],
            'variant':job['variant'],'fixture':fixture,'thread':tid,'model':None if fixture else m['model'],'effort':None if fixture else m['effort'],
            'elapsed_s':time.monotonic()-elapsed,'usage':client.usage if client else {},'failure':failure,
            'dispatched':dispatched,'tool_calls':binding.count if binding else 0,'image_blocks':len(binding.delivery) if binding else 0,
            'initial_image_blocks':sum(x['type']=='image' for x in inputs) if 'inputs' in locals() else 0,
            'manifest_sha256':claim['manifest_sha256'],'model_revision':'unknown','cost_usd':None,'Gold_evaluation':'NOT_PERFORMED','automatic_retry':False})
        lock_result(out)
    print(json.dumps({'job':job_id,'status':status,'fixture':fixture}));return 0 if status=='COMPLETED' else 1

def run_batch(root,fixture=False,authorization='',only=None):
    m=validate_manifest();root=Path(root).resolve()
    need(root.is_relative_to(ROOT/'p1/runs') and root!=ROOT/'p1/runs','output_boundary')
    need((fixture and root.name.startswith('s1e-blind-fixture-')) or (not fixture and root==LIVE and bool(authorization.strip())),'explicit_live_authorization_required')
    root.mkdir(parents=True,exist_ok=True)
    # OS-held file lock serializes controllers; crash releases lock, but per-cell claims remain forever.
    import msvcrt
    with (root/'CONTROLLER.lock').open('a+b') as f:
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:
            for job in m['jobs']:
                if only and job['job_id'] not in only:continue
                out=root/job['job_id'];current=state(out,m,fixture)
                if current!='NOT_STARTED':print(json.dumps({'job':job['job_id'],'skip':current}),flush=True);continue
                out.mkdir(exist_ok=False)
                put(out/'CLAIM.json',{'at':now(),'manifest_sha256':sha(MANIFEST),'job':job,'fixture':fixture,'owner_authorization':authorization})
                if job['depends_on']:
                    dependency=state(root/job['depends_on'],m,fixture)
                    c=next(c for c in m['cases'] if c['candidate_id']==job['candidate_id'])
                    terminal_identity={'job_id':job['job_id'],'candidate_id':job['candidate_id'],'case_key':c['case_key'],
                        'variant':'D','fixture':fixture,'manifest_sha256':sha(MANIFEST),'dispatched':False}
                    if dependency!='COMPLETED':
                        put(out/'execution_status.json',terminal_identity|{'status':'BLOCKED_A_EVIDENCE','dependency_state':dependency})
                        lock_result(out);continue
                    try:extract_fixed(root/job['depends_on'],out,c)
                    except Exception as e:
                        put(out/'execution_status.json',terminal_identity|{'status':'FAILED_FIXED_PREPARATION','failure':str(e)})
                        lock_result(out);continue
                cmd=[sys.executable,'-B',str(Path(__file__)),'_worker','--root',str(root),'--job',job['job_id']]+(['--fixture'] if fixture else [])
                completed=subprocess.run(cmd)
                if completed.returncode and not fixture:
                    print('Stopped on incomplete execution. Resume skips all claimed cells; no automatic retries.',flush=True);break
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['freeze','status','fixture','execute','_worker'])
    p.add_argument('--root',type=Path);p.add_argument('--job',action='append');p.add_argument('--fixture',action='store_true');p.add_argument('--owner-authorization',default='')
    a=p.parse_args()
    if a.command=='freeze':freeze()
    elif a.command=='status':
        m=validate_manifest();print(json.dumps({j['job_id']:state(LIVE/j['job_id']) for j in m['jobs']},indent=2))
    elif a.command=='fixture':run_batch(a.root or ROOT/'p1/runs'/('s1e-blind-fixture-'+str(time.time_ns())),True,only=a.job)
    elif a.command=='execute':run_batch(LIVE,authorization=a.owner_authorization,only=a.job)
    else:
        need(a.root is not None and len(a.job or [])==1,'worker_arguments')
        root=a.root.resolve()
        need(root.is_relative_to(ROOT/'p1/runs') and ((a.fixture and root.name.startswith('s1e-blind-fixture-')) or (not a.fixture and root==LIVE)),'worker_root')
        sys.exit(worker(root,a.job[0],a.fixture))

if __name__=='__main__':main()
