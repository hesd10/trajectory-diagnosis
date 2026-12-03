"""S1-A entry: run only deterministic evidence checks and synthetic chain fixtures."""
import argparse
import json
from pathlib import Path
from datetime import datetime,timezone
from .core import Catalog,Journal,write_new
from .evidence import EvidenceAdapter
from .chain import DiagnosticSession

ROOT=Path(__file__).resolve().parents[3]

def open_session(cohort,identity,output,workspace=ROOT,raw_root=None):
    configs=workspace/'p1/configs/s1a'
    lock=json.loads((configs/'catalog.lock.json').read_text(encoding='utf-8'))
    catalog=Catalog(configs/'catalog.json',lock['sha256'],raw_root or workspace/'Evidence/G0_Pilot_20261020')
    case=catalog.select(cohort,identity)
    journal=Journal(workspace,output)
    return DiagnosticSession(EvidenceAdapter(catalog,case,journal))

def exercise(session):
    """Exercise real tools; all stage text explicitly synthetic, never a Gold answer."""
    q=session.question('Engineering fixture: exercise raw evidence transport and time domains.',
                       'No diagnostic model has run; semantic observations are unavailable.',alternatives=['No model interpretation performed.'])
    for operation,args in [('task',{}),('video_info',{}),('joins',{})]:session.call(q,operation,args)
    duration=session.adapter.case['duration_s']
    session.call(q,'video_frames',{'start_s':0,'end_s':duration,'frames':8})
    session.call(q,'video_frames',{'start_s':duration/2,'end_s':duration/2+.5,'frames':6})
    session.call(q,'video_frames',{'start_s':duration/2,'end_s':duration/2,'frames':1,'crop':[32,32,128,128]})
    for camera in ['agentview','wrist','navview']:session.call(q,'state_image',{'step':0,'camera':camera})
    for section in ['robot','tool_feedback','task_progress','success']:session.call(q,'state',{'step':0,'section':section})
    session.call(q,'trace',{'start':0,'count':2,'section':'tools'})
    if session.adapter.messages:session.call(q,'trace',{'start':0,'count':2,'section':'robot_messages'})
    session.revise(q,'No tool transport checked.','Serialized PNG and raw records delivered; semantic meaning not evaluated.','unknown','No model or human semantic review in S1-A.')
    common={'case_key':session.adapter.case['case_key'],'mode':'no_model_engineering'}
    fixtures={
      'L1':{**common,'stage':'L1','task_grounding':session.adapter.task_language,'segments':[],
            'coverage_gaps':['SYNTHETIC ENGINEERING FIXTURE: no semantic caption generated; full trajectory meaning unreviewed.']},
      'L2':{**common,'stage':'L2','findings':[],'first_observed_deviation':None,
            'limitations':'SYNTHETIC ENGINEERING FIXTURE: no deviation inferred.'},
      'L3':{**common,'stage':'L3','hypotheses':[],'causal_status':'Unknown','missing_evidence':['No model diagnosis in S1-A.']},
      'L4':{**common,'stage':'L4','claim_checks':[],'unresolved_questions':[k for k,v in session.questions.items() if v['status']!='resolved'],
            'limitations':'SYNTHETIC ENGINEERING FIXTURE: byte transport and schema only; not semantic acceptance.'}}
    for stage,answer in fixtures.items():session.submit(stage,answer)
    return {'case_key':session.adapter.case['case_key'],'identity':session.adapter.case['identity'],
      'cohort':session.adapter.case['cohort'],'joined_states':len(session.adapter.joined),'state_count':len(session.adapter.states),
      'calls':len(session.adapter.calls),'delivered_evidence':len(session.adapter.delivered),
      'image_blocks':sum(e.get('actual_image_blocks',0) for e in session.journal.events),
      'output':str(session.journal.output),'human_accepted':False,'model_calls':0}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot-selfcheck',action='store_true',required=True)
    args=parser.parse_args()
    name='s1a-pilot-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=ROOT/'p1/runs'/name
    lock=json.loads((ROOT/'p1/configs/s1a/catalog.lock.json').read_text())
    catalog=Catalog(ROOT/'p1/configs/s1a/catalog.json',lock['sha256'],ROOT/'Evidence/G0_Pilot_20261020')
    rows=[]
    for case in catalog.entries.values():
        if not case['materialized']:continue
        session=open_session(case['cohort'],case['identity'],out/(case['cohort']+'_'+case['task']+'_s'+str(case['seed'])))
        rows.append(exercise(session))
    write_new(out/'SUMMARY.json',(json.dumps({'mode':'no_model_engineering','cases':rows,'model_calls':0,'semantic_validation':'not_performed'},ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps({'output':str(out),'cases':rows},ensure_ascii=False))

if __name__=='__main__':main()
