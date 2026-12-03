"""Offline lock-bound summary. No new semantic judgment, model, or next experiment."""
import collections,statistics,json,pathlib,datetime
from run_v2 import H,ROOT,RUN,CASES,read,put,sha,verify_lock,generation_path,verify_generation_binding
from settings import SOURCE_CASES
from score_v2 import verify_mapping,validate
from report_v22 import csvout,cost
METHODS=['old_active','new_fixed','new_active']
NAMES={'old_active':'V2.1','new_fixed':'F：已有证据复查','new_active':'A：主动补查'}

def main():
 marker=read(H/'ANONYMOUS_COMPLETE_pilot.json');assert set(marker['locks'])==set(CASES)
 entries={e['case_id']:e for e in read(H/'DEVELOPMENT_MANIFEST.json')['cases']}
 out=H/'summary_pilot'
 if out.exists():
  assert (H/'SUMMARY_COMPLETE.json').exists(),'Partial offline summary: inspect and version deterministic export, do not rerun inference'
  return
 out.mkdir();rows=[];errors=[];revisions=[];issues=[];metrics=[];evidence=[]
 for unit in CASES:
  e=entries[unit];p=H/'scores'/f'{unit}.json';sl=read(p.with_suffix('.lock.json'))
  assert sha(p.with_suffix('.lock.json'))==marker['locks'][unit] and sha(p)==sl['sha256']
  source=RUN/'score'/unit/'attempt_01';assert verify_lock(source)['status']=='COMPLETE' and sha(source/'RAW_REVIEW.md')==sl['raw_sha256']
  d=read(p);mp=verify_mapping(unit)['labels'];ref=read(ROOT/e['sources']['reference']);validate(d,e['source_case'],ref)
  ev={x['event_id']:x for x in ref['events']};pending={r['event_id'] for r in d['scores'] if r['status']=='UNRESOLVED'}
  if d['protocol_issues']:issues.append({'unit':unit,'issues':d['protocol_issues']})
  for r in d['scores']:
   it=ev[r['event_id']];rows.append({'unit':unit,'case':e['source_case'],'replicate':e['replicate'],'task':e['identity']['task'],'method':mp[r['label']],'event':r['event_id'],'dimension':it['dimension'],'common_assessable':it['assessability']=='CONFIRMED' and r['event_id'] not in pending,'status':r['status'],'excerpt':r['report_excerpt'],'locations':json.dumps(r['report_locations'],ensure_ascii=False),'reason':r['reason']})
  errors.extend({'unit':unit,'case':e['source_case'],'replicate':e['replicate'],'method':mp[x['label']],**x} for x in d['critical_errors'])
  revisions.extend({'unit':unit,'case':e['source_case'],'replicate':e['replicate'],'method':mp[x['before_label']],**x} for x in d['revisions'])
  for mode in ['fixed','active']:
   path=generation_path(unit,mode);assert verify_lock(path)['status']=='COMPLETE';verify_generation_binding(e,path,mode)
   post=read(path/'POST_L4.json');d0=read(ROOT/e['d0_path']/'D0.json')
   assert {s:post['stages'][s] for s in ['L1','L2']}==d0['stages']
   counts=collections.Counter(t['operation'] for q in post['question_ledger'].values() for t in q['tools'])
   extra={k:v for k,v in post['delivered_evidence'].items() if v.get('origin')!='common_initial_package'}
   if mode=='fixed':assert not extra and set(counts)<={'base_records'}
   evidence.append({'unit':unit,'mode':mode,'source':str(path.relative_to(ROOT)),'d0_sha256':e['d0_sha256'],'input_receipt_sha256':sha(path/'INPUT_RECEIPT.json'),'delivery':read(path/'D0_DELIVERY.json'),'tool_counts':dict(counts),'supplemental_evidence':extra,'L4_revisions':post['stages']['L4']['revisions']})
  for m in METHODS:
   for dim in ['MAIN','LOCAL']:
    rs=[r for r in rows if r['unit']==unit and r['method']==m and r['dimension']==dim and r['common_assessable']];cs=collections.Counter(r['status'] for r in rs)
    metrics.append({'unit':unit,'case':e['source_case'],'replicate':e['replicate'],'task':e['identity']['task'],'method':m,'dimension':dim,'FULL':cs['FULL'],'PARTIAL':cs['PARTIAL'],'MISSING':cs['MISSING'],'ERROR':cs['ERROR'],'denominator':len(rs),'full_fraction':cs['FULL']/len(rs) if rs else None})
 # Rates: per execution per repeat, mean repeats within task, task equal.
 summary=[];pairs=[]
 for group,reps in [('r1',[1]),('r2',[2]),('mean_of_two',[1,2])]:
  for dim in ['MAIN','LOCAL']:
   vals={}
   for m in METHODS:
    rs=[r for r in metrics if r['replicate'] in reps and r['method']==m and r['dimension']==dim and r['denominator']];tasks=collections.defaultdict(list)
    for r in rs:tasks[r['task']].append(r['full_fraction'])
    vals[m]={t:statistics.mean(v) for t,v in tasks.items()}
    summary.append({'group':group,'method':m,'dimension':dim,'executions':len({r['case'] for r in rs}),'tasks':len(tasks),'repeat_observations':len(rs),'FULL':sum(r['FULL'] for r in rs),'PARTIAL':sum(r['PARTIAL'] for r in rs),'MISSING':sum(r['MISSING'] for r in rs),'ERROR':sum(r['ERROR'] for r in rs),'denominator_repeat_sum':sum(r['denominator'] for r in rs),'task_equal_FULL_percent':100*statistics.mean(vals[m].values()) if tasks else None,'fact_error_case_repeats':len({r['unit'] for r in errors if r['replicate'] in reps and r['method']==m and r['kind']=='CONTRADICTED'}),'unsupported_case_repeats':len({r['unit'] for r in errors if r['replicate'] in reps and r['method']==m and r['kind']=='UNSUPPORTED_DEFINITE'}),'unresolved_error_case_repeats':len({r['unit'] for r in errors if r['replicate'] in reps and r['method']==m and r['kind']=='UNRESOLVED'})})
   for a,b in [('new_active','new_fixed'),('new_active','old_active'),('new_fixed','old_active')]:
    ts=sorted(vals[a].keys()&vals[b].keys());pairs.append({'group':group,'dimension':dim,'comparison':a+' - '+b,'tasks':len(ts),'difference_pp':100*statistics.mean(vals[a][t]-vals[b][t] for t in ts) if ts else None})
 look={(r['unit'],r['method'],r['event']):r for r in rows};changes=[];fluct=[]
 for unit in CASES:
  for r in [x for x in rows if x['unit']==unit and x['method']=='new_active']:
   for a,b in [('new_active','new_fixed'),('new_active','old_active'),('new_fixed','old_active')]:
    x,y=look[unit,a,r['event']],look[unit,b,r['event']]
    if x['status']!=y['status']:changes.append({'unit':unit,'event':r['event'],'dimension':r['dimension'],'comparison':a+' - '+b,'before':y['status'],'after':x['status'],'before_excerpt':y['excerpt'],'after_excerpt':x['excerpt'],'before_reason':y['reason'],'after_reason':x['reason'],'before_locations':y['locations'],'after_locations':x['locations']})
 for r in [x for x in rows if x['method']=='old_active' and x['replicate']==1]:
  other=look[r['case']+'_r2','old_active',r['event']]
  if r['status']!=other['status']:fluct.append({'case':r['case'],'event':r['event'],'r1':r['status'],'r2':other['status'],'reason_r1':r['reason'],'reason_r2':other['reason']})
 for n,data in [('EVENT_SCORES.csv',rows),('CASE_METRICS.csv',metrics),('MAIN_TABLE.csv',summary),('PAIRED_DIFFERENCES.csv',pairs),('EVENT_TRANSITIONS.csv',changes),('V21_REVIEW_VARIATION.csv',fluct)]:csvout(out/n,data)
 put(out/'CRITICAL_ERRORS.json',errors);put(out/'REVISIONS.json',revisions);put(out/'REFERENCE_ISSUES.json',issues);put(out/'EVIDENCE_AND_D0.json',evidence)
 usage=cost();historical={c:read(H/'d0'/c/'PROVENANCE.json')['historical_L2_cumulative_usage'] for c in SOURCE_CASES};put(out/'NEW_COST.json',usage);put(out/'REUSED_L1_L2_COST.json',historical)
 def diff(group,dim,comp):return next(r['difference_pp'] for r in pairs if r['group']==group and r['dimension']==dim and r['comparison']==comp)
 enough=all(r['tasks']==4 for r in pairs) and not issues
 c1=enough and diff('mean_of_two','MAIN','new_active - old_active')>=-1e-9 and diff('mean_of_two','MAIN','new_active - new_fixed')>=-1e-9 and diff('mean_of_two','LOCAL','new_active - old_active')>=8-1e-9
 c2=enough and diff('mean_of_two','LOCAL','new_active - new_fixed')>=5-1e-9 and all(diff('r'+str(i),'LOCAL','new_active - new_fixed')>=-1e-9 for i in [1,2])
 c3=[]
 for i in [1,2]:
  a=next(r for r in summary if r['group']=='r'+str(i) and r['dimension']=='MAIN' and r['method']=='new_active');b=next(r for r in summary if r['group']=='r'+str(i) and r['dimension']=='MAIN' and r['method']=='old_active')
  c3.append({'repeat':i,'unsupported_not_above_v21':a['unsupported_case_repeats']<=b['unsupported_case_repeats'],'A_fact_error_cases':a['fact_error_case_repeats'],'new_fact_error_requires_chain_check':a['fact_error_case_repeats']>0})
 put(out/'SCREENING_NUMERIC.json',{'condition1':c1,'condition2':c2,'condition3_counts':c3,'condition4':'Requires coordinator source/repair-chain synthesis, not a new model judgment','technical_reference_complete':enough,'not_statistical_test':True})
 lines=['# SharedDraft-Pilot 结果','', '4个Task、4条execution；每例2次重复，16条新L3–L4及8次三方方法名隐藏AI评审已锁定。D0、V2.1和参考复用。语义判断为AI审阅，不是人工Gold。','']
 for group in ['r1','r2','mean_of_two']:
  lines+=['## '+group,'','|输出|MAIN FULL/分母|MAIN Task等权|LOCAL FULL/分母|LOCAL Task等权|关键事实错误案例×重复|无依据确定断言案例×重复|','|---|---:|---:|---:|---:|---:|---:|']
  for m in METHODS:
   a=next(r for r in summary if r['group']==group and r['method']==m and r['dimension']=='MAIN');b=next(r for r in summary if r['group']==group and r['method']==m and r['dimension']=='LOCAL')
   def pct(x):return 'N/A' if x is None else f'{x:.2f}%'
   lines.append(f"|{NAMES[m]}|{a['FULL']}/{a['denominator_repeat_sum']}|{pct(a['task_equal_FULL_percent'])}|{b['FULL']}/{b['denominator_repeat_sum']}|{pct(b['task_equal_FULL_percent'])}|{a['fact_error_case_repeats']}|{a['unsupported_case_repeats']}|")
 lines+=['','两轮汇总的事件计数是重复观测的合计，不增加独立execution/Task数。分母和每轮差值详见CSV。',f"新增已知tokens {usage['known_total_tokens']:,}；缺回执Thread {len(usage['unknown_usage_threads'])}。生成与评分分账及历史共用L1/L2截至截点成本在NEW_COST.json、REUSED_L1_L2_COST.json。缓存/推理不重复加总。",f'旧V2.1同一内容在两轮评审有{len(fluct)}项标签不同；参考/协议提示{len(issues)}份。原文和判断保留，不为排名重评。','', '筛选条件1、2及条件3计数见 SCREENING_NUMERIC.json。最终机制解释及建议由协调者读取既有证据链追加；不再调用模型。所有实验请求到此停止，不自动进入下一轮。']
 (H/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 from exit_check import terminal_check
 put(H/'BACKGROUND_EXIT_CHECK.json',terminal_check());put(H/'SUMMARY_COMPLETE.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'generation_paths':16,'reviews':8,'no_more_model_dispatch':True})
 (H/'INDEX.md').write_text('# 阅读入口\n\nRESULTS.md：本轮三方结果与结论。summary_pilot：逐事件、重复平均、差值、错误与修订。d0：原L1/L2及截点。private：协调者映射，禁止交给新评委。engineering：限定修复/审查。运行原文与证据在包内run目录；视频仅索引引用。\n',encoding='utf-8')
 print(json.dumps({'completed_generation':16,'reviews':8,'known_tokens':usage['known_total_tokens'],'conditions_1_2':[c1,c2]},ensure_ascii=False))
if __name__=='__main__':main()
