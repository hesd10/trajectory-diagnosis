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

def chain_suffix(row,kind):
    # Currently only Q56 active has a partial successful chain. Do not generalize
    # unknown partial journals into a new diagnosis or silently replay any prefix.
    import pilot
    from continued_client import ContinuedClient
    cid=row['case_id'];old=RUNROOT/kind/cid/'attempt_01';out=old.parent/'attempt_resume_01'
    assert (cid,kind)==('Q56','active'),'Other partial chain requires local reconciliation'
    terminal=failed(old,'L4_TERMINAL.json')
    original.verify_method_binding(cid,kind,old)
    if out.exists():assert verify_lock(out)['status']=='COMPLETE';return out
    snapshot=read(old/'PRE_L4.json');stages=read(old/'PARTIAL_STAGES.json');questions=read(old/'QUESTION_LEDGER.json')
    assert list(stages)==['L1','L2','L3'] and snapshot['stages']==stages and snapshot['question_ledger']==questions
    for s in stages:assert read(old/f'{s}_TERMINAL.json')['turn']['status']=='completed'
    out.mkdir();start=time.monotonic();session=None;client=None;status='INCOMPLETE';err=None
    try:
        for name in ['INPUT_RECEIPT.json','MODEL_INSTRUCTIONS.md','PRE_L4.json']+[s+suffix for s in stages for suffix in ['_RAW.md','_TERMINAL.json','_COST.json']]:copy_exact(old/name,out/name)
        put(out/'CLAIM.json',{'case_id':cid,'selection_sha256':sha(B/'SELECTION.json'),'old_lock_sha256':sha(old/'RESULT_LOCK.json'),'utc':now(),'missing_stages':['L4']})
        put(out/'REUSED_STAGES.json',{'source':str(old.relative_to(ROOT)),'source_lock_sha256':sha(old/'RESULT_LOCK.json'),'stages':list(stages),'source_journal_sha256':sha(old/'journal/access_and_chain.jsonl')})
        session=pilot.session_for(row['entry']['case'],out);pilot.install_base_access(session,row,kind)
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
        assert session.outputs==stages and session.questions==questions and session.stage=='L4'
        prompt=(old/'MODEL_INSTRUCTIONS.md').read_text(encoding='utf-8')
        assert pilot.workflow_instructions(session,kind)==prompt
        binding=pilot.SubscriptionBinding(session,out/'tool_evidence');binding.turn_stage='L4'
        cwd=out/'empty_workspace';cwd.mkdir();client=ContinuedClient(out,cwd);client.usage=copy.deepcopy(read(old/'USAGE.json')['threads'])
        tid=client.resume_original(terminal,prompt)
        inputs=[{'type':'text','text':'Complete and submit L4 only, in English. Preserve the established evidence, uncertainty, attribution and question-ledger contract. End this turn after submission. Case key: '+row['execution_id']}]
        put(out/'DISPATCH_L4.json',{'thread':tid,'stage':'L4','utc':now()})
        done=client.turn(tid,inputs,binding.call,timeout_s=2400);put(out/'L4_TERMINAL.json',done)
        write(out/'L4_RAW.md','\n\n'.join(i['text'] for i in done['turn'].get('items',[]) if i.get('type')=='agentMessage'))
        elapsed=time.monotonic()-start
        put(out/'L4_COST.json',{**pilot.usage(client),'stage_elapsed_s':elapsed,'prefix_elapsed_s':read(old/'EXECUTION.json')['elapsed_s']+elapsed,'includes_prior_failed_attempt_duration':True})
        assert done['turn']['status']=='completed' and session.stage=='complete'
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
