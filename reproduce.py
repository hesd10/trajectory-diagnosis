#!/usr/bin/env python3
"""Reproduce the paper's numerical results offline with Python 3.9+.
No model, robot, network access, or third-party Python dependency is used.
"""
from pathlib import Path
from collections import defaultdict, Counter
import argparse, csv, json, math, statistics

def read_csv(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def main():
    root=Path(__file__).resolve().parent
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=root/'results')
    args=parser.parse_args()
    p=root/'data/formal' if (root/'data/formal').exists() else root/'quant193'
    h=root/'data/human48' if (root/'data/human48').exists() else root/'quant48'
    events=read_csv(p/'all_events.csv')
    expected=read_csv(p/'all_three_main_and_strata.csv')
    claims=json.loads((p/'all_three_critical_errors.json').read_text(encoding='utf-8'))
    meta={r['case_id']:{k:r[k] for k in ['group','task','stratum']} for r in events}
    assert len(events)==6200 and len(meta)==193 and len({r['task'] for r in meta.values()})==44
    assert len({(r['case_id'],r['event_id'],r['method']) for r in events})==6200
    output=[]
    for ex in expected:
        ids={c for c,m in meta.items() if (ex['group']=='ALL' or m['group']==ex['group']) and (ex['stratum']=='ALL' or m['stratum']==ex['stratum'])}
        r={k:ex[k] for k in ['group','stratum','method']}
        assert len(ids)==int(ex['completed_executions'])
        for dim in ['MAIN','LOCAL']:
            valid=[x for x in events if x['case_id'] in ids and x['method']==ex['method'] and x['dimension']==dim and x['common_assessable'].lower()=='true']
            pc=defaultdict(list)
            for x in valid: pc[x['case_id']].append(x['status']=='FULL')
            pt=defaultdict(list)
            for c,v in pc.items(): pt[meta[c]['task']].append(statistics.mean(v))
            score=statistics.mean(statistics.mean(v) for v in pt.values())
            full=sum(x['status']=='FULL' for x in valid)
            assert len(valid)==int(ex[dim+'_denominator']) and full==int(ex[dim+'_FULL'])
            assert len(pc)==int(ex[dim+'_applicable_execution']) and len(pt)==int(ex[dim+'_applicable_Task'])
            assert math.isclose(score,float(ex[dim+'_Task_equal']),abs_tol=1e-12)
            r[dim]={'task_equal_percent':100*score,'FULL':full,'events':len(valid),'executions':len(pc),'tasks':len(pt)}
        for kind in ['CONTRADICTED','UNSUPPORTED_DEFINITE','UNRESOLVED']:
            count=len({x['case_id'] for x in claims if x['case_id'] in ids and x['method']==ex['method'] and x['kind']==kind})
            assert count==int(ex[kind+'_executions'])
            r[kind+'_executions']=count
        output.append(r)
    by_task=defaultdict(list)
    pc=defaultdict(list)
    for r in events:
        if r['dimension'] in ['MAIN','LOCAL'] and r['common_assessable'].lower()=='true':
            pc[r['task'],r['method'],r['dimension'],r['case_id']].append(r['status']=='FULL')
    for (task,method,dim,c),v in pc.items():by_task[task,method,dim].append(statistics.mean(v))
    task_values={k:statistics.mean(v) for k,v in by_task.items()}
    frozen_tasks=read_csv(p/'all_three_tasks.csv')
    for r in frozen_tasks:assert math.isclose(task_values[r['task'],r['method'],r['dimension']],float(r['coverage']),abs_tol=1e-12)
    tasks=sorted({m['task'] for m in meta.values()})
    wtl={}
    for d in ['MAIN','LOCAL']:
        ds=[task_values[t,'v21_fixed_post',d]-task_values[t,'direct',d] for t in tasks]
        wtl[d]={'win':sum(x>1e-12 for x in ds),'tie':sum(abs(x)<=1e-12 for x in ds),'loss':sum(x< -1e-12 for x in ds)}
    assert wtl=={'MAIN':{'win':21,'tie':20,'loss':3},'LOCAL':{'win':27,'tie':14,'loss':3}}
    lookup={(r['group'],r['stratum'],r['method']):r for r in output}
    diffs=[]
    for group in ['ALL','ID','OOD']:
        for base in ['direct','reflect','v1_fixed_post','v21_fixed_pre']:
            diffs.append({'group':group,'comparison':'v21_fixed_post - '+base,**{d:lookup[group,'ALL','v21_fixed_post'][d]['task_equal_percent']-lookup[group,'ALL',base][d]['task_equal_percent'] for d in ['MAIN','LOCAL']}})
    by={(r['case_id'],r['event_id'],r['method']):r for r in events}
    changes=[]
    for r in events:
        if r['method']=='v21_fixed_pre':
            post=by[r['case_id'],r['event_id'],'v21_fixed_post']
            if r['status']!=post['status']:changes.append({k:r[k] for k in ['case_id','event_id','dimension']}|{'before':r['status'],'after':post['status']})
    assert len(changes)==4 and all(r['dimension']=='LOCAL' and r['after']=='FULL' for r in changes)
    ledger=json.loads((p/'cost_records.json').read_text(encoding='utf-8'))
    assert len({r['session_id'] for r in ledger['sessions']})==len(ledger['sessions'])
    assert sum(r['total_tokens'] for r in ledger['sessions'])==ledger['known_total_tokens']==2055018551
    cost=defaultdict(lambda:dict(total_tokens=0,cached_input_tokens=0,sessions=0))
    for r in ledger['sessions']:
        g=cost[r['method_or_stage']];g['sessions']+=1
        for key in ['total_tokens','cached_input_tokens']:g[key]+=r[key]
    for g in cost.values():
        g['mean_total_per_trajectory']=g['total_tokens']/193
        g['mean_cached_per_trajectory']=g['cached_input_tokens']/193
    human=[];case_scores=read_csv(h/'case_scores.csv');human_expected=read_csv(h/'expected_main_coverage.csv')
    for ex in human_expected:
        dim='M' if ex['reference']=='AUTHOR' else 'MAIN'
        rows=[r for r in case_scores if r['reference']==ex['reference'] and r['method']==ex['method'] and r['dimension']==dim and int(r['assessable'])>0]
        assert len({r['case_id'] for r in rows})==48
        pt=defaultdict(list)
        for r in rows:pt[r['task']].append(int(r['FULL'])/int(r['assessable']))
        value=statistics.mean(statistics.mean(v) for v in pt.values())
        assert math.isclose(value,float(ex['task_equal_full_rate']),abs_tol=1e-12)
        human.append({'reference':ex['reference'],'method':ex['method'],'task_equal_percent':100*value})
    result={'formal_aggregates':output,'paired_differences_pp':diffs,'per_task_values_checked':len(frozen_tasks),'ours_vs_direct_task_win_tie_loss':wtl,'L4_coverage_changes':changes,'recorded_costs':dict(cost),'missing_cost_receipts':ledger['missing_receipt_count'],'earlier_human_reference_comparison':human}
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'reproduced_results.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    lines=['# Reproduced results','','All 60 aggregate rows and 440 per-task values match the released records.','','| Method | MAIN (%) | LOCAL (%) | Factual-error cases | Unsupported-claim cases |','|---|---:|---:|---:|---:|']
    for m in ['direct','reflect','v1_fixed_post','v21_fixed_pre','v21_fixed_post']:
        r=lookup['ALL','ALL',m];lines.append(f"| {m} | {r['MAIN']['task_equal_percent']:.2f} | {r['LOCAL']['task_equal_percent']:.2f} | {r['CONTRADICTED_executions']}/193 | {r['UNSUPPORTED_DEFINITE_executions']}/193 |")
    (args.output/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines));print(f'\nResults: {args.output.resolve()}')
if __name__=='__main__':main()
