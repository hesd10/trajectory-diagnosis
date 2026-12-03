"""No-model acceptance and fault injection. Never reads the user's Gold directories."""
import base64
import copy
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import shlex
import sys
import time
from unittest.mock import patch
import subprocess
from PIL import Image
from .core import BoundaryError,MissingEvidence,Catalog,Journal,hash_bytes,digest_obj,write_new
from .cli import ROOT,open_session,exercise
from .evidence import EvidenceAdapter
from .chain import DiagnosticSession
from .interface import P1ToolBinding,run_provider_protocol

OUT=ROOT/'p1/runs'/('s1a-tests-'+time.strftime('%Y%m%dT%H%M%S'))
OUT.mkdir(parents=True,exist_ok=False)
CHECKS=[];OPENED=set();NETWORK=[];SPAWNS=[]

def audit(event,args):
    if event=='open' and isinstance(args[0],(str,bytes)):
        path=Path(args[0]).resolve()
        if path.is_relative_to(ROOT):
            relative=path.relative_to(ROOT).as_posix();OPENED.add(relative)
            require_safe='PrivateEvaluation' not in relative.split('/') and not relative.startswith('Reports/')
            if not require_safe:raise AssertionError('Test attempted forbidden Gold/report access: '+relative)
    if event=='socket.connect':NETWORK.append(str(args));raise AssertionError('Network forbidden in no-model test')
    if event=='subprocess.Popen':
        executable=args[0] or (shlex.split(args[1],posix=False)[0].strip('"') if isinstance(args[1],str) else args[1][0])
        SPAWNS.append(str(executable));assert Path(executable).stem.lower() in ['ffmpeg','ffprobe'] or Path(executable).name.startswith('ffmpeg-win-'),'Unexpected executable'

sys.addaudithook(audit)

def check(name,condition,details=None):
    CHECKS.append({'name':name,'passed':bool(condition),'details':details})
    if not condition:raise AssertionError(name)

def rejected(name,func,code=None):
    try:func()
    except (BoundaryError,MissingEvidence) as e:
        check(name,code is None or code in str(e),str(e));return
    check(name,False,'not rejected')

def wire(w):return json.loads(w)
def refs(w):return json.loads(wire(w)['content'][0]['text'])['evidence']
def make(cohort='B0',identity='composite_seen/DeliverStraw_s1',label='unit'):
    return open_session(cohort,identity,OUT/(label+'-'+str(len(list(OUT.iterdir())))))

