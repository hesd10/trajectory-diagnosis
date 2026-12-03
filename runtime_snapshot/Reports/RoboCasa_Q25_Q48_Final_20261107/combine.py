"""Offline cohort/Task-weighted export of locked AI and author results.
No scoring, model requests or semantic changes. Two reference sources stay separate.
"""
from pathlib import Path
import collections,csv,hashlib,io,json,random,statistics

B=Path(__file__).resolve().parent;ROOT=B.parents[1]
METHODS=['direct','reflect','fixed_pre','fixed_post','active_pre','active_post']
PAIRS=[('active_post','direct'),('active_post','reflect'),('active_pre','fixed_pre'),('active_post','fixed_post'),('fixed_post','fixed_pre'),('active_post','active_pre')]
AUTHOR_OLD=ROOT/'Reports/RoboCasa_AuthorReference_Matching_20261104'
AUTHOR_NEW=ROOT/'Reports/RoboCasa_AuthorReference_Q25_Q48_Matching_20261106'
AI_OLD=ROOT/'Reports/RoboCasa_KeyProcess_Quant24_20261102'
AI_NEW=ROOT/'Reports/RoboCasa_KeyProcess_Q25_Q48_20261104'

def read(p):return json.loads(p.read_text('utf-8'))
def rows(p):return list(csv.DictReader(io.StringIO(p.read_text('utf-8-sig'))))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,value):
 p=B/name;p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert p.read_text('utf-8')==value,'Export changed: '+name
 else:p.write_text(value,encoding='utf-8')
def csvsave(name,data):
 s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=list(data[0]));w.writeheader();w.writerows(data);save(name,s.getvalue())
