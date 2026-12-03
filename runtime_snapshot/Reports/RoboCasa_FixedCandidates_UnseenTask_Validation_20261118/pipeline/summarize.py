"""Post-lock task-equal statistics and source-linked review package. No model calls."""
from runtime import *
import csv,collections,statistics,zipfile,datetime
from assess import check_target,target_path,verify_mapping,generation_path

def csvfile(p,records):
 if not records:return
 with p.open('x',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)

def accounting():
 threads={};unknown=set();elapsed=collections.defaultdict(float)
 for p in RUN.rglob('USAGE.json'):
  stage=p.relative_to(RUN).parts[0];d=read(p)
  for tid,u in d.get('threads',{}).items():
   total=u.get('total',{});n=total.get('totalTokens')
   if n is not None and (tid not in threads or n>threads[tid]['total_tokens']):threads[tid]={'thread':tid,'stage':stage,'total_tokens':n,'input_tokens':total.get('inputTokens'),'cached_input_tokens':total.get('cachedInputTokens'),'output_tokens':total.get('outputTokens'),'reasoning_output_tokens':total.get('reasoningOutputTokens'),'receipt':str(p.relative_to(ROOT))}
  for name in ['SESSION_IDENTITY.json','DISPATCH.json','thread_start.json']:
   q=p.parent/name
   if not q.exists():continue
   x=read(q);tid=x.get('thread');tid=tid.get('id') if isinstance(tid,dict) else tid
   if tid:unknown.add(tid)
  q=p.parent/'EXECUTION.json';x=read(q) if q.exists() else {};duration=x.get('elapsed_s')
  if duration is None and (p.parent/'OUTCOME.json').exists():duration=read(p.parent/'OUTCOME.json').get('elapsed_s')
  if duration is not None:elapsed[stage]+=duration
 return {'known_total_tokens':sum(v['total_tokens'] for v in threads.values()),'threads':list(threads.values()),'missing_receipt_threads':sorted(unknown-set(threads)),'by_stage':{stage:{'known_tokens':sum(v['total_tokens'] for v in threads.values() if v['stage']==stage),'summed_attempt_elapsed_s':elapsed[stage]} for stage in METHODS+['reference','score','repeat']},'upstream_collection_known_tokens':50160832,'calibration_tokens':2274191,'coordinator_tokens':'NOT_SEPARATELY_METERED','accounting':'Unique Thread maximum observable cumulative total. Cached input/reasoning output are subsets, not additions. Missing receipt is unknown, not zero.'}

