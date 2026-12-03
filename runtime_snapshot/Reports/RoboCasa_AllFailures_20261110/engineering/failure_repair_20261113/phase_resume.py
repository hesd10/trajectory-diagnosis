"""Resume only confirmed empty quota failures; preserve successful stage prefixes."""
import sys,pathlib,copy,shutil,time,json
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from common import *
import phase as original

def failed(old,terminal_name='TERMINAL.json',outer=None):
    assert verify_lock(outer or old)['status']=='INCOMPLETE','Not an incomplete locked attempt'
    t=read(old/terminal_name)
    assert t['turn']['status']=='failed' and (t['turn'].get('error') or {}).get('codexErrorInfo')=='usageLimitExceeded','Not the confirmed quota failure'
    assert not t['turn'].get('items'),'Failed turn contains work; reconcile separately'
    assert read(old/'PROCESS_EXIT.json')['exited'] is True,'Process state unknown'
    return t

def install_quota_notice():
    from s1_subscription_transport import OfficialCodex
    prior=OfficialCodex.receive
    def receive(self,*args,**kwargs):
        obj=prior(self,*args,**kwargs)
        if obj.get('method')=='turn/completed':
            p=obj.get('params',{});t=p.get('turn',{});code=(t.get('error') or {}).get('codexErrorInfo')
            if t.get('status')=='failed' and code=='usageLimitExceeded':
                pause=B/'PAUSE_NEW_DISPATCH'
                try:write(pause,json.dumps({'utc':now(),'reason':'LIVE_PROVIDER_USAGE_LIMIT','thread':p.get('threadId'),'turn':t.get('id'),'source':str(self.output),'no_local_token_cap':True}))
                except FileExistsError:pass
        return obj
    OfficialCodex.receive=receive

def candidate(row):
    import evaluate,review,materials
    cid=row['case_id'];old=RUNROOT/'reference'/cid/'attempt_01';new=old.parent/'attempt_resume_01';target=B/'references'/f'{cid}.json'
    if target.exists():
        l=read(target.with_suffix('.lock.json'));assert sha(target)==l['sha256']
        matches=[p for p in (old,new) if (p/'RESULT_LOCK.json').exists() and sha(p/'RESULT_LOCK.json')==l['source_lock_sha256']]
        assert len(matches)==1 and verify_lock(matches[0])['status']=='COMPLETE'
        evaluate.validate_reference(read(target),cid);return target
    if not old.exists() or verify_lock(old)['status']=='COMPLETE':return evaluate.run(row,'reference')
    terminal=failed(old)
    assert read(old/'CLAIM.json')['case_id']==cid and read(old/'CLAIM.json')['selection_sha256']==sha(B/'SELECTION.json')
    dest=materials.prepare_reference(row)
    assert read(old/'INPUT_HASHES.json')==materials.check(dest)
    assert (old/'PROMPT.txt').read_text(encoding='utf-8')==(B/'REFERENCE_PROMPT.txt').read_text(encoding='utf-8')
    assert not (old/'RAW_REVIEW.md').read_text(encoding='utf-8').strip()
    from continued_client import check_remote_terminal
    Parent=review.Reviewer
    class Retry(Parent):
        def new_thread(self,prompt):
            check_remote_terminal(self,terminal)
            return super().new_thread(prompt)
    review.Reviewer=Retry
    try:
        mod=module('empty_candidate_resume',HERE/'evaluate_resume.py')
        return mod.run(row,'reference')
    finally:review.Reviewer=Parent

def copy_exact(src,dest):
    shutil.copyfile(src,dest);assert sha(src)==sha(dest)

