"""One-time mechanical derivative; retain old code, record complete diffs."""
import pathlib,json,hashlib,difflib,shutil
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1];P=H.parent/'RoboCasa_DiagnosticV21_Development_20261117'
def save(n,s):
 p=H/n;assert not p.exists(),n;p.write_text(s,encoding='utf-8')
def change(s,a,b):
 assert a in s,a;return s.replace(a,b)
def main():
 assert not (H/'FREEZE.json').exists()
 save('settings.py',"from pathlib import Path\nH=Path(__file__).resolve().parent\nROOT=H.parents[1]\nCASES=['Q62','Q131','Q135','Q94','Q07','Q97','Q28','Q123']\nMODES=['fixed','active']\ndef cohort(cid):\n assert cid in CASES\n return 'development8'\ndef members(name):\n assert name=='development8'\n return CASES\n")
 s=(P/'run_v2.py').read_text('utf-8').replace('diagnosticv21-development-20261117','diagnosticv22-dev8-20261118').replace('V2.1 contract','V2.2 contract')
 s=change(s,'def generation_path(cid):','def generation_path(cid,capability):\n    assert capability in [\'fixed\',\'active\']')
 s=change(s,"f'{cid}.json'","f'{cid}_{capability}.json'")
 s=change(s,"RUN/'generation'/cid","RUN/'generation'/(cid+'_'+capability)")
 s=change(s,'def verify_generation_binding(entry,out):','def verify_generation_binding(entry,out,capability):')
 s=change(s,"claim=read(out/'CLAIM.json')","claim=read(out/'CLAIM.json')\n    assert claim['evidence_capability']==capability,'Evidence mode binding mismatch'")
 s=change(s,'def base_access(session,row):','def base_access(session,row,capability):\n    assert capability in [\'fixed\',\'active\']')
 s=change(s,"ns['install_base_access'](session,row,'active')","ns['install_base_access'](session,row,capability)\n    session.evidence_capability=capability")
 s=change(s,'def generation(entry):','def generation(entry,capability):\n    assert capability in [\'fixed\',\'active\']')
 s=change(s,'from gate_v21 import assert_authorized','from gate_v22 import assert_authorized')
 s=change(s,'out=generation_path(cid);','out=generation_path(cid,capability);')
 s=change(s,'verify_generation_binding(entry,out);','verify_generation_binding(entry,out,capability);')
 s=change(s,'verify_generation_binding(entry,previous)','verify_generation_binding(entry,previous,capability)')
 s=change(s,"attempts=sorted(out.parent.glob('attempt_*'));previous=attempts[-1]","attempts=sorted(out.parent.glob('attempt_*'));assert [p.name for p in attempts]==[f'attempt_{i:02d}' for i in range(1,len(attempts)+1)],'Noncontiguous attempts';previous=attempts[-1]")
 s=change(s,"'token_policy':'ACCOUNTING_ONLY'","'token_policy':'ACCOUNTING_ONLY','evidence_capability':capability")
 s=change(s,'base_access(session,row)','base_access(session,row,capability)')
 s=change(s,"'continued_original_thread':bool(previous)","'continued_original_thread':bool(previous),'evidence_capability':capability")
 s=change(s,"if stage=='L1' and not previous:inputs+=items","if stage=='L1' and not previous:\n                inputs+=[{'type':'text','text':'Evidence capability for this run: '+capability+'. '+CAPABILITY_NOTICE}]+items\n            if stage in ['L2','L4']:\n                inputs+=[{'type':'text','text':session.integration_instruction(stage)}]")
 s=change(s,"print('DISPATCH',cid,stage","print('DISPATCH',cid,capability,stage")
 s=change(s,"print('LOCKED_STAGE',cid,stage","print('LOCKED_STAGE',cid,capability,stage")
 s=change(s,'from v2_session import V2Session,PROMPT','from v2_session import V2Session,PROMPT,CAPABILITY_NOTICE')
 s=change(s,'from controller_v21 import main','from controller_v22 import main');save('run_v2.py',s)
 s=(P/'v2_session.py').read_text('utf-8').replace('V2.1','V2.2').replace('v21_','v22_')
 s=change(s,"COMMON=['case_key','stage','mode']",'''COMMON=['case_key','stage','mode']
CAPABILITY_NOTICE="Both capabilities use the same stages and reasoning checks. Fixed permits only base_records re-reading of the common initial package, without new frames, crops, views or records. Active additionally permits the original execution-bound evidence operations. If evidence is unavailable, record the specific gap and finish normally; do not repeat blocked operations."
INTEGRATION_SCOPES={'relation_retention','consequential_conflicts','source_strength'}''')
 s=change(s,"'question_ledger':self.questions,'system_contract':self.contract}","'question_ledger':self.questions,'system_contract':self.contract,'evidence_capability':getattr(self,'evidence_capability',None)}")
 at='    def submit(self,stage,answer):'
 insert='''    def integration_instruction(self,stage):
        require(stage in ['L2','L4'],'integration_stage')
        prior='L1' if stage=='L2' else 'L2'
        ids=[e['event_id'] for e in self.outputs[prior]['events']]
        return ('Before submission, reconcile the existing '+prior+' events '+', '.join(ids)+
          ' against the integrated account. Use three concise existing '+
          ('phase_checks' if stage=='L2' else 'omission_checks')+
          ' rows with exact scopes relation_retention, consequential_conflicts, source_strength. '+
          'Their findings identify relevant event IDs, retained relations or specific narrowing, '+
          'and material conflicts/source upgrades or explicitly none found. Cite original evidence, '+
          'not prior labels as proof. Do not repeat the event table or invent an issue. '+
          'Write changes into the events and report with existing explicit revisions; '+
          'these checks are process receipts, not proof of semantic correctness.')

    def integration_checks(self,stage,answer):
        rows=answer.get('phase_checks' if stage=='L2' else 'omission_checks',[])
        scopes=[r.get('scope') for r in rows]
        require(all(scopes.count(s)==1 for s in INTEGRATION_SCOPES),'integration_checks_missing_or_duplicate')
        for r in rows:
            if r.get('scope') in INTEGRATION_SCOPES:
                require(bool(self._refs(r.get('evidence_refs',[]))),'integration_check_original_evidence_required')
        # Structural linkage only: never grade semantic preservation using keywords.
        if stage=='L4':
            import re
            report=answer.get('final_report','')
            for e in answer.get('final_events',[]):
                require(re.search(r'(?<![A-Za-z0-9_-])'+re.escape(e['event_id'])+r'(?![A-Za-z0-9_-])',report) is not None,'final_narrative_event_link_missing')

'''
 s=change(s,at,insert+at)
 s=change(s,"        if stage in ['L1','L2']:","        if stage in ['L2','L4']:self.integration_checks(stage,answer)\n        if stage in ['L1','L2']:")
 save('v2_session.py',s)
 prompt=(P/'GENERATION_PROMPT.txt').read_text('utf-8')
 prompt+='''
Integration checkpoints (same in both evidence capabilities):
Use the existing L2 phase_checks and L4 omission_checks, not a new claim ledger. Include exactly one row for each scope relation_retention, consequential_conflicts, source_strength. Each cites original evidence and describes the finding, relevant event IDs and any remaining gap; "none found" is valid when justified. Do not force contradictions, queries, extra events or a fixed number of anomalies.
relation_retention: compare supported object/action/necessary before-after relations and meaningful outcomes with the earlier event timeline and the current narrative. Preserve relations needed to understand progress, failure or recovery; when narrowing/removing one, use the existing explicit revision and reason. Do not require incidental directions, coordinates, counts or every motion. If a relation was never established, retain the gap rather than claiming it was lost in compression. All final event IDs must occur at their substantive locations in the complete final narrative; ID presence is only a locator, not evidence of correct prose.
consequential_conflicts: inspect apparent disagreements among available observations, measurements, returned fields and historical explanations that change process interpretation. Compare sources, time domains and field meanings before treating them as contradictions. Different times, detection versus possession, a requested operation versus achievement, or a measurement versus its interpretation may explain the difference. Describe the meaningful contrast and its resolution or specific uncertainty in the event/report itself, not just this check. Keep the established progress even when the conflict's physical cause is unknown.
source_strength: inspect decisive upgrades from a historical subject's explanation, detector output, projected proximity or sampled endpoints to established physical cause, identity continuity, support, possession or continuous transport. Identify the actual original support and counterevidence for the stronger claim. Attribute historical explanations as such unless independently supported. A general caution elsewhere does not repair a definite overstatement: explicitly revise the affected event and narrative while preserving supported motion and endpoints. Existing L3/L4 premise checks remain in force; do not duplicate them in a second ledger.
The runtime will remind you of existing event IDs at these two checkpoints and validate structural check/evidence bindings only. Semantic sufficiency remains your responsibility. Follow the supplied evidence capability notice; a blocked supplemental operation supplies no evidence and is not a reason to loop or invent a result.
'''
 save('GENERATION_PROMPT.txt',prompt)
 s=(P/'score_v2.py').read_text('utf-8').replace('Four anonymous','Five anonymous').replace('Four anonymous','Five anonymous')
 s=s.replace('gate_v21','gate_v22').replace("'R03','R04'}","'R03','R04','R05'}").replace("{'direct','reflect','old_active','new_active'}","{'direct','reflect','old_active','new_fixed','new_active'}")
 s=change(s,"assert set(completion)==set(required)","assert set(completion)=={c+'_'+m for c in required for m in ['fixed','active']}")
 s=change(s,"    for c,h in completion.items():\n        assert sha(generation_path(c)/'RESULT_LOCK.json')==h and verify_lock(generation_path(c))['status']=='COMPLETE'\n        verify_generation_binding(entries[c],generation_path(c))","    for key,h in completion.items():\n        c,mode=key.rsplit('_',1)\n        assert sha(generation_path(c,mode)/'RESULT_LOCK.json')==h and verify_lock(generation_path(c,mode))['status']=='COMPLETE'\n        verify_generation_binding(entries[c],generation_path(c,mode),mode)")
 s=change(s,"('new_active',generation_path(cid))","('new_fixed',generation_path(cid,'fixed')),('new_active',generation_path(cid,'active'))")
 s=change(s,"if name=='new_active':verify_generation_binding(entry,p)","if name.startswith('new_'):verify_generation_binding(entry,p,name[4:])")
 s=change(s,"new=generation_path(cid);post=read(new/'POST_L4.json')","new=generation_path(cid,'active');post=read(new/'POST_L4.json')")
 s=s.replace('2026111703','2026111803').replace('==4','==5').replace('range(1,5)','range(1,6)').replace('all_four_complete_outputs_read','all_five_complete_outputs_read')
 s=s.replace("['DiagnosticV21'","['DiagnosticV22','diagnostic-v22','V2.2 contract','DiagnosticV21'")
 save('score_v2.py',s)
 sp=(P/'SCORE_PROMPT.txt').read_text('utf-8').replace('four effective','five effective').replace('R01-R04','R01-R05').replace('all_four_complete_outputs_read','all_five_complete_outputs_read');save('SCORE_PROMPT.txt',sp)
 s=(P/'report_v21.py').read_text('utf-8')
 s=change(s,"methods=['direct','reflect','old_active','new_active']","methods=['direct','reflect','old_active','new_fixed','new_active']")
 start=s.index("        if group=='pilot':")
 end=s.index('        plook=',start)
 s=s[:start]+"        prev=read(ROOT/e['historical_v21_score']);pm=read(ROOT/e['historical_v21_mapping'])['labels'];convert={'new_active':'old_active','direct':'direct','reflect':'reflect'}\n"+s[end:]
 s=s.replace("choices=['pilot','development24']","choices=['development8']");save('report_v22.py',s)
 (H/'engineering').mkdir(exist_ok=True)
 diffs=[]
 for n in ['run_v2.py','v2_session.py','GENERATION_PROMPT.txt','score_v2.py','SCORE_PROMPT.txt']:
  diffs+=list(difflib.unified_diff((P/n).read_text('utf-8').splitlines(True),(H/n).read_text('utf-8').splitlines(True),fromfile='V21/'+n,tofile='V22/'+n))
 save('engineering/V21_V22.diff',''.join(diffs))
if __name__=='__main__':main()
