"""Offline post-lock summaries, no model interface or dispatch."""
import csv,json,pathlib,collections,argparse,statistics
from run_v2 import H,ROOT,RUN,read,put,sha,verify_lock,generation_path
from settings import members
from score_v2 import verify_mapping
def csvout(p,rows):
    assert not p.exists()
    if not rows:rows=[{'status':'NONE'}]
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def cost():
    receipts={};origins={};ids={};phases=collections.defaultdict(set);elapsed=collections.defaultdict(float);elapsed_missing=[]
    for p in sorted(RUN.glob('*/*/attempt_*/USAGE.json'),key=lambda p:p.stat().st_mtime):
        phase=p.relative_to(RUN).parts[0];out=p.parent
        for tid,v in read(p).get('threads',{}).items():
            if tid not in receipts or v['total']['totalTokens']>=receipts[tid]['total']['totalTokens']:
                receipts[tid]=v;origins[tid]=str(p.relative_to(ROOT))
            phases[phase].add(tid)
        st=out/'thread_start.json';ident=out/'SESSION_IDENTITY.json'
        if st.exists():ids[read(st)['thread']['id']]=str(out.relative_to(ROOT))
        if ident.exists():ids[read(ident)['thread']]=str(out.relative_to(ROOT))
        ex=out/'EXECUTION.json'
        outcome=out/'OUTCOME.json'
        value=read(ex).get('elapsed_s') if ex.exists() else None
        if value is None and outcome.exists():value=read(outcome).get('elapsed_s')
        if value is not None:elapsed[phase]+=value
        else:elapsed_missing.append(str(out.relative_to(ROOT)))
    return {'known_total_tokens':sum(v['total']['totalTokens'] for v in receipts.values()),
      'known_input_tokens':sum(v['total']['inputTokens'] for v in receipts.values()),
      'cached_input_included':sum(v['total'].get('cachedInputTokens',0) for v in receipts.values()),
      'known_output_tokens':sum(v['total']['outputTokens'] for v in receipts.values()),
      'reasoning_output_included':sum(v['total'].get('reasoningOutputTokens',0) for v in receipts.values()),
      'unknown_usage_threads':{t:p for t,p in ids.items() if t not in receipts},'known_threads':len(receipts),
      'phase_known_tokens':{p:sum(receipts[t]['total']['totalTokens'] for t in ts) for p,ts in phases.items()},
      'stage_execution_elapsed_s':dict(elapsed),'elapsed_missing_attempts':elapsed_missing,'elapsed_meaning':'wall time inside each execution, including provider waits/tools; not pure compute','receipt_sources':origins,'historical_generation_cost':'reused, excluded from new cost',
      'engineering_coordinator_usage':'not metered by experimental receipts; excluded and unknown','token_is_not_currency':True}