def recover_delivered_refs(old, session, out):
    """Rehydrate supplemental E-* receipts from the preserved tool boundary.

    A partial active chain can fail before PRE_L4 exists.  In that case the
    question ledger still references image/state receipts created by earlier
    completed turns.  We recover only the exact reference metadata embedded in
    those saved responses; no new evidence is decoded or requested.
    """
    src=old/'tool_evidence';
    if not src.exists():return 0
    # Keep the preserved source transcript separate from the live binding's
    # tool_evidence directory, which must be created exclusively by the
    # SubscriptionBinding constructor.
    dst=out/'recovered_tool_evidence';dst.mkdir(parents=True,exist_ok=True)
    found=0
    for p in src.rglob('*'):
        if p.is_file():
            q=dst/p.relative_to(src);q.parent.mkdir(parents=True,exist_ok=True);copy_exact(p,q)
            if p.name.endswith('_response.json'):
                try:obj=read(p)
                except Exception:continue
                for item in obj.get('contentItems',[]):
                    if item.get('type')!='inputText':continue
                    try:payload=json.loads(item.get('text',''))
                    except Exception:continue
                    for ref in payload.get('evidence',[]) if isinstance(payload,dict) else []:
                        eid=ref.get('evidence_id')
                        if eid:
                            session.adapter.delivered[eid]=ref;found+=1
    put(out/'REHYDRATED_DELIVERED.json',{'source':str(src.resolve().relative_to(ROOT.resolve())),'reference_count':len(session.adapter.delivered),'supplemental_reference_occurrences':found,'source_files_sha256':{str(p.relative_to(src)):sha(p) for p in src.rglob('*') if p.is_file()}})
    return found

