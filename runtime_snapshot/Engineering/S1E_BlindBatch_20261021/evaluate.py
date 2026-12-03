"""Offline alignment and arithmetic on explicit HUMAN ratings. No model judge or Gold discovery."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[2]
REPORT=ROOT/'Reports/S1E_BlindBatch_20261021'
MANIFEST=REPORT/'S1E_BLIND_RUN_MANIFEST.json'
COUNTS=['key_correct','key_total','all_correct','all_partial','all_total','unsupported','affirmative_claims','unverified_claims',
        'uncertain_preserved','uncertain_total','over_refusal','judgeable_total']
NOTES=['observable_facts','event_order_and_time','object_identity_relations','task_phase_progress','task_intent_inferences',
       'physical_mechanism_explanations','unsupported_claims_notes','evidence_sufficiency','uncertainty_notes']
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def need(ok,message):
    if not ok:raise ValueError(message)
def rows():
    m=read(MANIFEST);need(sha(MANIFEST)==read(MANIFEST.with_suffix('.lock.json'))['sha256'],'manifest_changed')
    return m
def template(out):
    m=rows();cases={c['candidate_id']:c for c in m['cases']}
    # Codes mechanically assigned before results; key remains engineering-only when scoring.
    jobs=sorted(m['jobs'],key=lambda j:hashlib.sha256(('S1E-assessment|'+j['job_id']).encode()).hexdigest())
    result=[]
    for i,j in enumerate(jobs,1):
        c=cases[j['candidate_id']]
        result.append({'assessment_id':f'R{i:03d}','job_id':j['job_id'],'candidate_id':c['candidate_id'],'case_key':c['case_key'],
            'task':c['task'],'split':c['split'],'development_group':c['development_group'],'variant':j['variant'],
            'rating_status':'NOT_RATED','rater':'','gold_sha256':'','result_lock_sha256':'',
            **{k:None for k in COUNTS},**{k:'' for k in NOTES}})
    put(out,{'schema':'s1e-human-ratings-v1','manifest_sha256':sha(MANIFEST),'ratings':result,
        'note':'Blank human assessment interface, not Gold or model ratings. Do not show job_id/variant key to scorer.'})

def align(runroot,goldindex,out):
    need(out.resolve().is_relative_to(ROOT/'PrivateEvaluation'),'Gold_alignment_output_must_be_private')
    need(not out.exists(),'alignment_output_exists')
    m=rows();statuses={};locks={}
    # Finish reading/verifying immutable model artifacts BEFORE reading any Gold index.
    for j in m['jobs']:
        p=runroot/j['job_id'];lockpath=p/'RESULT_LOCK.json'
        if not lockpath.exists():statuses[j['job_id']]='NOT_LOCKED';continue
        from batch import verify_result
        status=verify_result(p,m,fixture=False)
        statuses[j['job_id']]=status['status'];locks[j['job_id']]=sha(lockpath)
    need(bool(locks),'no_locked_model_results; Gold not read')
    gold=read(goldindex);need(gold.get('human_confirmed') is True,'Gold_index_not_human_confirmed')
    bykey={x['case_key']:x for x in gold['cases']};need(len(bykey)==len(gold['cases']),'duplicate_Gold_case')
    aligned=[]
    for c in m['cases']:
        g=bykey.get(c['case_key'])
        if g:
            need(g['video_sha256']==c['video_sha256'],'Gold_video_identity_mismatch')
            gp=(goldindex.parent/g['path']).resolve()
            need(gp.is_relative_to(ROOT/'PrivateEvaluation') or gp.is_relative_to(ROOT/'Reports/G0_Pilot_Gold_v1_Frozen_20261020'),'Gold_source_outside_explicit_evaluation_roots')
            need(g.get('human_confirmed') is True and sha(gp)==g['sha256'],'Gold_version_unconfirmed_or_changed')
        aligned.append({'candidate_id':c['candidate_id'],'case_key':c['case_key'],'gold_reference':g,
            'results':{v:{'status':statuses[c['candidate_id']+'__'+v],'lock_sha256':locks.get(c['candidate_id']+'__'+v),
                'raw_output':str(runroot/(c['candidate_id']+'__'+v)/'L1_ASTRA_RAW_OUTPUT.md')} for v in ['A','B','D']}})
    put(out,{'manifest_sha256':sha(MANIFEST),'gold_index_sha256':sha(goldindex),'cases':aligned,
        'rule':'Read-only comparison. Never ask model to regenerate, edit, or match Gold.'})

def macro(items,metric):
    tasks=defaultdict(list)
    for r in items:
        if r[metric] is not None:tasks[r['task']].append(r[metric])
    return {'value':statistics.mean(statistics.mean(v) for v in tasks.values()) if tasks else None,
            'tasks':len(tasks),'cases':sum(len(v) for v in tasks.values())}
def summarize(ratings_path,out):
    data=read(ratings_path);m=rows();need(data['manifest_sha256']==sha(MANIFEST),'ratings_manifest_mismatch')
    expected={j['job_id']:j for j in m['jobs']};cases={c['candidate_id']:c for c in m['cases']}
    need(len(data['ratings'])==72 and {r['job_id'] for r in data['ratings']}==set(expected),'ratings_must_retain_72_rows')
    scored=[]
    for raw in data['ratings']:
        j=expected[raw['job_id']];c=cases[j['candidate_id']]
        for k in ['candidate_id','case_key','task','split','development_group']:need(raw[k]==c[k],'rating_identity:'+k)
        need(raw['variant']==j['variant'],'rating_variant')
        if raw['rating_status']=='NOT_RATED':continue
        need(raw['rating_status']=='HUMAN_REVIEWED' and raw['rater'].strip() and raw['gold_sha256'] and raw['result_lock_sha256'],'human_rating_provenance_required')
        for k in COUNTS:need(raw[k] is None or (type(raw[k]) is int and raw[k]>=0),'invalid_count:'+k)
        r=dict(raw)
        for n,d in [('key_correct','key_total'),('all_correct','all_total'),('unsupported','affirmative_claims'),('unverified_claims','affirmative_claims'),('uncertain_preserved','uncertain_total'),('over_refusal','judgeable_total')]:
            need(r[n] is None or (r[d] is not None and r[n]<=r[d]),'count_exceeds_denominator')
        for total,parts in [('all_total',['all_correct','all_partial']),('affirmative_claims',['unsupported','unverified_claims'])]:
            if all(r[k] is not None for k in [total]+parts):need(sum(r[k] for k in parts)<=r[total],'overlapping_counts')
        ratio=lambda n,d:r[n]/r[d] if r[n] is not None and r[d] else None
        r['KCR']=ratio('key_correct','key_total');r['UAR_lower']=ratio('unsupported','affirmative_claims')
        r['UAR_upper']=(r['unsupported']+r['unverified_claims'])/r['affirmative_claims'] if r['unsupported'] is not None and r['unverified_claims'] is not None and r['affirmative_claims'] else None
        r['all_coverage']=ratio('all_correct','all_total');scored.append(r)
    groups={}
    for group in ['All24','Pilot5','New19']:
        for split in ['all','atomic','composite_seen','composite_unseen']:
            planned=[c for c in m['cases'] if (group=='All24' or c['development_group']==group) and (split=='all' or c['split']==split)]
            ids={c['candidate_id'] for c in planned};section={}
            for v in ['A','B','D']:
                rs=[r for r in scored if r['candidate_id'] in ids and r['variant']==v]
                section[v]={'planned_cases':len(ids),'human_rated_cases':len(rs),**{metric:macro(rs,metric) for metric in ['KCR','UAR_lower','UAR_upper','all_coverage']}}
                # All-planned KCR sensitivity; unknown/unrated cells remain explicit [0,1].
                actual={r['candidate_id']:r for r in rs};bounds=[]
                for c in planned:
                    val=actual.get(c['candidate_id'],{}).get('KCR')
                    bounds.append({'task':c['task'],'lo':val if val is not None else 0,'hi':val if val is not None else 1})
                section[v]['KCR_all_planned_bounds']={'lower':macro(bounds,'lo'),'upper':macro(bounds,'hi')}
            for v in ['B','D']:
                a={r['candidate_id']:r for r in scored if r['candidate_id'] in ids and r['variant']=='A'}
                b={r['candidate_id']:r for r in scored if r['candidate_id'] in ids and r['variant']==v}
                diffs=[]
                for cid in a.keys()&b.keys():
                    if a[cid]['KCR'] is not None and b[cid]['KCR'] is not None:diffs.append({'task':a[cid]['task'],'delta':b[cid]['KCR']-a[cid]['KCR']})
                section[v+'-A_paired_KCR']=macro(diffs,'delta')
            groups[group+'/'+split]=section
    put(out,{'schema':'s1e-human-summary-v1','ratings_sha256':sha(ratings_path),'human_rated_rows':len(scored),'groups':groups,
        'notes':['NA for zero/missing denominators; no automatic scores','Task macro: average episodes inside each Task before Tasks',
                 'Pilot5 separate from New19; All24 auxiliary development-set summary','Missing quality is not a completed diagnosis; compare execution status separately',
                 'Paired quality uses shared human-rated cells only; all-planned bounds retain missing cells']})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['template','align','summarize']);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--run-root',type=Path);p.add_argument('--gold-index',type=Path);p.add_argument('--ratings',type=Path);a=p.parse_args()
    if a.command=='template':template(a.out)
    elif a.command=='align':align(a.run_root,a.gold_index,a.out)
    else:summarize(a.ratings,a.out)
