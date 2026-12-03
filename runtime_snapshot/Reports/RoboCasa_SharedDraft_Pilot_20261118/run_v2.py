"""Fixed eight, serial V2 generation. Original subscription/evidence transport reused."""
import pathlib,sys,json,copy,time,inspect,types,hashlib,base64,os,traceback,shutil
sys.dont_write_bytecode=True
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1]
O=ROOT/'Reports/RoboCasa_AllFailures_20261110';REPAIR=O/'engineering/failure_repair_20261113'
sys.path.insert(0,str(O));sys.path.insert(0,str(ROOT/'p1/code'))
from common import read,put,write,sha,now,lock,verify_lock,module
import pilot,review
from v2_session import V2Session,PROMPT,CAPABILITY_NOTICE
RUN=ROOT/'p1/runs/robocasa-shared-draft-pilot-20261118';CASES=__import__('settings').CASES

def frozen():
    f=read(H/'FREEZE.json');assert f['cases']==CASES
    assert sha(H/'FREEZE.json')==read(H/'FREEZE.lock.json')['sha256']
    for p,h in f['files'].items():assert sha(ROOT/p)==h,'Frozen source changed: '+p
    for entry in read(H/'DEVELOPMENT_MANIFEST.json')['cases']:
        for n,h in entry['d0_files'].items():assert sha(ROOT/entry['d0_path']/n)==h,'D0 source changed'
        for p,h in entry['source_hashes'].items():assert sha(ROOT/p)==h,'Historical source changed: '+p
        for v in entry['sources']['methods'].values():assert sha(ROOT/v['path']/'RESULT_LOCK.json')==v['lock_sha256'],'Historical lock changed'
    return f

def generation_path(cid,capability):
    assert capability in ['fixed','active']
    assert cid in CASES
    index=H/'generation_index'/f'{cid}_{capability}.json'
    if index.exists():
        d=read(index);p=(ROOT/d['path']).resolve();assert p.is_relative_to((RUN/'generation'/(cid+'_'+capability)).resolve())
        assert sha(p/'RESULT_LOCK.json')==d['lock_sha256'];return p
    return RUN/'generation'/(cid+'_'+capability)/'attempt_01'