def jsave(name,data):save(name,json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def mean(v):return statistics.mean(v) if v else None
def ci(v):
 if not v:return None,None,None
 rng=random.Random(2026103105);n=len(v)
 s=sorted(sum(v[rng.randrange(n)] for _ in range(n))/n for _ in range(10000))
 return mean(v),s[249],s[9749]
def pct(x):return 'N/A' if x is None else f'{100*x:.2f}%'

def author_cases(source,cohort):
 data=rows(source/'EVENT_MATCHES.csv');expected=432 if cohort=='FIRST24' else 408
 assert len(data)==expected
 grouped=collections.defaultdict(list)
 for r in data:grouped[r['case_id'],r['method'],r['dimension']].append(r)
 assert len({r['case_id'] for r in data})==24
 assert {r['method'] for r in data}==set(METHODS)
 result=[]
 for (cid,method,dimension),items in grouped.items():
  c=collections.Counter(r['status'] for r in items);assert set(c)<={'FULL','PARTIAL','MISSING','CONTRADICTS_REFERENCE'}
  first=items[0];assert len({r['event_id'] for r in items})==len(items)
  result.append({'reference':'AUTHOR','cohort':cohort,'case_id':cid,'task':first['task'],'split':first['split'],'method':method,
    'dimension':dimension,'assessable':len(items),'FULL':c['FULL'],'PARTIAL':c['PARTIAL'],'MISSING':c['MISSING'],
    'ERROR':0,'CONTRADICTS_REFERENCE':c['CONTRADICTS_REFERENCE'],'UNRESOLVED':0,'full_rate':c['FULL']/len(items),
    'has_contradicted':None,'has_unsupported_definite':None,'has_unresolved_error':None})
 return result

def ai_cases(source,cohort):
 data=rows(source/'CASE_DIMENSION_RESULTS.csv');assert len(data)==24*6*3
 out=[]
 for r in data:
  x={k:r[k] for k in ('case_id','task','split','method','dimension')}
  x.update(reference='AI',cohort=cohort)
  for k in ['assessable','FULL','PARTIAL','MISSING','ERROR','UNRESOLVED','has_contradicted','has_unsupported_definite','has_unresolved_error']:x[k]=int(r[k])
  x['CONTRADICTS_REFERENCE']=0;x['full_rate']=float(r['full_rate']) if r['full_rate'] else None;out.append(x)
 return out

def aggregate(data,reference,cohort,group):
 selected=[r for r in data if r['reference']==reference and (cohort=='COMBINED48' or r['cohort']==cohort) and (group=='ALL' or r['split']==group)]
 dims=['M','L'] if reference=='AUTHOR' else ['MAIN','LOCAL','BOUNDARY']
 output=[]
 for method in METHODS:
  for dim in dims:
   rr=[r for r in selected if r['method']==method and r['dimension']==dim]
   bytask=collections.defaultdict(list)
   for r in rr:
    if r['full_rate'] is not None:bytask[r['task']].append(r['full_rate'])
   d={'reference':reference,'cohort':cohort,'group':group,'method':method,'dimension':dim,'complete_executions':len(rr),
      'applicable_executions':sum(r['full_rate'] is not None for r in rr),'independent_tasks':len(bytask),
      'task_equal_full_rate':mean([mean(v) for v in bytask.values()])}
   for k in ['assessable','FULL','PARTIAL','MISSING','ERROR','CONTRADICTS_REFERENCE','UNRESOLVED']:d[k]=sum(r[k] for r in rr)
   for k in ['has_contradicted','has_unsupported_definite','has_unresolved_error']:
    d[k+'_executions']=sum(r[k] for r in rr) if reference=='AI' else None
    bt=collections.defaultdict(list)
    if reference=='AI':
     for r in rr:bt[r['task']].append(r[k])
    d[k+'_task_equal_rate']=mean([mean(v) for v in bt.values()])
   output.append(d)
 return output

def paired(data,reference,cohort,group):
 rr=[r for r in data if r['reference']==reference and (cohort=='COMBINED48' or r['cohort']==cohort) and (group=='ALL' or r['split']==group)]
 dims=['M','L'] if reference=='AUTHOR' else ['MAIN','LOCAL','BOUNDARY']
 output=[];details=[]
 metrics=[(d,'full_rate') for d in dims]
 if reference=='AI':metrics += [('MAIN','has_contradicted'),('MAIN','has_unsupported_definite')]
 for a,b in PAIRS:
  for dim,field in metrics:
   aa={r['case_id']:r for r in rr if r['method']==a and r['dimension']==dim};bb={r['case_id']:r for r in rr if r['method']==b and r['dimension']==dim}
   bt=collections.defaultdict(list);n=0
   for cid in sorted(set(aa)&set(bb)):
    if aa[cid][field] is None or bb[cid][field] is None:continue
    assert aa[cid]['task']==bb[cid]['task'];delta=aa[cid][field]-bb[cid][field];bt[aa[cid]['task']].append(delta);n+=1
    details.append({'reference':reference,'cohort':cohort,'group':group,'a':a,'b':b,'dimension':dim,'metric':field,'case_id':cid,'task':aa[cid]['task'],'a_value':aa[cid][field],'b_value':bb[cid][field],'a_minus_b':delta})
   vals=[mean(bt[t]) for t in sorted(bt)];m,lo,hi=ci(vals)
   output.append({'reference':reference,'cohort':cohort,'group':group,'a':a,'b':b,'dimension':dim,'metric':field,
     'paired_executions':n,'effective_task_pairs':len(vals),'mean_a_minus_b':m,'ci95_low':lo,'ci95_high':hi,
     'bootstrap_seed':2026103105,'resamples':10000,'aggregation':'execution paired difference, then within-Task mean; Task bootstrap'})
 return output,details

def main():
 # Anonymous completion precedes any reading of method-level results.
 sources=[AUTHOR_OLD,AUTHOR_NEW,AI_OLD,AI_NEW]
 for p in sources:assert (p/'ANONYMOUS_COMPLETION.json').exists(),str(p)
 data=author_cases(AUTHOR_OLD,'FIRST24')+author_cases(AUTHOR_NEW,'ADDED24')+ai_cases(AI_OLD,'FIRST24')+ai_cases(B/'ai','ADDED24')
 for ref in ['AUTHOR','AI']:
  rr=[r for r in data if r['reference']==ref]
  assert len({r['case_id'] for r in rr})==48 and len({r['task'] for r in rr})==42
  for cohort in ['FIRST24','ADDED24']:
   cc=[r for r in rr if r['cohort']==cohort]
   assert len({r['case_id'] for r in cc})==24 and len({r['task'] for r in cc})==24
   assert {s:len({r['case_id'] for r in cc if r['split']==s}) for s in ['atomic','composite_seen','composite_unseen']}=={'atomic':8,'composite_seen':8,'composite_unseen':8}
 aggregates=[];pairs=[];detail=[]
 for ref in ['AUTHOR','AI']:
  for cohort in ['FIRST24','ADDED24','COMBINED48']:
   for group in ['ALL','atomic','composite_seen','composite_unseen']:
    aggregates+=aggregate(data,ref,cohort,group);p,d=paired(data,ref,cohort,group);pairs+=p;detail+=d
 csvsave('COHORT_RESULTS.csv',aggregates);csvsave('COHORT_PAIRED_DIFFERENCES.csv',pairs);csvsave('EXECUTION_PAIRED_DIFFERENCES.csv',detail)
 csvsave('CASE_DIMENSION_ALL.csv',data)
 inputs=[p/'ANONYMOUS_COMPLETION.json' for p in sources]+[AUTHOR_OLD/'EVENT_MATCHES.csv',AUTHOR_NEW/'EVENT_MATCHES.csv',AI_OLD/'CASE_DIMENSION_RESULTS.csv',B/'ai/CASE_DIMENSION_RESULTS.csv']
 jsave('INPUT_HASHES.json',{str(p.relative_to(ROOT)):sha(p) for p in inputs})
 overlap=collections.defaultdict(set)
 for r in data:overlap[r['task']].add(r['case_id'])
 jsave('REPEATED_TASKS.json',{k:sorted(v) for k,v in sorted(overlap.items()) if len(v)>1})
 lines=['# RoboCasa 两批结果交付','',
  '新增Q25–Q48：24条execution、24个Task、144份冻结诊断均已完成AI参考评分及作者参考匹配。首批与新增共48条execution、42个独立Task；6个Task在两批各有一条执行。诊断未重生成，未运行机器人。','',
  '作者侧为“单一作者人工参考，Astra语义匹配，待作者抽查”；AI侧为方法名隐藏的AI参考/评分，不能称人工Gold。两侧事件与分母分别保留，不合成加权总分。','']
 for ref,title in [('AUTHOR','作者人工参考匹配'),('AI','AI关键过程评价')]:
  for cohort,title2 in [('FIRST24','首批24'),('ADDED24','新增24'),('COMBINED48','合并48')]:
   main='M' if ref=='AUTHOR' else 'MAIN';local='L' if ref=='AUTHOR' else 'LOCAL'
   lines += [f'## {title}：{title2}','','| 输出 | 主要FULL（Task等权） | 主要FULL / PARTIAL / MISSING / 错误或冲突 | 主要可判分母 | 局部/补充FULL（Task等权） | 局部适用Task / execution |','|---|---:|---|---:|---:|---:|']
   for method in METHODS:
    m=next(x for x in aggregates if (x['reference'],x['cohort'],x['group'],x['method'],x['dimension'])==(ref,cohort,'ALL',method,main))
    l=next(x for x in aggregates if (x['reference'],x['cohort'],x['group'],x['method'],x['dimension'])==(ref,cohort,'ALL',method,local))
    error=m['CONTRADICTS_REFERENCE'] if ref=='AUTHOR' else m['ERROR']
    lines.append(f"| {method} | {pct(m['task_equal_full_rate'])} | {m['FULL']} / {m['PARTIAL']} / {m['MISSING']} / {error} | {m['assessable']} | {pct(l['task_equal_full_rate'])} | {l['independent_tasks']} / {l['applicable_executions']} |")
 lines+=['','## 配对与解释','',
  'COHORT_PAIRED_DIFFERENCES.csv 包含两种参考、首批/新增/合并及全部三类任务分层的预定比较和95%区间。先计算同一execution差，再在重复Task内平均，最后按Task等权与bootstrap（seed 2026103105，10000次）。合并的独立任务单位为42，不把48条execution、事件或144/288份输出当成独立Task。局部无适用项的任务不补零，实际有效对数逐行列出。区间未作多重比较校正。','',
  'AI固定参考ERROR与经核查的关键错误/无依据断言分列，见ai/CRITICAL_ERRORS.json及COHORT_RESULTS.csv。作者CONTRADICTS_REFERENCE只表示与作者参考冲突，不自动认定物理事实错误。作者首批66主要+6局部、新增62主要+6补充，共840项匹配判断；作者解释/未决未计事实分母。','',
  'Q37旧评分保留；Q39参考与评分重复的历史Memory范围提示经离线来源及用法核对解除，原响应、flag和pending记录不覆盖，判断未改，没有重发参考或评分。相关记录见engineering_sources。','',
  'L4/固定主动条目变化分别见ai/L4_EVENT_TRANSITIONS.json、ai/L4_REVISIONS.json与作者CHANGED_ITEMS.csv。最终质量与“先错后改”分开，未奖励纠错本身。','',
  '作者抽查页使用各例匿名编号，不显示方法映射；优先分歧及修订，另含固定种子的部分一致条目。请使用现有AUTHOR_SPOTCHECK.html填写并下载批注。引文无法精确定位的项保持待查，不能当作已验证引用。',
  '首批/新增及AI/作者来源全部标注。两批并非新增的独立验证同一参考；开发集排除规则和原始冻结定义继续适用。AI语义判断可能有误，不代表作者已验收或全轨迹召回率。','',
  '运行与缺失回执见RESOURCE_SUMMARY.json；cached/reasoning不重复加到total，缺回执非零。生成成本与新参考/评分/作者匹配成本分开，协调者工程消耗没有独立回执。']
 save('RESULTS.md','\n'.join(lines)+'\n')
 print('Both references: FIRST24 / ADDED24 / COMBINED48 exported; 48 executions, 42 Tasks.')

if __name__=='__main__':main()