def main(group):
    required=members(group);marker=read(H/('ANONYMOUS_COMPLETE_'+group+'.json'))
    assert set(marker['locks'])==set(required)
    entries={e['case_id']:e for e in read(H/'DEVELOPMENT_MANIFEST.json')['cases']}
    out=H/('summary_'+group);out.mkdir(exist_ok=False);rows=[];errors=[];revisions=[];oldchanges=[];casevals=[]
    for c in required:
        e=entries[c];p=H/'scores'/f'{c}.json';sl=read(p.with_suffix('.lock.json'))
        assert sha(p.with_suffix('.lock.json'))==marker['locks'][c] and sha(p)==sl['sha256']
        source=RUN/'score'/c/'attempt_01';assert verify_lock(source)['status']=='COMPLETE' and sha(source/'RAW_REVIEW.md')==sl['raw_sha256']
        d=read(p);mp=verify_mapping(c)['labels'];ref=read(ROOT/e['sources']['reference']);ev={x['event_id']:x for x in ref['events']}
        pending={r['event_id'] for r in d['scores'] if r['status']=='UNRESOLVED'}
        # Unresolved score for a confirmed item stays visible; no method-specific denominator.
        for r in d['scores']:
            item=ev[r['event_id']];rows.append({'case':c,'task':e['identity']['task'],'split':e['identity']['split'],'method':mp[r['label']],
              'comparison_version':e['comparison_role'],'event_id':r['event_id'],'dimension':item['dimension'],'reference_state':item['assessability'],
              'common_assessable':item['assessability']=='CONFIRMED' and r['event_id'] not in pending,'status':r['status'],
              'reason':r['reason'],'excerpt':r['report_excerpt'],'locations':json.dumps(r['report_locations'],ensure_ascii=False),'protocol_issues':json.dumps(d['protocol_issues'],ensure_ascii=False)})
        errors.extend({'case':c,'method':mp[x['label']],**x} for x in d['critical_errors'])
        revisions.extend({'case':c,'method':mp[x['before_label']],**x} for x in d['revisions'])
        if group=='pilot':
            parent=ROOT/'Reports/RoboCasa_DiagnosticV2_Dev8_20261117';prev=read(parent/'scores'/f'{c}.json');pm=read(parent/'private'/f'{c}_mapping.json')['labels'];convert={'new_active':'old_active','direct':'direct','reflect':'reflect'}
        else:
            prev=read(ROOT/e['sources']['score']);pm=read(ROOT/e['sources']['mapping'])['labels'];convert={'active_post':'old_active','direct':'direct','reflect':'reflect'}
        plook={(convert[pm[r['label']]],r['event_id']):r for r in prev['scores'] if pm[r['label']] in convert}
        for r in d['scores']:
            key=(mp[r['label']],r['event_id'])
            if key in plook:
                pr=plook[key];oldchanges.append({'case':c,'method':key[0],'event':key[1],'historical_status':pr['status'],'current_status':r['status'],'changed':pr['status']!=r['status'],'old_reason':pr['reason'],'current_reason':r['reason']})
    methods=['direct','reflect','old_active','new_active'];summary=[];pairs=[];diffs=[]
    for c in required:
        for m in methods:
            for dim in ['MAIN','LOCAL']:
                rs=[r for r in rows if r['case']==c and r['method']==m and r['dimension']==dim and r['common_assessable']];counts=collections.Counter(r['status'] for r in rs)
                casevals.append({'case':c,'task':entries[c]['identity']['task'],'split':entries[c]['identity']['split'],'method':m,'dimension':dim,'FULL':counts['FULL'],'PARTIAL':counts['PARTIAL'],'MISSING':counts['MISSING'],'ERROR':counts['ERROR'],'denominator':len(rs),'full_fraction':counts['FULL']/len(rs) if rs else None})
    subsets={'ALL':set(required)}
    for s in sorted({entries[c]['identity']['split'] for c in required}):subsets[s]={c for c in required if entries[c]['identity']['split']==s}
    if group=='development24':
        for n,g in enumerate(read(H/'DEVELOPMENT_MANIFEST.json')['groups'],1):subsets['HALF_'+str(n)]={r['case_id'] for r in g}
    for subset,ids in subsets.items():
        for dim in ['MAIN','LOCAL']:
            vals={}
            for m in methods:
                rs=[r for r in casevals if r['case'] in ids and r['method']==m and r['dimension']==dim and r['denominator']];tv=collections.defaultdict(list)
                for r in rs:tv[r['task']].append(r['full_fraction'])
                vals[m]={t:statistics.mean(v) for t,v in tv.items()}
                summary.append({'subset':subset,'method':m,'dimension':dim,'executions':len(rs),'tasks':len(tv),'FULL':sum(r['FULL'] for r in rs),'PARTIAL':sum(r['PARTIAL'] for r in rs),'MISSING':sum(r['MISSING'] for r in rs),'ERROR':sum(r['ERROR'] for r in rs),'denominator':sum(r['denominator'] for r in rs),'task_equal_FULL_percent':100*statistics.mean(vals[m].values()) if tv else None,'fact_error_cases':len({r['case'] for r in errors if r['case'] in ids and r['method']==m and r['kind']=='CONTRADICTED'}),'unsupported_cases':len({r['case'] for r in errors if r['case'] in ids and r['method']==m and r['kind']=='UNSUPPORTED_DEFINITE'}),'unresolved_error_cases':len({r['case'] for r in errors if r['case'] in ids and r['method']==m and r['kind']=='UNRESOLVED'})})
            for m in methods[:-1]:
                ts=sorted(vals[m].keys()&vals['new_active'].keys());pairs.append({'subset':subset,'dimension':dim,'comparison':'new_active - '+m,'tasks':len(ts),'difference_pp':100*statistics.mean(vals['new_active'][t]-vals[m][t] for t in ts) if ts else None})
                if subset=='ALL':diffs.extend({'task':t,'dimension':dim,'comparison':'new_active - '+m,'difference_pp':100*(vals['new_active'][t]-vals[m][t])} for t in ts)
    csvout(out/'EVENT_SCORES.csv',rows);csvout(out/'CASE_METRICS.csv',casevals);csvout(out/'MAIN_TABLE.csv',summary);csvout(out/'PAIRED_DIFFERENCES.csv',pairs);csvout(out/'TASK_DIFFERENCES.csv',diffs);csvout(out/'HISTORICAL_REVIEW_DIFFERENCES.csv',oldchanges)
    put(out/'CRITICAL_ERRORS.json',errors);put(out/'REVISIONS.json',revisions);put(out/'COST.json',cost())
    print(json.dumps({'group':group,'table':[r for r in summary if r['subset']=='ALL'],'cost':cost()['known_total_tokens']},ensure_ascii=False))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--group',required=True,choices=['pilot','development24']);main(ap.parse_args().group)
