"""Reuse Stage2's execution -> Task calculation; add Stage3 and deduplicate cost."""
from pathlib import Path
import json,csv,hashlib,importlib.util
S=Path(__file__).resolve().parent;H=S.parent
spec=importlib.util.spec_from_file_location('frozen_stage2_aggregation',H/'stage2_20261123/cumulative.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def put(p,x):
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def report(path,title,tables,pairs,sels):
 lines=['# '+title,'','所有语义判断为方法名隐藏的AI审阅。execution内覆盖率→同Task所有适用execution平均→Task等权；未决共同排除，LOCAL不适用不计零。','', '|组别|输出|MAIN FULL/可判|MAIN Task等权|LOCAL FULL/可判|LOCAL Task等权|事实错误案例|无依据确定断言案例|','|---|---|---:|---:|---:|---:|---:|---:|']
 fmt=lambda x:'N/A' if x is None else f'{100*x:.2f}%'
 for r in tables:
  if r['stratum']=='ALL':lines.append(f"|{r['group']}|{r['method']}|{r['MAIN_FULL']}/{r['MAIN_denominator']}|{fmt(r['MAIN_Task_equal'])}|{r['LOCAL_FULL']}/{r['LOCAL_denominator']}|{fmt(r['LOCAL_Task_equal'])}|{r['CONTRADICTED_executions']}/{r['completed_executions']}|{r['UNSUPPORTED_DEFINITE_executions']}/{r['completed_executions']}|")
 lines+=['','|组别|对照|维度|差值（百分点）|适用Task|预定目标|','|---|---|---|---:|---:|---|']
 for r in pairs:
  d='N/A' if r['difference_pp'] is None else f"{r['difference_pp']:+.4f}"
  lines.append(f"|{r['group']}|{r['comparison']}|{r['dimension']}|{d}|{r['applicable_tasks']}|{r['target_status']}|")
 lines+=['',f"纳入{sum(len(x['cases']) for x in sels)}条失败执行；采集清单包括{sum(len(x['all_collection_slots']) for x in sels)}个有效终态。成功轨迹不赋诊断分数。",'','三阶段同Task不作为新增独立Task；三类别、适用分母、未决、逐Task胜平负与下降项见FINAL_TABLES。保留主评分，复评不择优替换。','第三阶段在前两阶段成绩可见后获授权；固定Task/seed设计未变。当前正式测试到本批结束，不扩样、不改论文。']
 with path.open('x',encoding='utf-8') as f:f.write('\n'.join(lines)+'\n')
def main():
 stages=[H,H/'stage2_20261123',S];loaded=[m.load(p) for p in stages]
 out=S/'FINAL_TABLES';out.mkdir(exist_ok=False);(S/'cumulative_results').mkdir(exist_ok=False)
 ids=[]
 for es,_,_ in loaded:ids.extend(sorted({r['execution_id'] for r in es}))
 assert len(ids)==len(set(ids))
 assert sum(len(x[2]['all_collection_slots']) for x in loaded)==288
 all_es=[r for es,_,_ in loaded for r in es];all_errors=[r for _,errs,_ in loaded for r in errs]
 for label,es,errs,sels in [(f'stage{i+1}',*x[:2],[x[2]]) for i,x in enumerate(loaded)]+[('all_three',all_es,all_errors,[x[2] for x in loaded])]:
  tasks,tables,pairs,deltas=m.aggregate(es,errs)
  for n,rs in [('executions',es),('tasks',tasks),('main_and_strata',tables),('differences',pairs),('task_differences',deltas)]:m.csvwrite(out/(label+'_'+n+'.csv'),rs)
  put(out/(label+'_critical_errors.json'),errs)
  if label in ['stage3','all_three']:report(S/('STAGE3_RESULTS.md' if label=='stage3' else 'FINAL_THREE_STAGE_RESULTS.md'),'第三阶段结果' if label=='stage3' else '三阶段最终结果',tables,pairs,sels)
 events=[];revisions=[];repeats=[];costs=[];known={};missing=set();collection=[]
 for i,p in enumerate(stages,1):
  for row in m.rows(p/'final_results/events.csv'):events.append(dict(row,collection_stage=i))
  for n,target in [('revisions.json',revisions),('repeat_differences.json',repeats)]:
   x=m.read(p/'final_results'/n);target.append({'stage':i,'source':str(p/'final_results'/n),'records':x})
  c=m.read(p/'final_results/DIAGNOSIS_COST.json');costs.append({'stage':i,'cost':c})
  for r in c['threads']:
   if r['thread'] not in known or r['total_tokens']>known[r['thread']]['total_tokens']:known[r['thread']]=dict(r,collection_stage=i)
  missing.update(c['missing_receipt_threads'])
  src=p/'COLLECTION96_IDENTITY.json'
  if src.exists():collection.append({'stage':i,'source':str(src),'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'records':m.read(src)})
 m.csvwrite(out/'all_events.csv',events);put(out/'all_revisions.json',revisions);put(out/'all_repeat_disagreements.json',repeats)
 put(out/'COST_BY_STAGE.json',costs)
 put(out/'DIAGNOSIS_COST_UNIQUE_THREADS.json',{'known_total_tokens':sum(r['total_tokens'] for r in known.values()),'threads':list(known.values()),'missing_receipt_threads':sorted(missing-set(known)),'accounting':'Unique Thread maximum observed cumulative receipt; cached/reasoning subsets not added. Coordinator unmetered. Collection separate.'})
 put(out/'COLLECTION_COST_SOURCE_RECORDS.json',collection)
 put(S/'cumulative_results/INDEX.json',{'tables':'../FINAL_TABLES','scope':'all three fixed stages','unique_failed_executions':len(ids)})
 print('STAGE3_AND_FINAL_THREE_STAGE_TABLES_WRITTEN',len(ids))
if __name__=='__main__':main()