def main():
 verify_freeze();cases=rows()
 for cid in cases:
  for m in METHODS:generation_path(cid,m)
  for phase in ['reference','score']+(['repeat'] if cid in ['N02','N08'] else []):assert check_target(cid,phase)
 # Lock all anonymous results BEFORE reading private mappings/quality.
 anonymous={str(p.relative_to(H)):sha(p) for folder in ['references','scores','repeat_scores'] for p in (H/folder).glob('*.lock.json')}
 marker=H/'ALL_ANONYMOUS_LOCKED.json'
 if not marker.exists():put(marker,{'utc':now(),'locks':anonymous,'case_count':24,'main':24,'repeat':2})
 else:assert read(marker)['locks']==anonymous
 dest=H/'final_results'
 if dest.exists():raise RuntimeError('Existing final export retained; inspect before creating another version')
 dest.mkdir();eventrows=[];execution=[];errors=[];revisions=[];protocol=[]
 for cid,row in cases.items():
  ref=read(target_path(cid,'reference'));score=read(target_path(cid,'score'));mapping=verify_mapping(cid,'score')['labels'];ev={e['event_id']:e for e in ref['events']}
  for phase,d in [('reference',ref),('score',score)]:
   for x in d['protocol_issues']:protocol.append({'case_id':cid,'phase':phase,'issue':x})
  unresolved={eid for eid,e in ev.items() if e['assessability']=='UNRESOLVED'}|{s['event_id'] for s in score['scores'] if s['status']=='UNRESOLVED'}
  for s in score['scores']:eventrows.append({'case_id':cid,'task':row['task'],'stratum':row['stratum'],'execution_id':row['execution_id'],'method':mapping[s['label']],'event_id':s['event_id'],'dimension':ev[s['event_id']]['dimension'],'status':s['status'],'common_assessable':s['event_id'] not in unresolved,'report_excerpt':s['report_excerpt'],'locations':json.dumps(s['report_locations'],ensure_ascii=False),'reason':s['reason']})
  for e in score['critical_errors']:errors.append({'case_id':cid,'task':row['task'],'method':mapping[e['label']],**e})
  for r in score['revisions']:revisions.append({'case_id':cid,'task':row['task'],'method':mapping[r['before_label']],**r})
  for label,method in mapping.items():
   for dim in ['MAIN','LOCAL']:
    ss=[s for s in score['scores'] if s['label']==label and ev[s['event_id']]['dimension']==dim and s['event_id'] not in unresolved];counts=collections.Counter(s['status'] for s in ss)
    execution.append({'case_id':cid,'task':row['task'],'stratum':row['stratum'],'method':method,'dimension':dim,'full':counts['FULL'],'partial':counts['PARTIAL'],'missing':counts['MISSING'],'error':counts['ERROR'],'assessable':len(ss),'coverage':counts['FULL']/len(ss) if ss else None,'unresolved':sum(eid in unresolved for eid,e in ev.items() if e['dimension']==dim)})
 csvfile(dest/'events.csv',eventrows);csvfile(dest/'executions.csv',execution);put(dest/'critical_errors.json',errors);put(dest/'revisions.json',revisions);put(dest/'protocol_issues.json',protocol)
 tasks=[]
 for task in sorted({r['task'] for r in cases.values()}):
  for method in METHODS:
   for dim in ['MAIN','LOCAL']:
    ss=[r for r in execution if r['task']==task and r['method']==method and r['dimension']==dim and r['coverage'] is not None]
    tasks.append({'task':task,'method':method,'dimension':dim,'applicable_executions':len(ss),'coverage':statistics.mean(r['coverage'] for r in ss) if ss else None})
 csvfile(dest/'tasks.csv',tasks)
 def metric(method,dim):
  ss=[r for r in tasks if r['method']==method and r['dimension']==dim and r['coverage'] is not None];return statistics.mean(r['coverage'] for r in ss) if ss else None
 def nerrors(method,kind):return len({e['case_id'] for e in errors if e['method']==method and e['kind']==kind})
 mainrows=[]
 for method in METHODS:
  r={'method':method}
  for dim in ['MAIN','LOCAL']:
   ss=[x for x in execution if x['method']==method and x['dimension']==dim]
   r.update({dim+'_FULL':sum(x['full'] for x in ss),dim+'_denominator':sum(x['assessable'] for x in ss),dim+'_Task_equal':metric(method,dim),dim+'_applicable_execution':sum(x['assessable']>0 for x in ss),dim+'_applicable_Task':sum(x['coverage'] is not None for x in tasks if x['method']==method and x['dimension']==dim),dim+'_unresolved':sum(x['unresolved'] for x in ss)})
  r.update(critical_fact_error_executions=nerrors(method,'CONTRADICTED'),unsupported_definite_executions=nerrors(method,'UNSUPPORTED_DEFINITE'),unresolved_error_executions=nerrors(method,'UNRESOLVED'),completed_executions=24);mainrows.append(r)
 csvfile(dest/'main_table.csv',mainrows)
 pairs=[('v21_fixed','direct'),('v21_fixed','reflect'),('v22_fixed','direct'),('v22_fixed','reflect'),('v22_fixed','v21_fixed')];diffs=[]
 for a,b in pairs:
  for dim in ['MAIN','LOCAL']:
   xs=[]
   for task in sorted({r['task'] for r in cases.values()}):
    vals={x['method']:x['coverage'] for x in tasks if x['task']==task and x['dimension']==dim}
    if vals[a] is not None and vals[b] is not None:xs.append(vals[a]-vals[b])
   diffs.append({'comparison':a+' - '+b,'dimension':dim,'applicable_tasks':len(xs),'difference_pp':100*statistics.mean(xs) if xs else None,'improved_tasks':sum(x>0 for x in xs),'declined_tasks':sum(x<0 for x in xs)})
 csvfile(dest/'differences.csv',diffs)
 repeatdiff=[]
 for cid in ['N02','N08']:
  primary=read(target_path(cid,'score'));repeat=read(target_path(cid,'repeat'));a=verify_mapping(cid,'score')['labels'];b=verify_mapping(cid,'repeat')['labels'];aa={(a[s['label']],s['event_id']):s for s in primary['scores']}
  for s in repeat['scores']:
   old=aa[(b[s['label']],s['event_id'])]
   if s['status']!=old['status']:repeatdiff.append({'case_id':cid,'method':b[s['label']],'event_id':s['event_id'],'primary':old['status'],'repeat':s['status'],'primary_reason':old['reason'],'repeat_reason':s['reason']})
 put(dest/'repeat_differences.json',repeatdiff)
 scope=all(sum(x['coverage'] is not None for x in tasks if x['method']=='v21_fixed' and x['dimension']==d)>=6 for d in ['MAIN','LOCAL'])
 main_delta=next(d for d in diffs if d['comparison']=='v22_fixed - v21_fixed' and d['dimension']=='MAIN');local_delta=next(d for d in diffs if d['comparison']=='v22_fixed - v21_fixed' and d['dimension']=='LOCAL')
 conditions={'adequate_scope_and_complete_paths':scope,'LOCAL_at_least_8pp':local_delta['difference_pp'] is not None and local_delta['difference_pp']>=8,'MAIN_decline_not_more_than_1pp':main_delta['difference_pp'] is not None and main_delta['difference_pp']>=-1,'error_counts_not_increased':all(nerrors('v22_fixed',k)<=nerrors('v21_fixed',k) for k in ['CONTRADICTED','UNSUPPORTED_DEFINITE']),'LOCAL_at_least_two_improved_and_more_than_declined':local_delta['improved_tasks']>=2 and local_delta['improved_tasks']>local_delta['declined_tasks']}
 # Keep any new substantive reference issue visible for local adjudication.
 recommendation='V2.2固定' if all(conditions.values()) and not protocol else '保留V2.1固定'
 put(dest/'selection_conditions.json',{'conditions':conditions,'provisional_recommendation':recommendation,'repeat_differences_require_evidence_review':repeatdiff,'new_reference_or_score_issues':protocol,'final_decision_requires_repeat_stability_check':True})
 cost=accounting();put(dest/'COST.json',cost)
 lines=['# 四方未见Task验证','',f'24条轨迹、15个Task；96条生成路径、24份参考、24份主评和2份复评已锁定。全部语义判断为方法名隐藏的AI审阅。','', '| 方法 | MAIN Task等权 | LOCAL Task等权 | 关键事实错误案例/24 | 无依据确定断言案例/24 |','|---|---:|---:|---:|---:|']
 for r in mainrows:
  fmt=lambda x:'N/A' if x is None else f'{100*x:.2f}%'
  lines.append(f"| {r['method']} | {fmt(r['MAIN_Task_equal'])} | {fmt(r['LOCAL_Task_equal'])} | {r['critical_fact_error_executions']} | {r['unsupported_definite_executions']} |")
 lines+=['','按冻结数值门槛的初步建议：'+recommendation+'。须核对两例复评分歧是否影响建议；不替换预定主评分。',f'复评发生标签变化{len(repeatdiff)}项；参考/评分协议提示{len(protocol)}项，详见底表。','',f"本轮已知用量{cost['known_total_tokens']:,} tokens，缺回执Thread {len(cost['missing_receipt_threads'])}个。上游采集50,160,832另列。缓存与推理不重复相加。",'', '统计按execution内覆盖→Task内平均→适用Task等权；LOCAL不适用不记零。重复评分不是新样本。Atomic仅1Task，组合任务占多数。正式预留Task未进入本轮。','', 'MAIN/LOCAL、事件数、适用execution/Task、未决、配对差值见final_results CSV。无加权总分；研发基线目标为MAIN +5pp及LOCAL +8pp，版本门槛与之分别判断。']
 write(H/'RESULTS.md','\n'.join(lines)+'\n')
 write(H/'RUN_STATUS.md','# 终态\n\n96/96生成路径，24/24参考，24/24主评，2/2复评。控制器退出回执见CONTROLLER_EXIT.json；全部模型子进程退出回执随原始记录保存。若出现协议提示，语义争议仍单列，不能由schema完成标志代替裁决。\n')
 # Small artifact package: original videos and repeated initial packages remain
 # source-indexed. Includes review images and all substantive outputs/locks.
 include=[]
 for p in H.rglob('*'):
  if not p.is_file():continue
  rel=p.relative_to(H)
  if rel.parts[0] in ['pipeline','references','scores','repeat_scores','private','generation_index','format_records','final_results','status'] and '__pycache__' not in rel.parts and not any(s.startswith('tmp') for s in rel.parts):include.append((p,'validation/'+rel.as_posix()))
  elif len(rel.parts)==1 and p.suffix in ['.md','.json']:include.append((p,'validation/'+rel.as_posix()))
 for p in RUN.rglob('*'):
  if p.is_file() and p.suffix in ['.json','.jsonl','.md','.txt','.png'] and not p.name.startswith('turn_input_'):include.append((p,'runs/'+p.relative_to(RUN).as_posix()))
 manifest=[{'archive_path':n,'source_path':str(p.relative_to(ROOT)),'sha256':sha(p),'bytes':p.stat().st_size} for p,n in include]
 put(dest/'PACKAGE_MANIFEST.json',manifest);include.append((dest/'PACKAGE_MANIFEST.json','PACKAGE_MANIFEST.json'))
 write(H/'INDEX.md','# 阅读索引\n\n先读RESULTS.md，再读final_results/main_table.csv、differences.csv及repeat_differences.json。private为协调者揭盲映射，未进入评委输入。原始视频按SELECTION.json和catalog.json定位，包内不复制。PACKAGE_MANIFEST.json登记文件SHA256。\n');include.append((H/'INDEX.md','INDEX.md'))
 z=H/'ROBOCASA_FIXEDCANDIDATES_VALIDATION24.zip'
 with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
  for p,n in include:archive.write(p,n)
 with zipfile.ZipFile(z) as archive:assert archive.testzip() is None and len(archive.namelist())==len(include)
 put(H/'DELIVERY.json',{'zip':str(z.relative_to(ROOT)),'sha256':sha(z),'bytes':z.stat().st_size,'file_count':len(include),'utc':now()})
 print('DELIVERED',str(z),flush=True)

if __name__=='__main__':main()
