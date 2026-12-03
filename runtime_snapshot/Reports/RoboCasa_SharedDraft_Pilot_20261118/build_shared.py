"""One-time offline assembly. No inference imports/calls; original sources retained."""
import pathlib,json,hashlib,copy,difflib,sys
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1]
OLD=ROOT/'Reports/RoboCasa_DiagnosticV22_Dev8_20261118'
CASES=['Q07','Q131','Q62','Q135']
sys.path.insert(0,str(ROOT/'Reports/RoboCasa_AllFailures_20261110'))
from common import verify_lock
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def write(p,s):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s,encoding='utf-8')
def replace(s,a,b):assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
def source(n):return (OLD/n).read_text(encoding='utf-8')
def save(n,s):
 write(H/n,s)
 if (OLD/n).exists():write(H/'engineering/diffs'/(n+'.diff'),''.join(difflib.unified_diff(source(n).splitlines(True),s.splitlines(True),fromfile='frozen_v22/'+n,tofile='shared_draft/'+n)))

def main():
 assert not (H/'DEVELOPMENT_MANIFEST.json').exists(),'Assembly already exists; do not overwrite'
 entries={e['case_id']:e for e in read(OLD/'DEVELOPMENT_MANIFEST.json')['cases']};manifest=[];d0sources={}
 for cid in CASES:
  entry=entries[cid];src=ROOT/read(OLD/'generation_index'/f'{cid}_fixed.json')['path']
  assert src.resolve().is_relative_to((ROOT/'p1/runs/robocasa-diagnosticv22-dev8-20261118/generation'/f'{cid}_fixed').resolve())
  assert sha(src/'RESULT_LOCK.json')==read(OLD/'generation_index'/f'{cid}_fixed.json')['lock_sha256']
  assert verify_lock(src)['status']=='COMPLETE'
  claim=read(src/'CLAIM.json')
  assert claim['case_id']==cid and claim['execution_id']==entry['row']['execution_id'] and claim['evidence_capability']=='fixed' and claim['freeze_sha256']==sha(OLD/'FREEZE.json')
  post=read(src/'POST_L4.json');questions={};prefix=[];cut=None
  for line in (src/'journal/access_and_chain.jsonl').read_text(encoding='utf-8').splitlines(True):
   row=json.loads(line);prefix.append(line)
   if row['kind'].startswith('question_') and isinstance(row.get('question'),dict):questions[row['question']['id']]=row['question']
   if row['kind']=='v22_stage_structurally_validated' and row.get('stage')=='L2':cut=row;break
  assert cut
  stages={s:read(src/'journal'/f'{s}.json') for s in ['L1','L2']}
  assert stages=={s:post['stages'][s] for s in ['L1','L2']}
  assert not stages['L1']['query_updates'] and not stages['L2']['query_updates']
  assert all(not q['tools'] and not q['evidence_refs'] for q in questions.values()),'Handle actual pre-L2 query delivery explicitly'
  dest=H/'d0'/cid;dest.mkdir(parents=True)
  # Stage files and raw stage replies retain their source bytes. No old L3/L4 fields.
  for s in ['L1','L2']:
   (dest/(s+'.json')).write_bytes((src/'journal'/(s+'.json')).read_bytes())
   (dest/(s+'_RAW.md')).write_bytes((src/(s+'_RAW.md')).read_bytes())
  put(dest/'D0.json',{'stages':stages,'question_ledger':questions,'inherited_stage_policy':'Read-only original L1/L2; evidence-grounded explicit later revisions may correct them.'})
  write(dest/'JOURNAL_TO_L2.jsonl',''.join(prefix))
  (dest/'INPUT_RECEIPT.json').write_bytes((src/'INPUT_RECEIPT.json').read_bytes())
  provenance={'source':str(src.relative_to(ROOT)),'source_lock_sha256':sha(src/'RESULT_LOCK.json'),'cut_sequence':cut['sequence'],'cut_event_sha256':cut['event_sha256'],'cut_utc':cut['recorded_at_utc'],'d0_sha256':sha(dest/'D0.json'),'files':{p.name:sha(p) for p in dest.iterdir() if p.is_file()},'historical_L2_cumulative_usage':read(src/'L2_COST.json'),'not_new_model_stages':['L1','L2']}
  put(dest/'PROVENANCE.json',provenance);d0sources[cid]=provenance
  for rep in [1,2]:
   e=copy.deepcopy(entry);e['source_case']=cid;e['replicate']=rep;e['case_id']=cid+'_r'+str(rep);e['d0_path']=str(dest.relative_to(ROOT));e['d0_sha256']=sha(dest/'D0.json');e['d0_files']={p.name:sha(p) for p in dest.iterdir() if p.is_file()};manifest.append(e)
 put(H/'DEVELOPMENT_MANIFEST.json',{'cases':manifest,'execution_count':4,'task_count':4,'generation_paths':16,'review_count':8,'source_manifest_sha256':sha(OLD/'DEVELOPMENT_MANIFEST.json')})
 save('settings.py',"from pathlib import Path\nH=Path(__file__).resolve().parent\nROOT=H.parents[1]\nSOURCE_CASES="+repr(CASES)+"\nCASES=[c+'_r'+str(r) for c in SOURCE_CASES for r in [1,2]]\nMODES=['fixed','active']\ndef cohort(cid):\n assert cid in CASES\n return 'pilot'\ndef members(group):\n assert group=='pilot'\n return CASES\n")
 save('gate_v22.py',"from settings import CASES\ndef assert_authorized(cid):\n assert cid in CASES, 'Outside fixed SharedDraft scope'\n")
 prompt=source('GENERATION_PROMPT.txt')
 prompt=replace(prompt,'Work through L1, L2, L3, L4 in the same session, one submitted stage per turn.','L1 and L2 are supplied as a frozen shared draft D0, not newly generated in this session. Start with L3, then L4, one submitted stage per turn. D0 is a fallible prior diagnosis, not original evidence or Gold; correct it when evidence warrants. Do not regenerate L1/L2. Their contracts below describe the inherited fields.')
 prompt=replace(prompt,'L3: Investigate only consequential unresolved mechanisms.','L3: First identify consequential information gaps or conflicts in D0 and the supplied raw evidence. If the raw initial material is already sufficient but relations are not integrated, reread and compare the relevant records before sampling more images. If it is insufficient and a permitted source can help, investigate under this run\'s capability. If the modality cannot resolve contact, identity or causality, retain a specific unknown alongside the supported process. Each question/gap must name the affected event or judgment, the gap category, and a suitable source; reuse the existing question ledger rather than a new assertion inventory. Measurement/feedback/decision comparisons should first use the corresponding records; transient motion may justify denser images. Do not force queries. Investigate only consequential unresolved mechanisms.')
 prompt=replace(prompt,'L4: Check every existing L2 event and L3 hypothesis for support/counterevidence.','L4: Update D0 with explicit add/revise/retract changes supported by newly obtained or rechecked original evidence. Check whether each change introduces an unsupported increase in identity, support, possession, cause or timing certainty, removes a supported relationship without a reason, or loses historical attribution. D0 is not protected against valid correction. Retain unchanged events and deliver the complete current timeline and narrative, not just a patch. Check every existing L2 event and L3 hypothesis for support/counterevidence.')
 save('GENERATION_PROMPT.txt',prompt)
 save('v2_session.py',source('v2_session.py'))
 run=source('run_v2.py').replace('robocasa-diagnosticv22-dev8-20261118','robocasa-shared-draft-pilot-20261118')
 run=replace(run,"historical=read(ROOT/entry['sources']['methods']['active']['path']/'INPUT_RECEIPT.json')","historical=read(ROOT/entry['d0_path']/'INPUT_RECEIPT.json')")
 run=replace(run,"sha(pilot.B/'base_inputs'/cid/'INPUT_LOCK.json')","sha(pilot.B/'base_inputs'/entry['source_case']/'INPUT_LOCK.json')")
 run=replace(run,"    for entry in read(H/'DEVELOPMENT_MANIFEST.json')['cases']:\n", "    for entry in read(H/'DEVELOPMENT_MANIFEST.json')['cases']:\n        for n,h in entry['d0_files'].items():assert sha(ROOT/entry['d0_path']/n)==h,'D0 source changed'\n")
 run=replace(run,"            for st,d in state['stages'].items():session.submit(st,copy.deepcopy(d))","            inherit_d0(entry,out,session)\n            for st,d in state['stages'].items():\n                if st in ['L3','L4']:session.submit(st,copy.deepcopy(d))\n                else:assert d==session.outputs[st],'Inherited stage changed'\n            session.questions=copy.deepcopy(state['questions'])")
 run=replace(run,"        binding=pilot.SubscriptionBinding(session,out/'tool_evidence')","        if not previous:inherit_d0(entry,out,session)\n        binding=pilot.SubscriptionBinding(session,out/'tool_evidence')")
 run=replace(run,"    for stage in state['stages']:\n        t=read(out/f'{stage}_TERMINAL.json')","    for stage in state['stages']:\n        if stage in ['L1','L2']:continue  # inherited byte-checked D0, not new model receipts\n        t=read(out/f'{stage}_TERMINAL.json')")
 run=replace(run,"            if stage=='L1' and not previous:\n                inputs+=[{'type':'text','text':'Evidence capability for this run: '+capability+'. '+CAPABILITY_NOTICE}]+items", "            if stage=='L3' and not previous:\n                inputs+=[{'type':'text','text':'Evidence capability for this run: '+capability+'. '+CAPABILITY_NOTICE}]+items\n                d0=ROOT/entry['d0_path'];raw='\\n\\n'.join((d0/(s+'_RAW.md')).read_text(encoding='utf-8') for s in ['L1','L2'])\n                inputs+=[{'type':'text','text':'SHARED PRIOR DIAGNOSIS (not original evidence; explicitly revisable)\\n'+(d0/'D0.json').read_text(encoding='utf-8')+'\\nORIGINAL L1/L2 STAGE RESPONSE TEXT\\n'+raw}]\n                put(out/'D0_DELIVERY.json',{'d0_sha256':sha(d0/'D0.json'),'raw_sha256':hashlib.sha256(raw.encode()).hexdigest(),'first_new_stage':'L3','reused_not_generated':['L1','L2']})")
 run=run.replace('under the supplied V2.2 contract','under the supplied shared-draft contract')
 insert='''def inherit_d0(entry,out,session):
    d0=ROOT/entry['d0_path'];d=read(d0/'D0.json')
    assert list(d['stages'])==['L1','L2'] and sha(d0/'D0.json')==entry['d0_sha256']
    session.outputs=copy.deepcopy(d['stages']);session.questions=copy.deepcopy(d['question_ledger'])
    assert session.stage=='L3'
    for s in ['L1','L2']:
        shutil.copy2(d0/(s+'.json'),out/'journal'/(s+'.json'))
        shutil.copy2(d0/(s+'_RAW.md'),out/(s+'_RAW.md'))
    put(out/'REUSED_STAGES.json',{'source':entry['d0_path'],'d0_sha256':entry['d0_sha256'],'stages':['L1','L2'],'model_calls_for_inheritance':0})
    session.journal.record('shared_draft_inherited',source_sha256=entry['d0_sha256'],reused_stages=['L1','L2'],model_calls=0)

'''
 run=replace(run,'def generation(entry,capability):',insert+'def generation(entry,capability):')
 # Validate snapshot identity independently at every source reuse.
 run=replace(run,"    expected=read(ROOT/entry['sources']['methods']['active']['path']/'INPUT_RECEIPT.json')", "    reused=read(out/'REUSED_STAGES.json');assert reused['d0_sha256']==entry['d0_sha256']\n    expected=read(ROOT/entry['d0_path']/'INPUT_RECEIPT.json')")
 save('run_v2.py',run)
 score=source('score_v2.py')
 score=score.replace("{'R01','R02','R03','R04','R05'}","{'R01','R02','R03'}").replace("{'direct','reflect','old_active','new_fixed','new_active'}","{'old_active','new_fixed','new_active'}")
 score=replace(score,"src.parent.parent/'inputs/score'/cid","src.parent.parent/'inputs/score'/entry['source_case']")
 start=score.index("    p=ROOT/entry['sources']['methods']['direct']['path'];")
 end=score.index("    for name,p in [('old_active'",start)
 score=score[:start]+score[end:]
 score=score.replace('2026111803+int(cid[1:])',"2026111817+int(entry['source_case'][1:])*10+entry['replicate']")
 score=score.replace('==5','==3').replace('range(1,6)','range(1,4)').replace('all_five_complete_outputs_read','all_three_complete_outputs_read').replace('Five anonymous','Three anonymous').replace('Five anonymous','Three anonymous')
 score=score.replace("validate(read(target),cid,read(dest/'REFERENCE.json'))","validate(read(target),entry['source_case'],read(dest/'REFERENCE.json'))").replace("validate(d,cid,read(dest/'REFERENCE.json'))","validate(d,entry['source_case'],read(dest/'REFERENCE.json'))")
 score=score.replace("['DiagnosticV22'","['shared-draft contract','SharedDraft','DiagnosticV22'")
 save('score_v2.py',score)
 save('SCORE_PROMPT.txt',source('SCORE_PROMPT.txt').replace('five','three').replace('Five','Three').replace('R01–R05','R01–R03').replace('R01-R05','R01-R03'))
 save('exit_check.py',source('exit_check.py'))
 # Existing reviewed four-slot controller; only mechanical scope/group/ordering changes.
 parallel=(OLD/'engineering/parallel4_20261118/parallel_v22.py').read_text(encoding='utf-8')
 parallel=replace(parallel,"HERE=pathlib.Path(__file__).resolve().parent;H=HERE.parents[1]","HERE=pathlib.Path(__file__).resolve().parent;H=HERE")
 parallel=replace(parallel,"return [(phase,c,m) for c in CASES for m in MODES] if phase=='generation' else [(phase,c,'review') for c in CASES]", "return [(phase,c,m) for i,c in enumerate(CASES) for m in (MODES if i%2==0 else list(reversed(MODES)))] if phase=='generation' else [(phase,c,'review') for c in CASES]")
 parallel=parallel.replace('GENERATION_COMPLETE_development8.json','GENERATION_COMPLETE_pilot.json').replace('ANONYMOUS_COMPLETE_development8.json','ANONYMOUS_COMPLETE_pilot.json').replace('import finish_v22\n   finish_v22.main()','import finish_shared\n   finish_shared.main()')
 save('parallel_v22.py',parallel)
 # Keep accounting helpers and archive implementation, no original summaries reused.
 save('report_v22.py',source('report_v22.py'))
 save('package_v22.py',source('package_v22.py').replace('ANONYMOUS_COMPLETE_development8.json','ANONYMOUS_COMPLETE_pilot.json').replace("'summary_development8'","'summary_pilot','d0'").replace('ROBOCASA_V22_DEV8_REVIEW.zip','SHARED_DRAFT_PILOT_REVIEW.zip'))
 write(H/'ASSEMBLY_SOURCES.json',json.dumps({'files':{str(p.relative_to(ROOT)):sha(p) for p in OLD.iterdir() if p.suffix in ['.py','.txt','.json'] and p.is_file()},'parallel_source_sha256':sha(OLD/'engineering/parallel4_20261118/parallel_v22.py')},indent=2))
 print('assembled',len(manifest),'case-replicates /16 branches /8 reviews')
if __name__=='__main__':main()