def verify_generation_binding(entry,out,capability):
    claim=read(out/'CLAIM.json')
    assert claim['evidence_capability']==capability,'Evidence mode binding mismatch'
    if (out/'SESSION_IDENTITY.json').exists():
        identity=read(out/'SESSION_IDENTITY.json')
        assert identity['evidence_capability']==capability and identity['case_id']==entry['case_id'],'Session capability/case binding mismatch'
    assert claim['case_id']==entry['case_id'] and claim['execution_id']==entry['row']['execution_id'] and claim['freeze_sha256']==sha(H/'FREEZE.json'),'Generation case/execution/freeze mismatch'
    assert (out/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')==PROMPT,'Generation prompt mismatch'
    reused=read(out/'REUSED_STAGES.json');assert reused['d0_sha256']==entry['d0_sha256']
    if (out/'D0_DELIVERY.json').exists():assert read(out/'D0_DELIVERY.json')['d0_sha256']==entry['d0_sha256']
    expected=read(ROOT/entry['d0_path']/'INPUT_RECEIPT.json')
    assert read(out/'INPUT_RECEIPT.json')==expected,'Generation base receipt mismatch'

def recoverable(out):
    assert verify_lock(out)['status']=='INCOMPLETE'
    assert read(out/'PROCESS_EXIT.json')['exited'] is True,'Unknown process state'
    state=read(out/'LIVE_STATE.json');ex=read(out/'EXECUTION.json');terms=list(ex['confirmed_turn_terminals'].values())
    assert terms,'Unknown terminal; no recovery dispatch'
    terminal=terms[-1];turn=terminal['turn'];code=(turn.get('error') or {}).get('codexErrorInfo')
    identity=read(out/'SESSION_IDENTITY.json')
    claim=read(out/'CLAIM.json')
    assert identity['evidence_capability']==claim['evidence_capability'],'Recovery capability mismatch'
    assert identity['case_id']==claim['case_id'],'Recovery case mismatch'
    assert terminal['threadId']==identity['thread']==ex['thread'],'Recovery Thread identity mismatch'
    stages=['L1','L2','L3','L4'];assert list(state['stages'])==stages[:len(state['stages'])] and len(state['stages'])<4
    pending=stages[len(state['stages'])];dispatch=read(out/f'DISPATCH_{pending}.json')
    assert dispatch['thread']==identity['thread'] and dispatch['stage']==pending,'Recovery dispatch/stage mismatch'
    assert read(out/('terminal_'+turn['id']+'.json'))==terminal,'Recovery terminal provenance mismatch'
    allowed=code=='serverOverloaded' or isinstance(code,dict) and any(k in code for k in ['httpConnectionFailed','responseStreamConnectionFailed','responseStreamDisconnected'])
    assert turn['status']=='failed' and allowed,'Not a confirmed recoverable infrastructure failure'
    for stage in state['stages']:
        if stage in ['L1','L2']:continue  # inherited byte-checked D0, not new model receipts
        t=read(out/f'{stage}_TERMINAL.json')
        assert t['turn']['status']=='completed' and t['threadId']==identity['thread'],'Submitted content has no successful same-Thread terminal; reconcile locally'
    return state,terminal

def install():
    module('v2_task_sqlite',REPAIR/'task_sqlite_env.py').install()
    module('v2_official_binding',REPAIR/'binding.py').install()

def base_access(session,row,capability):
    assert capability in ['fixed','active']
    # Exactly the existing base reread function, removing only the documented
    # L1-only kind restriction (the initial pack already supplied those records).
    source=inspect.getsource(pilot.install_base_access)
    needle="  if self.stage=='L1':require(all(r['kind'] in ['video_frame','state_image','task_instruction','video_metadata'] for r in records),'L1_visual_evidence_only')\n"
    assert source.count(needle)==1
    ns=dict(vars(pilot));exec(compile(source.replace(needle,''),str(H/'base_access_versioned.py'),'exec'),ns)
    ns['install_base_access'](session,row,capability)
    session.evidence_capability=capability

def session_for(entry,out):
    from s1_diagnostics.core import Catalog,Journal
    from s1_diagnostics.evidence import EvidenceAdapter
    owner=ROOT/entry['generation_owner'];cat=Catalog(owner/'catalog.json',sha(owner/'catalog.json'),ROOT)
    c=entry['row']['entry']['case'];case=cat.select(c['cohort'],c['identity']);assert case==c['catalog_entry']
    return V2Session(EvidenceAdapter(cat,case,Journal(ROOT,out/'journal')))

def save_state(out,session):
    # Mutable recovery checkpoint, never a success lock. Atomic replacement.
    p=out/'LIVE_STATE.json';tmp=p.with_suffix('.pending')
    tmp.write_text(json.dumps({'stages':session.outputs,'questions':session.questions,'delivered':session.adapter.delivered},ensure_ascii=False),encoding='utf-8');tmp.replace(p)

def inherit_d0(entry,out,session):
    d0=ROOT/entry['d0_path'];d=read(d0/'D0.json')
    assert list(d['stages'])==['L1','L2'] and sha(d0/'D0.json')==entry['d0_sha256']
    session.outputs=copy.deepcopy(d['stages']);session.questions=copy.deepcopy(d['question_ledger'])
    assert session.stage=='L3'
    for s in ['L1','L2']:
        shutil.copy2(d0/(s+'.json'),out/'journal'/(s+'.json'))
        shutil.copy2(d0/(s+'_RAW.md'),out/(s+'_RAW.md'))
    put(out/'REUSED_STAGES.json',{'source':entry['d0_path'],'d0_sha256':entry['d0_sha256'],'stages':['L1','L2'],'model_calls_for_inheritance':0})
    session.journal.record('shared_draft_inherited',source_sha256=entry['d0_sha256'],reused_stages=['L1','L2'],model_calls=0)

def generation(entry,capability):
    assert capability in ['fixed','active']
    frozen();cid=entry['case_id'];assert cid in CASES
    from gate_v22 import assert_authorized
    assert_authorized(cid)
    out=generation_path(cid,capability);previous=None;state=None;terminal=None
    if out.exists() and (out/'RESULT_LOCK.json').exists() and verify_lock(out)['status']=='COMPLETE':
        verify_generation_binding(entry,out,capability);return out
    if out.exists():
        attempts=sorted(out.parent.glob('attempt_*'));assert [p.name for p in attempts]==[f'attempt_{i:02d}' for i in range(1,len(attempts)+1)],'Noncontiguous attempts';previous=attempts[-1]
        assert len(attempts)<3,'Finite recovery attempts exhausted; investigate, no further redispatch'
        verify_generation_binding(entry,previous,capability)
        state,terminal=recoverable(previous)
        out=out.parent/f'attempt_{len(attempts)+1:02d}'
    assert shutil.disk_usage(ROOT).free>512*1024**2,'Insufficient space for reliable evidence persistence'
    out.mkdir(parents=True);put(out/'CLAIM.json',{'case_id':cid,'execution_id':entry['row']['execution_id'],'freeze_sha256':sha(H/'FREEZE.json'),'utc':now(),'token_policy':'ACCOUNTING_ONLY','evidence_capability':capability})
    client=None;session=None;err=None;complete=False;t0=time.monotonic()
    try:
        pilot.B=ROOT/entry['generation_owner'];row=entry['row'];items=pilot.base_items(row)
        receipt={'base_input_lock':sha(pilot.B/'base_inputs'/entry['source_case']/'INPUT_LOCK.json'),'image_blocks':sum(x['type']=='image' for x in items),'image_sha256':[hashlib.sha256(base64.b64decode(x['url'].split(',',1)[1])).hexdigest() for x in items if x['type']=='image'],'text_sha256':[hashlib.sha256(x['text'].encode()).hexdigest() for x in items if x['type']=='text']}
        historical=read(ROOT/entry['d0_path']/'INPUT_RECEIPT.json')
        assert receipt==historical,'Initial evidence differs from original comparison'
        put(out/'INPUT_RECEIPT.json',receipt)
        session=session_for(entry,out);base_access(session,row,capability)
        if previous:
            session.questions=copy.deepcopy(state['questions']);session.adapter.delivered.update(copy.deepcopy(state['delivered']))
            inherit_d0(entry,out,session)
            session.questions=copy.deepcopy(state['questions'])
            for st,d in state['stages'].items():
                if st in ['L3','L4']:session.submit(st,copy.deepcopy(d))
                else:assert d==session.outputs[st],'Inherited stage changed'
            session.questions=copy.deepcopy(state['questions'])
            for name in ['D0_DELIVERY.json','DRAFT.json','PRE_L4.json']+[s+suffix for s in state['stages'] for suffix in ['_TERMINAL.json','_RAW.md','_COST.json']]:
                if (previous/name).exists():shutil.copy2(previous/name,out/name)
            source_images=previous/'journal/delivered_images'
            if source_images.exists():shutil.copytree(source_images,out/'journal/delivered_images',dirs_exist_ok=True)
            put(out/'RECOVERY.json',{'previous':str(previous.relative_to(ROOT)),'previous_lock_sha256':sha(previous/'RESULT_LOCK.json'),'thread':terminal['threadId'],'reused_stages':list(state['stages']),'same_frozen_input':True})
        if not previous:inherit_d0(entry,out,session)
        binding=pilot.SubscriptionBinding(session,out/'tool_evidence')
        original=binding.call
        def call(params):
            result=original(params);save_state(out,session);return result
        write(out/'MODEL_INSTRUCTIONS.md',PROMPT);cwd=out/'empty_workspace';cwd.mkdir()
        Client=pilot.Client if not previous else module('v2_continued_client',O/'engineering/resume_20261110_2015/continued_client.py').ContinuedClient
        client=Client.__new__(Client);client.__init__(out,cwd)
        if previous:
            client.usage=copy.deepcopy(read(previous/'USAGE.json')['threads'])
            tid=client.resume_original(terminal,PROMPT)
        else:tid=client.new_thread(PROMPT,[pilot.SPEC])
        put(out/'SESSION_IDENTITY.json',{'thread':tid,'case_id':cid,'model':'gpt-6-astra','effort':'high','sqlite_routing':'existing task-scoped SQLite; no credential copy','parent_context':None,'continued_original_thread':bool(previous),'evidence_capability':capability})
        while session.stage!='complete':
            stage=session.stage;binding.turn_stage=stage
            inputs=[{'type':'text','text':f'Complete and submit {stage} only, in English, under the supplied shared-draft contract. End the turn after successful submission. Case key: '+row['execution_id']}]
            if stage=='L3' and not previous:
                inputs+=[{'type':'text','text':'Evidence capability for this run: '+capability+'. '+CAPABILITY_NOTICE}]+items
                d0=ROOT/entry['d0_path'];raw='\n\n'.join((d0/(s+'_RAW.md')).read_text(encoding='utf-8') for s in ['L1','L2'])
                inputs+=[{'type':'text','text':'SHARED PRIOR DIAGNOSIS (not original evidence; explicitly revisable)\n'+(d0/'D0.json').read_text(encoding='utf-8')+'\nORIGINAL L1/L2 STAGE RESPONSE TEXT\n'+raw}]
                put(out/'D0_DELIVERY.json',{'d0_sha256':sha(d0/'D0.json'),'raw_sha256':hashlib.sha256(raw.encode()).hexdigest(),'first_new_stage':'L3','reused_not_generated':['L1','L2']})
            if stage in ['L2','L4']:
                inputs+=[{'type':'text','text':session.integration_instruction(stage)}]
            put(out/f'DISPATCH_{stage}.json',{'thread':tid,'stage':stage,'utc':now()});start=time.monotonic()
            print('DISPATCH',cid,capability,stage,tid,now(),flush=True)
            done=client.turn(tid,inputs,call,timeout_s=2400)
            put(out/f'{stage}_TERMINAL.json',done)
            write(out/f'{stage}_RAW.md','\n\n'.join(i.get('text','') for i in done['turn'].get('items',[]) if i.get('type')=='agentMessage'))
            put(out/f'{stage}_COST.json',{**pilot.usage(client),'stage_elapsed_s':time.monotonic()-start,'prefix_elapsed_s':time.monotonic()-t0})
            assert done['turn']['status']=='completed' and stage in session.outputs,'No completed accepted stage'
            save_state(out,session)
            if stage in ['L1','L3','L4']:
                name={'L1':'DRAFT','L3':'PRE_L4','L4':'POST_L4'}[stage]
                put(out/(name+'.json'),{'stages':copy.deepcopy(session.outputs),'question_ledger':copy.deepcopy(session.questions),'delivered_evidence':copy.deepcopy(session.adapter.delivered),'revision_policy':'Explicit event revisions update final judgments; original stages retained.'})
            print('LOCKED_STAGE',cid,capability,stage,now(),flush=True)
        write(out/'FINAL_REPORT.md',session.outputs['L4']['final_report']);complete=True
    except Exception as e:err={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    finally:
        if client:client.close()
        put(out/'USAGE.json',pilot.usage(client));put(out/'EXECUTION.json',{'complete':complete,'error':err,'elapsed_s':time.monotonic()-t0,'thread':getattr(client,'tid',None),'active_turn':getattr(client,'active',None),'unresolved_active_turn':bool(getattr(client,'active',None) and getattr(client,'active',None) not in getattr(client,'terminals',{})),'confirmed_turn_terminals':getattr(client,'terminals',{})})
        if session:put(out/'PARTIAL_STAGES.json',session.outputs);put(out/'QUESTION_LEDGER.json',session.questions);save_state(out,session)
        lock(out,'COMPLETE' if complete else 'INCOMPLETE')
    if not complete:raise RuntimeError(json.dumps(err,ensure_ascii=False))
    put(H/'generation_index'/f'{cid}_{capability}.json',{'path':str(out.relative_to(ROOT)),'lock_sha256':sha(out/'RESULT_LOCK.json')})
    return out

if __name__=='__main__':
    from parallel_v22 import main
    main()
