"""Offline only: task-equal all-failures tables, paired CIs, costs and small source ZIP."""
import csv,io,collections,zipfile,datetime
from common import *
K=ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110'
def table(p,rows):
 if not rows:return
 keys=list(dict.fromkeys(k for r in rows for k in r));s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=keys);w.writeheader();w.writerows(rows);write(p,s.getvalue())
def costs():
 threads={};unknown=[];attempts=[]
 for root in [RUNROOT,ROOT/'p1/runs/robocasa-keyprocess-allfailures-20261110']:
  for p in root.rglob('USAGE.json'):
   d=read(p);tt=d.get('threads',{})
   if not tt:unknown.append(str(p.relative_to(ROOT)))
   for tid,u in tt.items():
    if tid not in threads or u['total']['totalTokens']>threads[tid]['receipt']['total']['totalTokens']:threads[tid]={'source':str(p.relative_to(ROOT)),'receipt':u}
   outcome=next((q for q in [p.parent/'OUTCOME.json',p.parent/'EXECUTION.json'] if q.exists()),None)
   attempts.append({'path':str(p.parent.relative_to(ROOT)),'outcome':read(outcome) if outcome else None,'usage_missing':not bool(tt)})
 return {'known_total_tokens':sum(v['receipt']['total']['totalTokens'] for v in threads.values()),'unique_threads':len(threads),'missing_receipts':unknown,'missing_actual_usage':None if unknown else 'no missing USAGE records','accounting':'unique Thread highest observed cumulative; cached/reasoning not added again; missing not zero','threads':threads,'attempts':attempts,'historical_cost':'Existing Q01-Q48 cost records preserved and indexed separately; not counted as new execution.'}