def main():
    session=make();a=session.adapter;catalog=a.catalog
    check('340_B0_plus_4_B0R_metadata',len(catalog.entries)==344 and sum(c['cohort']=='B0' for c in catalog.entries.values())==340)
    check('five_materialized_cases',sum(c['materialized'] for c in catalog.entries.values())==5)
    check('cohort_case_keys_distinct',catalog.select('B0',a.case['identity'])['case_key']!=catalog.select('B0R',a.case['identity'])['case_key'])
    for cohort in ['B0','B0R']:
        check('cutting_formal_split_'+cohort,catalog.select(cohort,'composite_unseen/CuttingToolSelection_s4')['split']=='composite_unseen')
        rejected('wrong_cutting_alias_'+cohort,lambda:catalog.select(cohort,'composite_seen/CuttingToolSelection_s4'),'canonical_identity')
    rejected('unmaterialized_not_silently_guessed',lambda:catalog.read(catalog.select('B0','composite_unseen/CuttingToolSelection_s4'),'states.json'),'not_materialized')
    q=session.question('Test exact evidence boundary.','No model semantics.',alternatives=['Engineering only'])
    for operation,args in [('read_file',{'path':'PrivateEvaluation'}),('http',{'url':'http://127.0.0.1:8765'}),
        ('rldx_skill',{}),('reset',{}),('replay',{}),('shell',{'cmd':'dir'}),('model',{}),('finish',{})]:
        rejected('forbidden_tool_'+operation,lambda op=operation,ar=args:session.call(q,op,ar),'tool_not_allowed')
    for name in ['../states.json','../../PrivateEvaluation/anything.json','C:/PrivateEvaluation/anything.json','http://localhost:8765','states.json:stream']:
        rejected('unlisted_path_'+name,lambda n=name:catalog.read(a.case,n),'allowlist')
    rejected('tool_rejects_extra_path',lambda:session.call(q,'video_info',{'path':'PrivateEvaluation'}),'unexpected_tool_arguments')
    rejected('tool_rejects_cross_case_arg',lambda:session.call(q,'state',{'step':0,'section':'robot','case_key':'other'}),'unexpected_tool_arguments')
    rejected('unknown_question',lambda:session.call('Q999','video_info',{}),'unknown_question')
    rejected('no_gold_output',lambda:Journal(ROOT,ROOT/'PrivateEvaluation/unallowed'),'output_outside')
    rejected('no_raw_output',lambda:Journal(ROOT,ROOT/'Evidence/unallowed'),'output_outside')
    rejected('no_existing_run_overwrite',lambda:Journal(ROOT,OUT),'output_already_exists')
    for lo,hi,n in [(-1,2,3),(2,1,3),(0,9999,3),(0,float('nan'),3),(0,1,100),(1,1,2),(0,1,True)]:
        rejected('invalid_video_args_'+str((lo,hi,n)),lambda lo=lo,hi=hi,n=n:session.call(q,'video_frames',{'start_s':lo,'end_s':hi,'frames':n}))
    rejected('invalid_crop',lambda:session.call(q,'video_frames',{'start_s':0,'end_s':1,'frames':2,'crop':[0,0,999,999]}),'crop_out_of_bounds')
    rejected('missing_continuous_right_camera',lambda:session.call(q,'state_image',{'step':0,'camera':'right'}),'unavailable_camera')
    rejected('unknown_step',lambda:session.call(q,'state_image',{'step':9999,'camera':'agentview'}),'unknown_tool_step')
    info=refs(session.call(q,'video_info',{}))[0]
    check('video_metadata_offline',info['visibility']=='offline_privileged')
    frames=session.call(q,'video_frames',{'start_s':1.001,'end_s':1.251,'frames':6})
    fr=refs(frames)
    check('actual_pts_not_requested_timestamp',fr[0]['locator']['video_time_s']==1.0 and fr[-1]['locator']['video_time_s']==1.25)
    check('dense_consecutive_frames', [r['locator']['frame_index'] for r in fr]==[20,21,22,23,24,25])
    check('video_not_exact_tool_alignment',all(r['locator']['tool_step'] is None and r['locator']['wall_time_ms'] is None for r in fr))
    rawblocks=wire(frames)['content'][1:]
    check('actual_png_blocks_not_paths',all(b['type']=='image' and b['mimeType']=='image/png' for b in rawblocks))
    for block,ref in zip(rawblocks,fr):
        data=base64.b64decode(block['data']);im=Image.open(BytesIO(data));im.load()
        check('image_payload_verified_'+str(ref['locator']['frame_index']),im.size==(256,256) and hash_bytes(data)==ref['payload_sha256'])
    # Independent decoder: imageio reader at exact index, compare lossless decoded RGB to returned PNG.
    os.environ['IMAGEIO_FFMPEG_EXE']=shutil.which('ffmpeg')
    import imageio.v2 as imageio
    reader=imageio.get_reader(str(a._video()[0]),input_params=['-threads','1'])
    independent=reader.get_data(20);reader.close()
    image=Image.open(BytesIO(base64.b64decode(rawblocks[0]['data']))).convert('RGB')
    import numpy as np
    check('independent_video_decoder_pixel_equality',np.array_equal(np.asarray(image),independent))
    crop=wire(session.call(q,'video_frames',{'start_s':1,'end_s':1,'frames':1,'crop':[10,20,40,50]}))['content'][1]
    cropped=Image.open(BytesIO(base64.b64decode(crop['data']))).convert('RGB')
    check('real_crop_pixel_equality',np.array_equal(np.asarray(cropped),independent[20:70,10:50]))
    for section,visibility in [('robot','online_visible'),('tool_feedback','online_visible'),('task_progress','benchmark_feedback'),('success','benchmark_feedback')]:
        rr=refs(session.call(q,'state',{'step':0,'section':section}))[0]
        check('state_visibility_'+section,rr['visibility']==visibility and rr['locator']['video_time_s'] is None)
    rr=refs(session.call(q,'trace',{'start':0,'count':2,'section':'tools'}))
    check('mixed_raw_results_not_online_facts',all(r['visibility']=='offline_privileged' for r in rr if r['kind']=='raw_tool_result'))
    rejected('trace_request_bounded',lambda:session.call(q,'trace',{'start':0,'count':99999,'section':'tools'}))
    # Copy only raw evidence into fault fixture; change this copy, never source files or Gold.
    fixture=OUT/'raw_fixture';shutil.copytree(catalog.root,fixture)
    altered=Catalog(ROOT/'p1/configs/s1a/catalog.json',catalog.sha256,fixture)
    video=fixture/next(f['relative_path'] for f in a.case['files'] if f['name']=='episode.mp4')
    original=video.read_bytes();b=bytearray(original);b[100]^=1;video.write_bytes(b)
    rejected('same_size_wrong_video',lambda:altered.read(a.case,'episode.mp4'),'hash_or_size')
    video.write_bytes(original);video.unlink()
    rejected('missing_video_unknown',lambda:altered.read(a.case,'episode.mp4'),'registered_file_missing')
    # A malicious path in an engineer-supplied catalog is still bounded by raw_root.
    malicious=copy.deepcopy(a.case);malicious['files'][0]['relative_path']='../../PrivateEvaluation/forbidden.json'
    altered.entries[malicious['case_key']]=malicious
    rejected('catalog_path_traversal',lambda:altered.read(malicious,malicious['files'][0]['name']),'invalid_material_path')
    malicious['files'][0]['relative_path']='C:/PrivateEvaluation/forbidden.json'
    rejected('catalog_absolute_path',lambda:altered.read(malicious,malicious['files'][0]['name']),'invalid_material_path')
    rejected('wrong_catalog_hash',lambda:Catalog(ROOT/'p1/configs/s1a/catalog.json','0'*64,catalog.root),'catalog_hash')
    # Explicit empty progress and missing join preserve Unknown; no fabricated zero progress.
    old=a.state_map[0]['extras'].get('task_progress');a.state_map[0]['extras']['task_progress']={}
    payload=wire(session.call(q,'state',{'step':0,'section':'task_progress'}))
    check('empty_progress_unknown',json.loads(payload['content'][1]['text'])['status']=='Unknown')
    a.state_map[0]['extras']['task_progress']=old
    saved=a.joined.pop(0)
    rejected('unverified_historical_image_denied',lambda:session.call(q,'state_image',{'step':0,'camera':'wrist'}),'not_verified')
    a.joined[0]=saved
    common={'case_key':a.case['case_key'],'mode':'no_model_engineering'}
    rejected('stage_order',lambda:session.submit('L2',{**common,'stage':'L2'}),'stage_order')
    l1={**common,'stage':'L1','task_grounding':a.task_language,
        'segments':[{'start_s':1,'end_s':1.25,'description':'SYNTHETIC PROTOCOL TEST; not a semantic observation.',
          'evidence_refs':[r['evidence_id'] for r in fr],'uncertainty':'No model interpretation.'}],
        'coverage_gaps':['All semantics and other times unreviewed; synthetic contract test.']}
    bad=copy.deepcopy(l1);bad['case_key']='other';rejected('wrong_answer_case',lambda:session.submit('L1',bad),'answer_case')
    bad=copy.deepcopy(l1);bad['segments'][0]['evidence_refs']=['E-invented'];rejected('invented_evidence',lambda:session.submit('L1',bad),'not_actually_delivered')
    bad=copy.deepcopy(l1);bad['segments'][0]['start_s']=2;bad['segments'][0]['end_s']=3
    rejected('citation_wrong_time_window',lambda:session.submit('L1',bad),'outside_segment')
    other=make('B0R',label='other');oq=other.question('Different cohort test.','No model.')
    foreign=refs(other.call(oq,'state_image',{'step':0,'camera':'wrist'}))[0]['evidence_id']
    bad=copy.deepcopy(l1);bad['segments'][0]['evidence_refs']=[foreign]
    rejected('other_cohort_receipt',lambda:session.submit('L1',bad),'not_actually_delivered')
    session.submit('L1',l1)
    claim={'claim_id':'C1','statement':'SYNTHETIC contract text; no human fact asserted.','status':'Suspected',
      'evidence_refs':[fr[0]['evidence_id']],'counterevidence_refs':[],'alternatives':['Test alternative; not a diagnosis.'],
      'uncertainty':'No model interpretation.','source_basis':'visual'}
    l2={**common,'stage':'L2','findings':[claim],'first_observed_deviation':None,'limitations':'Synthetic only.'}
    benchmark=refs(session.call(q,'state',{'step':0,'section':'success'}))[0]['evidence_id']
    bad=copy.deepcopy(l2);bad['findings'][0]['evidence_refs']=[benchmark]
    rejected('benchmark_claimed_as_pure_vision',lambda:session.submit('L2',bad),'nonvisual')
    session.submit('L2',l2)
    hypothesis=copy.deepcopy(claim);hypothesis['claim_id']='H1'
    l3={**common,'stage':'L3','hypotheses':[{'claim':hypothesis,'falsifier':'Synthetic test falsifier.',
       'required_validation':'Future authorized evaluation.','intervention_candidate':'Text only; no execution.',
       'online_input_requirements':'Must validate online inputs.'}], 'causal_status':'Hypothesis_only','missing_evidence':['No causal test.']}
    bad=copy.deepcopy(l3);bad['causal_status']='Confirmed';rejected('causal_certainty_overclaim',lambda:session.submit('L3',bad),'causal_certainty')
    bad=copy.deepcopy(l3);bad['hypotheses'][0]['claim']['alternatives']=[];rejected('no_competing_explanation',lambda:session.submit('L3',bad),'requires_alternative')
    session.submit('L3',l3)
    l4={**common,'stage':'L4','claim_checks':[{'claim_id':c,'status':'insufficient','evidence_refs':[fr[0]['evidence_id']],
      'counterevidence_refs':[],'limitations':'SYNTHETIC: references checked, meaning not evaluated.'} for c in ['C1','H1']],
      'unresolved_questions':[q],'limitations':'No semantic acceptance.'}
    bad=copy.deepcopy(l4);bad['claim_checks']=[];rejected('missing_claim_checks',lambda:session.submit('L4',bad),'cover_all')
    bad=copy.deepcopy(l4);bad['unresolved_questions']=[];rejected('omitted_unresolved_question',lambda:session.submit('L4',bad),'question_omission')
    session.submit('L4',l4)
    report=json.loads((a.journal.output/'engineering_report.json').read_text(encoding='utf-8'))
    check('complete_chain_never_human_accepted',report['structural_contract_complete'] and not report['human_accepted'] and report['semantic_validation']=='not_performed')
    rejected('finished_session_not_dispatchable',lambda:session.call(q,'task',{}),'session_complete')
    # All 65 sparse states and 195 actual PNG payloads, against exact raw stream bytes.
    summaries=[]
    for case in catalog.entries.values():
        if not case['materialized']:continue
        s=make(case['cohort'],case['identity'],'pilot');qa=s.question('All original sparse image payloads.','Byte-level test only.')
        for step in s.adapter.state_map:
            for cam in ['agentview','wrist','navview']:
                returned=s.call(qa,'state_image',{'step':step,'camera':cam})
                rr=refs(returned)[0];data=base64.b64decode(wire(returned)['content'][1]['data'])
                raw,_=s.adapter.catalog.read(case,f'{cam}.png/{step:02d}.png')
                check('exact_png_'+case['cohort']+'_'+case['task']+'_'+str(step)+'_'+cam,data==raw and rr['locator']['historically_delivered'])
        summaries.append(exercise(s))
    check('65_strict_state_joins',sum(x['joined_states'] for x in summaries)==65)
    # Verify chain hash history after reopening JSONL from disk.
    previous='0'*64
    for line in (a.journal.output/'access_and_chain.jsonl').read_text(encoding='utf-8').splitlines():
        event=json.loads(line);h=event.pop('event_sha256');assert event['previous_sha256']==previous and digest_obj(event)==h;previous=h
    check('persisted_audit_hash_chain',True)
    check('zero_network_operations',not NETWORK)
    check('no_gold_or_reports_opened',not any('PrivateEvaluation' in p.split('/') or p.startswith('Reports/') for p in OPENED))
    check('only_media_decoder_subprocesses',all(Path(x).stem.lower() in ['ffmpeg','ffprobe'] or Path(x).name.startswith('ffmpeg-win-') for x in SPAWNS))
    recovery=make(label='decoder-recovery');rq=recovery.question('Decoder recovery test.','Injected decoder failure.')
    with patch('s1_diagnostics.evidence.subprocess.run',return_value=subprocess.CompletedProcess(['ffprobe'],1,b'',b'injected')):
        rejected('decoder_failure_explicit',lambda:recovery.call(rq,'video_info',{}),'ffprobe_failed')
    check('decoder_retry_reuses_verified_snapshot',bool(refs(recovery.call(rq,'video_info',{}))))
    snapshot=recovery.adapter._video()[0];data=bytearray(snapshot.read_bytes());data[100]^=1;snapshot.write_bytes(data)
    rejected('corrupt_derived_snapshot_rejected',lambda:recovery.call(rq,'video_frames',{'start_s':0,'end_s':1,'frames':2}),'snapshot_hash')
    # Drive the same chain exclusively through the provider-neutral binding.
    routed=make(label='provider-protocol');binding=P1ToolBinding(routed)
    denied=binding.call({'action':'read_file','parameters':{'path':'PrivateEvaluation'}})
    check('provider_binding_rejects_gold_read',denied.get('isError') is True)
    check('provider_binding_context_has_no_case_answers','stages' not in json.loads(binding.call({'action':'context','parameters':{}})['content'][0]['text']))
    rq=routed.question('Synthetic provider protocol.','No actual model interpretation.')
    routed.call(rq,'video_frames',{'start_s':0,'end_s':1,'frames':2})
    common={'case_key':routed.adapter.case['case_key'],'mode':'no_model_engineering'}
    answers=[
        {**common,'stage':'L1','task_grounding':routed.adapter.task_language,'segments':[],'coverage_gaps':['Synthetic provider fixture; no semantic caption.']},
        {**common,'stage':'L2','findings':[],'first_observed_deviation':None,'limitations':'No model.'},
        {**common,'stage':'L3','hypotheses':[],'causal_status':'Unknown','missing_evidence':['No model.']},
        {**common,'stage':'L4','claim_checks':[],'unresolved_questions':[rq],'limitations':'No model.'}]
    iterator=iter(answers)
    def provider(response):
        answer=next(iterator)
        return {'action':'stage_submit','parameters':{'stage':answer['stage'],'answer':answer}}
    run_provider_protocol(binding,provider)
    check('single_provider_protocol_drives_L1_through_L4',routed.stage=='complete')
    waiting=make(label='provider-limits');wb=P1ToolBinding(waiting)
    rejected('provider_loop_bounded',lambda:run_provider_protocol(wb,lambda response:{'action':'context','parameters':{}},max_turns=2),'turn_limit')
    mutable={'values':[]};event=waiting.journal.record('mutable_payload_test',payload=mutable);mutable['values'].append('later')
    check('journal_in_memory_snapshot_immutable',event['payload']['values']==[])
    failed=make(label='journal-write-failure');fq=failed.question('Delivery commit fault.','Injected log write error.')
    with patch.object(failed.journal,'record',side_effect=OSError('injected disk write failure')):
        try:failed.call(fq,'state_image',{'step':0,'camera':'agentview'})
        except OSError:pass
        else:raise AssertionError('log failure unexpectedly succeeded')
    check('unlogged_payload_cannot_be_cited',not failed.adapter.delivered)
    check('final_no_gold_or_reports_opened',not any('PrivateEvaluation' in p.split('/') or p.startswith('Reports/') for p in OPENED))
    check('final_zero_network_operations',not NETWORK)
    return summaries

if __name__=='__main__':
    complete=False;summary=[]
    try:summary=main();complete=True
    finally:
        result={'completed':complete,'passed':complete and all(c['passed'] for c in CHECKS),'checks':CHECKS,
                'pilot_summaries':summary,'workspace_files_opened':sorted(OPENED),'network_operations':NETWORK,
                'subprocess_executables':sorted(set(SPAWNS)),'model_calls':0,'gold_read':False,
                'code_hashes':{p.name:hash_bytes(p.read_bytes()) for p in Path(__file__).parent.iterdir() if p.is_file()}}
        write_new(OUT/'VALIDATION.json',(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
        print(json.dumps({'output':str(OUT),'checks':len(CHECKS),'passed':result['passed']}))
