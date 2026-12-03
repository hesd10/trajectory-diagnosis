"""Descriptive execution -> Task -> equal-Task aggregation, no inference."""
from pathlib import Path
import json,csv,statistics,collections,hashlib
S=Path(__file__).resolve().parent;H=S.parent
METHODS=['direct','reflect','v1_fixed_post','v21_fixed_pre','v21_fixed_post']
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def rows(p):
 if not p.exists():return []
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def csvwrite(p,rs):
 if not rs:return
 with p.open('x',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def avg(xs):return statistics.mean(xs) if xs else None
def aggregate(executions,errors):
 tasks=[];tables=[];pairs=[];taskdiff=[]
 for task in sorted({r['task'] for r in executions}):
  meta=next(r for r in executions if r['task']==task)
  for m in METHODS:
   for dim in ['MAIN','LOCAL']:
    es=[r for r in executions if r['task']==task and r['method']==m and r['dimension']==dim and r['coverage'] is not None]
    tasks.append({'task':task,'group':meta['group'],'stratum':meta['stratum'],'method':m,'dimension':dim,'executions':len(es),'coverage':avg([r['coverage'] for r in es])})
 for group in ['ALL','ID','OOD']:
  for st in ['ALL','atomic','composite_seen','composite_unseen']:
   scope=[r for r in executions if (group=='ALL' or r['group']==group) and (st=='ALL' or r['stratum']==st)]
   cases={r['case_id'] for r in scope}
   for m in METHODS:
    row={'group':group,'stratum':st,'method':m,'completed_executions':len(cases)}
    for dim in ['MAIN','LOCAL']:
     es=[r for r in scope if r['method']==m and r['dimension']==dim]
     ts=[r for r in tasks if r['method']==m and r['dimension']==dim and (group=='ALL' or r['group']==group) and (st=='ALL' or r['stratum']==st) and r['coverage'] is not None]
     row.update({dim+'_FULL':sum(r['full'] for r in es),dim+'_denominator':sum(r['assessable'] for r in es),dim+'_Task_equal':avg([r['coverage'] for r in ts]),dim+'_applicable_execution':sum(r['assessable']>0 for r in es),dim+'_applicable_Task':len(ts),dim+'_unresolved':sum(r['unresolved'] for r in es)})
    for kind in ['CONTRADICTED','UNSUPPORTED_DEFINITE','UNRESOLVED']:row[kind+'_executions']=len({e['case_id'] for e in errors if e['case_id'] in cases and e['method']==m and e['kind']==kind})
    tables.append(row)
  for baseline in ['direct','reflect','v1_fixed_post','v21_fixed_pre']:
   for dim in ['MAIN','LOCAL']:
    ds=[]
    for task in sorted({r['task'] for r in tasks if group=='ALL' or r['group']==group}):
     vals={r['method']:r['coverage'] for r in tasks if r['task']==task and r['dimension']==dim}
     if vals['v21_fixed_post'] is None or vals[baseline] is None:continue
     delta=100*(vals['v21_fixed_post']-vals[baseline]);ds.append(delta)
     taskdiff.append({'group':group,'task':task,'comparison':'v21_fixed_post - '+baseline,'dimension':dim,'difference_pp':delta})
    target=(5 if dim=='MAIN' else 8) if baseline in ['direct','reflect'] and group!='ALL' else None
    mean=avg(ds)
    pairs.append({'group':group,'comparison':'v21_fixed_post - '+baseline,'dimension':dim,'applicable_tasks':len(ds),'difference_pp':mean,'wins':sum(d>1e-10 for d in ds),'ties':sum(abs(d)<=1e-10 for d in ds),'losses':sum(d< -1e-10 for d in ds),'target_pp':target,'target_status':'N/A' if target is None else ('INSUFFICIENT_DATA' if mean is None else 'REACHED' if mean>=target else 'NOT_REACHED')})
 return tasks,tables,pairs,taskdiff
def load(stage):
 lock=read(stage/'ALL_ANONYMOUS_LOCKED.json')
 for name,h in lock['locks'].items():assert hashlib.sha256((stage/name).read_bytes()).hexdigest()==h
 selection=read(stage/'FINAL_SELECTION.json');identities={r['case_id']:r for r in selection['cases']}
 es=rows(stage/'final_results/executions.csv')
 for r in es:
  meta=identities[r['case_id']];assert (r['task'],r['group'],r['stratum'])==(meta['task'],meta['group'],meta['stratum'])
  for k in ['full','partial','missing','error','assessable','unresolved']:r[k]=int(r[k])
  r['coverage']=float(r['coverage']) if r['coverage']!='' else None
  assert r['coverage']==(r['full']/r['assessable'] if r['assessable'] else None)
  r['execution_id']=meta['execution_id'];r['stage']=selection['stage']
 assert len(es)==len(identities)*len(METHODS)*2
 return es,read(stage/'final_results/critical_errors.json'),selection
def report(path,title,tables,pairs,selections):
 lines=['# '+title,'', '全部语义判断为方法名隐藏的 AI 审阅。按 execution 内覆盖率、Task 内平均、Task 等权汇总；LOCAL 不适用不计零，未决项共同排除。', '', '|组别|输出|MAIN FULL/可判|MAIN Task等权|LOCAL FULL/可判|LOCAL Task等权|事实错误案例|无依据确定断言案例|','|---|---|---:|---:|---:|---:|---:|---:|']
 fmt=lambda x:'N/A' if x is None else f'{100*x:.2f}%'
 for r in tables:
  if r['stratum']!='ALL':continue
  lines.append(f"|{r['group']}|{r['method']}|{r['MAIN_FULL']}/{r['MAIN_denominator']}|{fmt(r['MAIN_Task_equal'])}|{r['LOCAL_FULL']}/{r['LOCAL_denominator']}|{fmt(r['LOCAL_Task_equal'])}|{r['CONTRADICTED_executions']}/{r['completed_executions']}|{r['UNSUPPORTED_DEFINITE_executions']}/{r['completed_executions']}|")
 lines+=['','|组别|对照|维度|差值（百分点）|适用Task|预定目标|','|---|---|---|---:|---:|---|']
 for r in pairs:
  v='N/A' if r['difference_pp'] is None else f"{r['difference_pp']:+.4f}"
  lines.append(f"|{r['group']}|{r['comparison']}|{r['dimension']}|{v}|{r['applicable_tasks']}|{r['target_status']}|")
 lines+=['','三类任务分层、全部逐Task下降项及胜平负见对应 CSV。阶段内和累计结论分开，累计不平均两个阶段的百分比。',f"本表纳入 {sum(len(x['cases']) for x in selections)} 条失败执行，采集清单保留全部 {sum(len(x['all_collection_slots']) for x in selections)} 个有效终态；成功执行不虚构诊断分数。",'','第二阶段续跑决定发生在第一阶段结果可见之后，见 AUTHORIZATION.txt 与 STAGE2_AUTHORIZATION.json。第三阶段未授权、未派发；本轮不修改论文。']
 with path.open('x',encoding='utf-8') as f:f.write('\n'.join(lines)+'\n')
def main():
 a,ea,sa=load(H);b,eb,sb=load(S)
 assert {r['execution_id'] for r in a}.isdisjoint({r['execution_id'] for r in b})
 out=S/'cumulative_results';out.mkdir(exist_ok=False)
 for label,es,errors,sels in [('stage2',b,eb,[sb]),('stage1_stage2',a+b,ea+eb,[sa,sb])]:
  tasks,tables,pairs,deltas=aggregate(es,errors)
  for n,rs in [('executions',es),('tasks',tasks),('main_and_strata',tables),('differences',pairs),('task_differences',deltas)]:csvwrite(out/(label+'_'+n+'.csv'),rs)
  report(S/('STAGE2_RESULTS.md' if label=='stage2' else 'CUMULATIVE_STAGE1_STAGE2_RESULTS.md'),'第二阶段结果' if label=='stage2' else '第一、二阶段累计结果',tables,pairs,sels)
 print('STAGE2_AND_CUMULATIVE_DESCRIPTIVE_TABLES_WRITTEN')
if __name__=='__main__':main()