def chain_suffix(row,kind):
    """Resume a confirmed quota-failed workflow from its completed prefix.

    The original recovery helper was deliberately scoped to Q56/active.  For
    this repair version we keep the same evidence/session contract, but derive
    the next stage from the locked partial journal.  No completed stage is
    replayed and every repair attempt gets its own immutable directory.
    """
    import pilot
    from continued_client import ContinuedClient
    cid=row['case_id'];old=RUNROOT/kind/cid/'attempt_01'
    order=['L1','L2','L3','L4']
    partial=read(old/'PARTIAL_STAGES.json')
    completed=[s for s in order if s in partial and (old/f'{s}_TERMINAL.json').exists() and read(old/f'{s}_TERMINAL.json')['turn']['status']=='completed']
    assert completed==order[:len(completed)],'Non-prefix partial chain; preserve and isolate'
    assert len(completed)<len(order),'No missing stage to resume'
    stages={s:copy.deepcopy(partial[s]) for s in completed}
    next_stage=order[len(completed)]
    terminal=failed(old,f'{next_stage}_TERMINAL.json')
    original.verify_method_binding(cid,kind,old)
    n=1
    while True:
        out=old.parent/f'attempt_repair_{n:02d}'
        if not out.exists():break
        if (out/'RESULT_LOCK.json').exists() and verify_lock(out)['status']=='COMPLETE':return out
        n+=1
    snapshot=read(old/'PRE_L4.json') if (old/'PRE_L4.json').exists() else {'stages':copy.deepcopy(stages),'question_ledger':read(old/'QUESTION_LEDGER.json'),'delivered_evidence':{},'revision_policy':'Earlier text retained. Only explicitly linked later revisions supersede; hypotheses remain conditional.'}
    questions=copy.deepcopy(snapshot['question_ledger'])
    assert snapshot['stages']==stages and snapshot['question_ledger']==questions
    for s in completed:
        assert read(old/f'{s}_TERMINAL.json')['turn']['status']=='completed'
    out.mkdir();start=time.monotonic();session=None;client=None;status='INCOMPLETE';err=None
    try:
        reuse_names=['INPUT_RECEIPT.json','MODEL_INSTRUCTIONS.md']
        for s in completed:reuse_names.extend([s+'_RAW.md',s+'_TERMINAL.json',s+'_COST.json'])
        for name in reuse_names:
            if (old/name).exists():copy_exact(old/name,out/name)
        if (old/'PRE_L4.json').exists():copy_exact(old/'PRE_L4.json',out/'PRE_L4.json')
        put(out/'CLAIM.json',{'case_id':cid,'selection_sha256':sha(B/'SELECTION.json'),'old_lock_sha256':sha(old/'RESULT_LOCK.json'),'utc':now(),'missing_stages':order[len(completed):],'repair_kind':'generic_prefix_resume'})
        j=old/'journal/access_and_chain.jsonl'
        put(out/'REUSED_STAGES.json',{'source':str(old.relative_to(ROOT)),'source_lock_sha256':sha(old/'RESULT_LOCK.json'),'stages':list(completed),'source_journal_sha256':sha(j) if j.exists() else None})
        session=pilot.session_for(row['entry']['case'],out);pilot.install_base_access(session,row,kind)
        recover_delivered_refs(old,session,out)
        reused_images=[]
        for folder in ['journal/delivered_images','delivered_images']:
            srcdir=old/folder
            if not srcdir.exists():continue
            for src in srcdir.rglob('*'):
                if not src.is_file():continue
                dst=out/folder/src.relative_to(srcdir);dst.parent.mkdir(parents=True,exist_ok=True)
                copy_exact(src,dst);reused_images.append({'source':str(src.relative_to(ROOT)),'saved':str(dst.relative_to(out)),'sha256':sha(src)})
        put(out/'REUSED_IMAGES.json',reused_images)
        session.adapter.delivered.update(copy.deepcopy(snapshot['delivered_evidence']))
        session.questions=copy.deepcopy(questions)
        for stage,answer in stages.items():session.submit(stage,copy.deepcopy(answer))
        assert session.outputs==stages and session.questions==questions and session.stage==next_stage
        prompt=(old/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')
        assert pilot.workflow_instructions(session,kind)==prompt
        binding=pilot.SubscriptionBinding(session,out/'tool_evidence');binding.turn_stage=next_stage
        cwd=out/'empty_workspace';cwd.mkdir();client=ContinuedClient(out,cwd);client.usage=copy.deepcopy(read(old/'USAGE.json')['threads'])
        tid=client.resume_original(terminal,prompt)
        stage=next_stage
        while stage:
            binding.turn_stage=stage
            inputs=[{'type':'text','text':f'Complete and submit {stage} only, in English. Preserve the established evidence, uncertainty, attribution and question-ledger contract. End this turn after submission. Case key: '+row['execution_id']}]
            put(out/f'DISPATCH_{stage}.json',{'thread':tid,'stage':stage,'utc':now(),'resumed_from':str(old.relative_to(ROOT))})
            t0=time.monotonic();done=client.turn(tid,inputs,binding.call,timeout_s=2400);put(out/f'{stage}_TERMINAL.json',done)
            write(out/f'{stage}_RAW.md','\n\n'.join(i['text'] for i in done['turn'].get('items',[]) if i.get('type')=='agentMessage'))
            put(out/f'{stage}_COST.json',{**pilot.usage(client),'stage_elapsed_s':time.monotonic()-t0,'prefix_elapsed_s':read(old/'EXECUTION.json')['elapsed_s']+time.monotonic()-start,'includes_prior_failed_attempt_duration':True})
            assert done['turn']['status']=='completed' and stage in session.outputs
            if stage=='L3':put(out/'PRE_L4.json',{'stages':copy.deepcopy(session.outputs),'question_ledger':copy.deepcopy(session.questions),'delivered_evidence':copy.deepcopy(session.adapter.delivered),'revision_policy':snapshot['revision_policy']})
            stage=order[order.index(stage)+1] if order.index(stage)+1<len(order) else None
        assert session.stage=='complete'
        put(out/'POST_L4.json',{'stages':copy.deepcopy(session.outputs),'question_ledger':copy.deepcopy(session.questions),'delivered_evidence':copy.deepcopy(session.adapter.delivered),'revision_policy':snapshot['revision_policy']})
        status='COMPLETE'
    except Exception as e:err={'type':type(e).__name__,'message':str(e)};raise
    finally:
        if client:client.close()
        put(out/'USAGE.json',pilot.usage(client));put(out/'EXECUTION.json',{'status':status,'error':err,'elapsed_s':read(old/'EXECUTION.json')['elapsed_s']+time.monotonic()-start,'recovery_elapsed_s':time.monotonic()-start,'thread':getattr(client,'tid',None)})
        if session:put(out/'PARTIAL_STAGES.json',session.outputs);put(out/'QUESTION_LEDGER.json',session.questions)
        lock(out,status);verify_lock(old)
    return out

def reflect_suffix(row):
    import generate_baseline
    from continued_client import check_remote_terminal
    cid=row['case_id'];old=RUNROOT/'reflect'/cid/'attempt_01';out=old.parent/'attempt_resume_01'
    assert cid=='Q57','Other REFLECT failure needs local reconciliation'
    assert verify_lock(old)['status']=='INCOMPLETE';original.verify_method_binding(cid,'reflect',old)
    terminal=failed(old/'call_01_verify',outer=old)
    assert sorted(p.name for p in old.glob('call_*'))==['call_00_summary','call_01_verify']
    mod=module('reflect_suffix_recovery',HERE/'reflect_resume.py');basecall=mod.call
    Parent=generate_baseline.Client
    class RetryClient(Parent):
        def new_thread(self,prompt,tools):
            if self.output.name=='call_01_verify':check_remote_terminal(self,terminal)
            return super().new_thread(prompt,tools)
    mod.Client=RetryClient
    def call(dest,name,prompt,items,allowed):
        if name!='call_00_summary':return basecall(dest,name,prompt,items,allowed)
        src=old/name
        assert read(src/'TERMINAL.json')['turn']['status']=='completed' and read(src/'PROCESS_EXIT.json')['exited']
        assert (src/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')==mod.P.BASE+prompt
        inputs=list(src.glob('turn_input_*.json'));assert len(inputs)==1 and read(inputs[0])['input']==items
        d=read(src/'OUTPUT.json');assert mod.V.parse((src/'RAW.txt').read_text(encoding='utf-8'))==d
        mod.V.validate_refs(d,allowed);shutil.copytree(src,dest/name)
        assert {str(p.relative_to(src)):sha(p) for p in src.rglob('*') if p.is_file()}=={str(p.relative_to(dest/name)):sha(p) for p in (dest/name).rglob('*') if p.is_file()}
        put(dest/'REUSED_STAGES.json',{'source':str(old.relative_to(ROOT)),'source_lock_sha256':sha(old/'RESULT_LOCK.json'),'stages':[name],'new_model_calls_for_reused_stage':0})
        return d
    mod.call=call;mod.run(row);verify_lock(old);return out

def main(cid,stage):
    verify_freeze();verify_repair()
    assert not (B/'PAUSE_NEW_DISPATCH').exists(),'Shared pause: stage has not started; no model dispatch'
    import binding;binding.install()
    install_quota_notice()
    import pilot,evaluate,materials,baseline_contract,review,retry_transport
    retry_transport.install()
    prior=original.method_path
    def method_path(c,k):
        p=prior(c,k)
        if p:return p
        n=RUNROOT/k/c/'attempt_resume_01'
        if n.exists():
            assert verify_lock(n)['status']=='COMPLETE','Recovery incomplete; do not duplicate'
            original.verify_method_binding(c,k,n);return n
        return None
    original.method_path=method_path
    key=original.key_setup(cid);baseline_contract.parse=key.parse
    row=next(r for r in selected() if r['case_id']==cid)
    if stage=='candidate':return candidate(row)
    if stage in {'active','fixed','reflect'}:
        effective=method_path(cid,stage)
        if effective:return original.save_method(cid,stage,effective)
        old=RUNROOT/stage/cid/'attempt_01'
        if old.exists():
            p=reflect_suffix(row) if stage=='reflect' else chain_suffix(row,stage)
            return original.save_method(cid,stage,p)
    # The frozen entry also calls install(). Reinstalling wraps the same RPC
    # twice and attempts to write exclusive isolation receipts twice.
    installer=binding.install
    binding.install=lambda:None
    try:return original.main(cid,stage)
    finally:binding.install=installer

def verify_repair():
    d=read(HERE/'REPAIR_FREEZE.json')
    assert sha(HERE/'REPAIR_FREEZE.json')==read(HERE/'REPAIR_FREEZE.lock.json')['sha256']
    for name,h in d['files'].items():assert sha(HERE/name)==h,'Recovery source changed'
    for rel,h in read(HERE/'SOURCE_HASHES.json').items():assert sha(ROOT/rel)==h,'Frozen original changed'

if __name__=='__main__':
    with original.live_slots(sys.argv[1]):main(sys.argv[1],sys.argv[2])