def main():
 stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S');out=B/'exports'/stamp;out.mkdir(parents=True)
 manifest=read(B/'FULL_MANIFEST.json');bycid={r['case_id']:r for r in manifest['cases']};old=read(B/'REUSE_48.json')
 completed=[cid for cid in bycid if cid in old or (B/'completed'/f'{cid}.json').exists()];pending=sorted(set(bycid)-set(completed),key=lambda s:int(s[1:]))
 put(out/'ANONYMOUS_FINALIZATION.json',{'utc':now(),'complete':completed,'pending':pending,'remaining_missing_not_zero':True,'score_hashes':{cid:old[cid]['score_sha256'] if cid in old else sha(K/'scores'/f'{cid}.json') for cid in completed}})
 prior=ROOT/'Reports/RoboCasa_Q25_Q48_Final_20261107/CASE_DIMENSION_ALL.csv'
 data=list(csv.DictReader(prior.open(encoding='utf-8-sig')))
 for r in data:
  for k in ['assessable','FULL','PARTIAL','MISSING','ERROR','CONTRADICTS_REFERENCE','UNRESOLVED','has_contradicted','has_unsupported_definite','has_unresolved_error']:
   r[k]=int(r[k]) if r[k] not in ('','None') else None
  r['full_rate']=float(r['full_rate']) if r['full_rate'] else None
 events=[];crit=[];revisions=[];sources={str(prior.relative_to(ROOT)):sha(prior)}
 for cid in completed:
  if cid in old:continue
  ref=read(K/'references'/f'{cid}.json');sc=read(K/'scores'/f'{cid}.json');mp=read(K/'private'/f'{cid}_mapping.json')['labels'];m=bycid[cid]
  for phase in ['references','scores']:
   p=K/phase/f'{cid}.json';assert sha(p)==read(p.with_suffix('.lock.json'))['sha256'];sources[str(p.relative_to(ROOT))]=sha(p)
  ev={e['event_id']:e for e in ref['events']};expected={(l,eid) for l in mp for eid in ev};assert {(s['label'],s['event_id']) for s in sc['scores']}==expected and len(sc['scores'])==len(expected)
  for s in sc['scores']:events.append(dict(case_id=cid,task=m['task'],method=mp[s['label']],dimension=ev[s['event_id']]['dimension'],**s))
  for e in sc['critical_errors']:crit.append(dict(case_id=cid,method=mp[e['label']],**e))
  for e in sc['revisions']:revisions.append(dict(case_id=cid,before_method=mp[e['before_label']],after_method=mp[e['after_label']],**e))
  for label,method in mp.items():
   for dim in ['MAIN','LOCAL','BOUNDARY']:
    counts=collections.Counter(s['status'] for s in sc['scores'] if s['label']==label and ev[s['event_id']]['dimension']==dim);n=sum(v for k,v in counts.items() if k!='UNRESOLVED')
    row={'reference':'AI','cohort':'EXTENDED','case_id':cid,'task':m['task'],'split':m['split'],'method':method,'dimension':dim,'assessable':n,'full_rate':counts['FULL']/n if n else None,'CONTRADICTS_REFERENCE':0}
    row.update({s:counts[s] for s in ['FULL','PARTIAL','MISSING','ERROR','UNRESOLVED']})
    for key,kind in [('has_contradicted','CONTRADICTED'),('has_unsupported_definite','UNSUPPORTED_DEFINITE'),('has_unresolved_error','UNRESOLVED')]:row[key]=int(any(e['label']==label and e['kind']==kind for e in sc['critical_errors']))
    data.append(row)
 aggregate=module('existing_task_aggregate',ROOT/'Reports/RoboCasa_Q25_Q48_Final_20261107/combine.py')
 scopes=[('AUTHOR_48',[r for r in data if r['reference']=='AUTHOR'],'AUTHOR'),('AI_SAME48',[r for r in data if r['reference']=='AI' and r['case_id'] in old],'AI'),('AI_ALL',[r for r in data if r['reference']=='AI'],'AI'),('AI_WITHOUT_HISTORICAL_DEVELOPMENT',[r for r in data if r['reference']=='AI' and not bycid[r['case_id']]['historical_development']],'AI')]
 aggregates=[];pairs=[];details=[]
 for scope,rr,refkind in scopes:
  for group in ['ALL','atomic','composite_seen','composite_unseen']:
   ag=aggregate.aggregate(rr,refkind,'COMBINED48',group);pp,dd=aggregate.paired(rr,refkind,'COMBINED48',group)
   for seq in [ag,pp,dd]:
    for x in seq:x.pop('cohort',None);x['scope']=scope
   aggregates+=ag;pairs+=pp;details+=dd
 table(out/'ALL_DIMENSIONS.csv',aggregates);table(out/'ABLATION_AND_PAIRED_CI.csv',pairs);table(out/'EXECUTION_PAIRED.csv',details);table(out/'CASE_DIMENSIONS.csv',data)
 for name,rr in [('NEW_EVENT_SCORES.json',events),('NEW_CRITICAL_ERRORS.json',crit),('NEW_L4_REVISIONS.json',revisions)]:put(out/name,rr)
 table(out/'FULL_MANIFEST.csv',manifest['cases']);put(out/'INPUT_HASHES.json',sources);put(out/'COSTS.json',costs())
 lines=['# RoboCasa全量失败执行关键过程评价','','语义结果为方法名隐藏的AI审阅。作者参考列为单一作者人工参考＋Astra语义匹配，待作者抽查。',f"\n原始340条：168成功，172失败。本次纳入{len(bycid)}条、{manifest['tasks']}个Task；已完成{len(completed)}条，技术待处理{len(pending)}条。",'','| 输出 | 作者参考：原48 | AI参考：同48 | AI参考：全部已完成纳入执行 |','|---|---:|---:|---:|']
 wide=[]
 for method in aggregate.METHODS:
  vals=[];row={'method':method}
  for scope,dim in [('AUTHOR_48','M'),('AI_SAME48','MAIN'),('AI_ALL','MAIN')]:
   a=next(x for x in aggregates if x['scope']==scope and x['group']=='ALL' and x['method']==method and x['dimension']==dim)
   row[scope+'_FULL']=a['task_equal_full_rate'];row[scope+'_executions']=a['complete_executions'];row[scope+'_tasks']=a['independent_tasks'];row[scope+'_events']=a['assessable'];vals.append(aggregate.pct(a['task_equal_full_rate']))
  wide.append(row);lines.append('| '+method+' | '+' | '.join(vals)+' |')
 table(out/'SIX_ROW_MAIN.csv',wide)
 lines+=['','每execution先计算覆盖率，再同Task内平均、Task等权。各列独立分母，不跨参考比较为能力变化；全部消融和三类分层均保留。bootstrap按Task、seed2026103105、10000次、95%区间。事件和输出数不是独立Task。无加权总分。','',f'待处理案例：{", ".join(pending) if pending else "无"}。缺失不记零。','', '历史开发用途采用既有保守索引；去开发样本汇总直接复用同一评分。原48作者参考和全部旧结果没有改写。原始视频和大图只做路径及Hash索引。']
 write(out/'RESULTS.md','\n'.join(lines)+'\n');write(out/'INDEX.md','# 阅读顺序\nRESULTS.md → SIX_ROW_MAIN.csv → ALL_DIMENSIONS.csv → ABLATION_AND_PAIRED_CI.csv。逐例参考/评分见raw索引。\n')
 zpath=out/'ROBOCASA_ALL_FAILURES_REVIEW.zip'
 with zipfile.ZipFile(zpath,'x',zipfile.ZIP_DEFLATED) as z:
  for p in out.iterdir():
   if p.is_file() and p!=zpath:z.write(p,p.name)
  for p in [B/'FULL_MANIFEST.json',B/'GENERATION_FREEZE.json',B/'PROTOCOL_EXECUTION.md',B/'RUNTIME_PROVENANCE.json',B/'REUSE_48.json']:z.write(p,'configuration/'+p.name)
  for cid in completed:
   for folder in ['references','scores','private']:
    if cid in old:
     field={'references':'reference','scores':'score','private':'mapping'}[folder];p=ROOT/old[cid][field]
    else:p=K/folder/(f'{cid}_mapping.json' if folder=='private' else f'{cid}.json')
    z.write(p,'raw/'+cid+'/'+folder+'.json')
 with zipfile.ZipFile(zpath) as z:assert z.testzip() is None;count=len(z.namelist())
 put(out/'ZIP_RECEIPT.json',{'file':str(zpath),'bytes':zpath.stat().st_size,'sha256':sha(zpath),'file_count':count})
 print('OFFLINE_DELIVERY',str(out),flush=True)
if __name__=='__main__':main()
