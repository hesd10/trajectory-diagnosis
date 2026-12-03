"""Stage-1 Task-equal descriptive results. No significance or later-stage dispatch."""
from runtime import *
from assess import check_target,target_path,verify_mapping,generation_path
import csv,collections,statistics,html,datetime
V=ROOT/'Reports/RoboCasa_FixedCandidates_UnseenTask_Validation_20261118'
def csvfile(p,rs):
 if not rs:return
 with p.open('x',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def average(xs):return statistics.mean(xs) if xs else None
def accounting():
 ns=dict(globals());ns['METHODS']=METHODS
 f=function_from(V/'pipeline/summarize.py','accounting',ns);d=f()
 d.pop('upstream_collection_known_tokens',None);d.pop('calibration_tokens',None)
 d['upstream_collection']='Separate actual COLLECTION96_IDENTITY derived summary receipts; previous validation costs not charged to this stage.'
 return d
def completion_table(cases,sel):
 records=[]
 for cid,row in cases.items():
  for stage in METHODS+['reference','score']+(['repeat'] if cid in sel['repeat_review_case_ids'] else []):
   try:
    if stage in METHODS:generation_path(cid,stage);done=True
    else:done=check_target(cid,stage)
    reason='' if done else 'Required valid lock not yet present'
   except Exception as e:done=False;reason=type(e).__name__+': '+str(e)
   records.append({'case_id':cid,'execution_id':row['execution_id'],'group':row['group'],'task':row['task'],'stratum':row['stratum'],'stage':stage,'status':'COMPLETE' if done else 'PENDING','reason':reason})
 return records
def main():
 verify_freeze();cases=rows();sel=selection()
 status=completion_table(cases,sel)
 sd=H/'status_exports'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f');sd.mkdir(parents=True)
 csvfile(sd/'all_assigned_failure_stages.csv',status)
 csvfile(sd/'all_collection_slots.csv',[{k:r[k] for k in ['slot_id','case_id','stage','group','task','stratum','seed','execution_id','success']} for r in sel['all_collection_slots']])
 if any(r['status']!='COMPLETE' for r in status):
  put(sd/'PENDING.json',{'stage_rows':status,'rule':'Technical missing is pending, never semantic zero. All assigned executions retained. No method ranking revealed before all anonymous judgments lock.'})
  print('PENDING_STATUS_EXPORTED',str(sd),flush=True);return
 locks={str(p.relative_to(H)):sha(p) for folder in ['references','scores','repeat_scores'] for p in (H/folder).glob('*.lock.json')}
 if not (H/'ALL_ANONYMOUS_LOCKED.json').exists():put(H/'ALL_ANONYMOUS_LOCKED.json',{'utc':now(),'locks':locks,'case_count':len(cases),'repeat_count':len(sel['repeat_review_case_ids'])})
 else:assert read(H/'ALL_ANONYMOUS_LOCKED.json')['locks']==locks
 dest=H/'final_results';dest.mkdir(exist_ok=False);events=[];executions=[];errors=[];revisions=[];issues=[]
 for cid,row in cases.items():
  ref=read(target_path(cid,'reference'));score=read(target_path(cid,'score'));mp=verify_mapping(cid,'score')['labels'];ev={e['event_id']:e for e in ref['events']}
  for phase,d in [('reference',ref),('score',score)]:
   for issue in d['protocol_issues']:issues.append({'case_id':cid,'phase':phase,'issue':issue,'disposition':'REQUIRES_SOURCE_CHECK_NOT_AUTOMATIC_PROTOCOL_FAILURE'})
  unresolved={eid for eid,e in ev.items() if e['assessability']=='UNRESOLVED'}|{s['event_id'] for s in score['scores'] if s['status']=='UNRESOLVED'}
  for s in score['scores']:events.append({'case_id':cid,'group':row['group'],'task':row['task'],'stratum':row['stratum'],'execution_id':row['execution_id'],'method':mp[s['label']],'event_id':s['event_id'],'dimension':ev[s['event_id']]['dimension'],'status':s['status'],'common_assessable':s['event_id'] not in unresolved,'report_excerpt':s['report_excerpt'],'locations':json.dumps(s['report_locations'],ensure_ascii=False),'reason':s['reason']})
  for e in score['critical_errors']:errors.append({'case_id':cid,'group':row['group'],'task':row['task'],'method':mp[e['label']],**e})
  for r in score['revisions']:revisions.append({'case_id':cid,'group':row['group'],'task':row['task'],'before_method':mp[r['before_label']],'after_method':mp[r['after_label']],**r})
  for label,m in mp.items():
   for dim in ['MAIN','LOCAL']:
    ss=[s for s in score['scores'] if s['label']==label and ev[s['event_id']]['dimension']==dim and s['event_id'] not in unresolved];counts=collections.Counter(s['status'] for s in ss)
    executions.append({'case_id':cid,'group':row['group'],'task':row['task'],'stratum':row['stratum'],'method':m,'dimension':dim,'full':counts['FULL'],'partial':counts['PARTIAL'],'missing':counts['MISSING'],'error':counts['ERROR'],'assessable':len(ss),'coverage':counts['FULL']/len(ss) if ss else None,'unresolved':sum(eid in unresolved for eid,e in ev.items() if e['dimension']==dim)})
 csvfile(dest/'events.csv',events);csvfile(dest/'executions.csv',executions);put(dest/'critical_errors.json',errors);put(dest/'revisions.json',revisions);put(dest/'protocol_issues.json',issues)
 tasks=[]
 for task in sorted({r['task'] for r in cases.values()}):
  row=next(r for r in cases.values() if r['task']==task)
  for m in OUTPUT_METHODS:
   for dim in ['MAIN','LOCAL']:
    ss=[x for x in executions if x['task']==task and x['method']==m and x['dimension']==dim and x['coverage'] is not None]
    tasks.append({'task':task,'group':row['group'],'stratum':row['stratum'],'method':m,'dimension':dim,'applicable_executions':len(ss),'coverage':average([x['coverage'] for x in ss])})
 csvfile(dest/'tasks.csv',tasks)
 mainrows=[]
 for group in ['ID','OOD']:
  for stratum in ['ALL','atomic','composite_seen','composite_unseen']:
   scope={c for c,r in cases.items() if r['group']==group and (stratum=='ALL' or r['stratum']==stratum)}
   for m in OUTPUT_METHODS:
    row={'group':group,'stratum':stratum,'method':m,'completed_executions':len(scope)}
    for dim in ['MAIN','LOCAL']:
     es=[x for x in executions if x['case_id'] in scope and x['method']==m and x['dimension']==dim]
     ts=[x for x in tasks if x['group']==group and (stratum=='ALL' or x['stratum']==stratum) and x['method']==m and x['dimension']==dim and x['coverage'] is not None]
     row.update({dim+'_FULL':sum(x['full'] for x in es),dim+'_denominator':sum(x['assessable'] for x in es),dim+'_Task_equal':average([x['coverage'] for x in ts]),dim+'_applicable_execution':sum(x['assessable']>0 for x in es),dim+'_applicable_Task':len(ts),dim+'_unresolved':sum(x['unresolved'] for x in es)})
    for kind in ['CONTRADICTED','UNSUPPORTED_DEFINITE','UNRESOLVED']:row[kind+'_executions']=len({e['case_id'] for e in errors if e['case_id'] in scope and e['method']==m and e['kind']==kind})
    mainrows.append(row)
 csvfile(dest/'main_and_strata.csv',mainrows)
 pairs=[('v21_fixed_post','direct'),('v21_fixed_post','reflect'),('v21_fixed_post','v1_fixed_post'),('v21_fixed_post','v21_fixed_pre')];diffs=[];deltas=[]
 for group in ['ID','OOD']:
  for a,b in pairs:
   for dim in ['MAIN','LOCAL']:
    xs=[]
    for task in sorted({r['task'] for r in cases.values() if r['group']==group}):
     vals={x['method']:x['coverage'] for x in tasks if x['task']==task and x['dimension']==dim}
     if vals[a] is not None and vals[b] is not None:
      delta=vals[a]-vals[b];xs.append(delta);deltas.append({'group':group,'task':task,'comparison':a+' - '+b,'dimension':dim,'difference_pp':100*delta})
    target=(5 if dim=='MAIN' else 8) if b in ['direct','reflect'] else None
    delta=100*average(xs) if xs else None
    diffs.append({'group':group,'comparison':a+' - '+b,'dimension':dim,'applicable_tasks':len(xs),'difference_pp':delta,'wins':sum(x>1e-12 for x in xs),'ties':sum(abs(x)<=1e-12 for x in xs),'losses':sum(x< -1e-12 for x in xs),'target_pp':target,'target_status':('INSUFFICIENT_DATA' if not xs else ('REACHED' if delta>=target else 'NOT_REACHED')) if target is not None else 'N/A'})
 csvfile(dest/'differences.csv',diffs);csvfile(dest/'task_differences.csv',deltas)
 repeat=[]
 for cid in sel['repeat_review_case_ids']:
  primary=read(target_path(cid,'score'));rep=read(target_path(cid,'repeat'));a=verify_mapping(cid,'score')['labels'];b=verify_mapping(cid,'repeat')['labels'];lookup={(a[s['label']],s['event_id']):s for s in primary['scores']}
  for s in rep['scores']:
   old=lookup[(b[s['label']],s['event_id'])]
   if old['status']!=s['status']:repeat.append({'case_id':cid,'method':b[s['label']],'event_id':s['event_id'],'primary':old['status'],'repeat':s['status'],'primary_reason':old['reason'],'repeat_reason':s['reason']})
 put(dest/'repeat_differences.json',repeat);put(dest/'DIAGNOSIS_COST.json',accounting())
 audit=dest/'human_audit';audit.mkdir()
 for cid in sel['human_audit_case_ids']:
  ref=read(target_path(cid,'reference'));score=read(target_path(cid,'score'));ev={e['event_id']:e for e in ref['events']}
  lines=['<!doctype html><meta charset="utf-8"><title>匿名抽查 '+cid+'</title><style>body{font:16px sans-serif;margin:24px}td{vertical-align:top;border:1px solid #bbb;padding:8px}table{border-collapse:collapse;width:100%}pre{white-space:pre-wrap}textarea{width:95%}</style><h1>'+cid+' 作者抽查</h1><p>方法名隐藏的AI审阅；作者尚未核验。填写不触发模型。</p><table><tr><th>参考事件/必要成分</th><th>匿名记录/原句</th><th>判定/理由</th><th>作者裁决</th></tr>']
  for s in score['scores']:
   e=ev[s['event_id']];cells=[s['event_id']+' '+e['core_event']+'\n'+json.dumps(e['necessary_components'],ensure_ascii=False),s['label']+'\n'+s['report_excerpt']+'\n'+json.dumps(s['report_locations'],ensure_ascii=False),s['status']+'\n'+s['reason']]
   lines.append('<tr>'+''.join('<td><pre>'+html.escape(x)+'</pre></td>' for x in cells)+'<td><textarea rows="4"></textarea></td></tr>')
  (audit/(cid+'.html')).write_text('\n'.join(lines)+'</table>',encoding='utf-8')
 lines=['# V2.1 固定版 ID/OOD 第三阶段','',f'采集96槽；纳入{len(cases)}条有效失败、{len({r["task"] for r in cases.values()})}个Task。已完成{4*len(cases)}条生成路径、{len(cases)}份独立参考、{len(cases)}份五方主评、{len(sel["repeat_review_case_ids"])}份独立复评。','', '全部语义结果为方法名隐藏的AI审阅；本阶段是预定中期查看，不能据此宣称显著性。成功轨迹不填诊断零分或满分。','', '| 组别 | 输出 | MAIN Task等权 | LOCAL Task等权 | 事实错误案例 | 无依据确定断言案例 |','|---|---|---:|---:|---:|---:|']
 fmt=lambda x:'N/A' if x is None else f'{100*x:.2f}%'
 for r in mainrows:
  if r['stratum']=='ALL':lines.append(f"| {r['group']} | {r['method']} | {fmt(r['MAIN_Task_equal'])} | {fmt(r['LOCAL_Task_equal'])} | {r['CONTRADICTED_executions']}/{r['completed_executions']} | {r['UNSUPPORTED_DEFINITE_executions']}/{r['completed_executions']} |")
 lines+=['','八项预定效果目标、适用Task数量和实际差值见differences.csv；三层结果全部保留。L4修订、错误及复评分歧分别列示，不奖励先错后改。',f'参考/评委范围提示共{len(issues)}条，原样保留并须按来源规则区分；不能仅凭schema有效称所有争议已解决。','', '本轮为最终授权的第三阶段；完成后停止，不追加阶段。不修改论文，不因结果追加轨迹或改变方法。']
 write(H/'RESULTS.md','\n'.join(lines)+'\n')
 print('STAGE3_RESULTS_WRITTEN',str(dest),flush=True)
if __name__=='__main__':main()
