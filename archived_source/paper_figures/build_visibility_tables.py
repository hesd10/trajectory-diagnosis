#!/usr/bin/env python3
"""Build presentation tables from unchanged formal-test records. No model calls."""
from pathlib import Path
import csv, json, statistics, math, collections
P=Path(__file__).resolve().parent
F=P.parents[1]/'figures'
F.mkdir(exist_ok=True)
def read(name):return list(csv.DictReader((P/name).open(encoding='utf-8-sig')))
agg={(r['group'],r['stratum'],r['method']):r for r in read('all_three_main_and_strata.csv')}
tr=read('all_three_tasks.csv'); ex=read('all_three_executions.csv'); events=read('all_events.csv')
methods=['direct','reflect','v21_fixed_post']
labels={'direct':'Direct','reflect':'REFLECT-adapted','v21_fixed_post':'Ours'}
# Independently reproduce every per-task value from locked event judgments.
by=collections.defaultdict(list); meta={}
for r in events:
 meta[r['case_id']]=(r['task'],r['group'],r['stratum'])
 if r['dimension'] in ('MAIN','LOCAL') and r['common_assessable'].lower()=='true':
  by[r['task'],r['method'],r['dimension'],r['case_id']].append(r['status']=='FULL')
taskvals=collections.defaultdict(list)
for (t,m,d,c),v in by.items():taskvals[t,m,d].append(statistics.mean(v))
vals={k:statistics.mean(v) for k,v in taskvals.items()}
for r in tr:assert math.isclose(vals[r['task'],r['method'],r['dimension']],float(r['coverage']),abs_tol=1e-12)
assert len(meta)==193 and len({x[0] for x in meta.values()})==44
scope=[]
for g in ['ID','OOD','ALL']:
 a=agg[g,'ALL','direct']; n_tasks=24 if g!='ALL' else 48
 scope.append({'group':g,'collected_tasks':n_tasks,'collected_runs':n_tasks*6,'failure_tasks':int(a['MAIN_applicable_Task']),'failures':int(a['completed_executions']),'MAIN_events':int(a['MAIN_denominator']),'LOCAL_events':int(a['LOCAL_denominator'])})
assert sum(r['failures'] for r in scope[:2])==193
head=r'''\begin{table}[htbp]\centering\small
\caption{\textbf{Formal evaluation scope on RoboCasa365.} Six fresh seeds per task yield 288 executions. We evaluate all 193 valid failures; the remaining 95 runs succeed. Event counts refer to assessable reference events.}\label{tab:scope193}
\setlength{\tabcolsep}{5pt}\renewcommand{\arraystretch}{1.12}
\begin{tabularx}{\linewidth}{@{}Xrrrrrr@{}}\toprule
& \multicolumn{2}{c}{Collected} & \multicolumn{2}{c}{Evaluated failures} & \multicolumn{2}{c}{Reference events}\\
\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}
Split & Tasks & Runs & Tasks & Trajectories & MAIN & LOCAL\\\midrule
'''
lines=[]
for r in scope:
 if r['group']=='ALL':lines.append(r'\midrule')
 lines.append(' & '.join(map(str,[r['group'] if r['group']!='ALL' else 'Total',r['collected_tasks'],r['collected_runs'],r['failure_tasks'],r['failures'],r['MAIN_events'],r['LOCAL_events']]))+r'\\')
(F/'scope193.tex').write_text(head+'\n'.join(lines)+'\n'+r'\bottomrule\end{tabularx}\end{table}'+'\n')
head=r'''\begin{table}[htbp]\centering\small
\caption{\textbf{Coverage across all three RoboCasa task categories.} Values are task-equal FULL coverage (\%). Atomic tasks test individual operations; the composite categories combine operations. These categories each contain both ID and OOD tasks.}\label{tab:strata193}
\setlength{\tabcolsep}{4pt}\renewcommand{\arraystretch}{1.12}
\begin{tabularx}{\linewidth}{@{}Xrrrrrr@{}}\toprule
& \multicolumn{2}{c}{Atomic} & \multicolumn{2}{c}{Composite-Seen} & \multicolumn{2}{c}{Composite-Unseen}\\
& \multicolumn{2}{c}{13 tasks, 37 failures} & \multicolumn{2}{c}{15 tasks, 66 failures} & \multicolumn{2}{c}{16 tasks, 90 failures}\\
\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}
Method & MAIN & LOCAL & MAIN & LOCAL & MAIN & LOCAL\\\midrule
'''
lines=[]
for m in methods:
 nums=[]
 for s in ['atomic','composite_seen','composite_unseen']:
  for d in ['MAIN','LOCAL']:
   val=float(agg['ALL',s,m][d+'_Task_equal']); top=max(float(agg['ALL',s,n][d+'_Task_equal']) for n in methods)
   text=f'{100*val:.2f}'
   nums.append(r'\textbf{'+text+'}' if abs(val-top)<1e-12 else text)
 lines.append(' & '.join([labels[m]]+nums)+r'\\')
(F/'strata193.tex').write_text(head+'\n'.join(lines)+'\n'+r'\bottomrule\end{tabularx}\end{table}'+'\n')
v1=agg['ALL','ALL','v1_fixed_post'];pre=agg['ALL','ALL','v21_fixed_pre'];post=agg['ALL','ALL','v21_fixed_post']
rows=[('MAIN coverage (\\%)',f"{100*float(v1['MAIN_Task_equal']):.2f}",f"{100*float(pre['MAIN_Task_equal']):.2f}",f"{100*float(post['MAIN_Task_equal']):.2f}",'0.00 pp'),
('LOCAL coverage (\\%)',f"{100*float(v1['LOCAL_Task_equal']):.2f}",f"{100*float(pre['LOCAL_Task_equal']):.2f}",f"{100*float(post['LOCAL_Task_equal']):.2f}",f"+{100*(float(post['LOCAL_Task_equal'])-float(pre['LOCAL_Task_equal'])):.2f} pp"),
('Fully described LOCAL events',v1['LOCAL_FULL']+'/428',pre['LOCAL_FULL']+'/428',post['LOCAL_FULL']+'/428','4 more'),
('Trajectories with key factual errors',v1['CONTRADICTED_executions']+'/193',pre['CONTRADICTED_executions']+'/193',post['CONTRADICTED_executions']+'/193','Unchanged'),
('Trajectories with unsupported definite claims',v1['UNSUPPORTED_DEFINITE_executions']+'/193',pre['UNSUPPORTED_DEFINITE_executions']+'/193',post['UNSUPPORTED_DEFINITE_executions']+'/193','5 fewer')]
head=r'''\begin{table}[htbp]\centering\small
\caption{\textbf{Workflow design comparison and L4 ablation on 193 trajectories.} All configurations use the same fixed evidence. V1 is the earlier complete workflow; our two outputs share L1--L3 and differ only in L4. Coverage is task-equal; event and trajectory rows are counts. pp denotes percentage points.}\label{tab:l4ablation193}
\setlength{\tabcolsep}{4pt}\renewcommand{\arraystretch}{1.12}
\begin{tabularx}{\linewidth}{@{}Xrrrr@{}}\toprule
Measure & Earlier V1 & \shortstack{Ours\\w/o L4} & Ours & L4 change\\\midrule
'''
(F/'l4ablation193.tex').write_text(head+'\n'.join(' & '.join(r)+r'\\' for r in rows)+'\n'+r'\bottomrule\end{tabularx}\end{table}'+'\n')
# Task table: select all formal tasks, in fixed alphabetical order within the registered split.
tasks={t:(g,s) for t,g,s in meta.values()}
ncase=collections.Counter(t for t,g,s in meta.values())
head=r'''\begin{table}[H]\centering\fontsize{9}{10}\selectfont
\caption{\textbf{All 44 formal-test tasks.} $n$ counts evaluated failure trajectories. MAIN and LOCAL are per-task FULL coverage (\%), averaging over applicable executions. D: Direct; R: REFLECT-adapted; O: ours. Bold marks the highest value, including ties, within each task and metric.}\label{tab:alltasks193}
\setlength{\tabcolsep}{4.5pt}\renewcommand{\arraystretch}{1.0}
\begin{tabularx}{\linewidth}{@{}Xrrrrrrr@{}}\toprule
& & \multicolumn{3}{c}{MAIN} & \multicolumn{3}{c}{LOCAL}\\
\cmidrule(lr){3-5}\cmidrule(lr){6-8}
Task & $n$ & D & R & O & D & R & O\\\midrule
'''
lines=[]; taskrecords=[]
for g in ['ID','OOD']:
 ts=sorted(t for t,(group,s) in tasks.items() if group==g)
 if g=='OOD':lines.append(r'\midrule')
 lines.append(r'\multicolumn{8}{l}{\textbf{'+g+f': {len(ts)} tasks'+r'}}\\[2pt]')
 for t in ts:
  nums=[];record={'task':t,'group':g,'failures':ncase[t]}
  for d in ['MAIN','LOCAL']:
   top=max(vals[t,m,d] for m in methods)
   for m in methods:
    val=vals[t,m,d];text=f'{100*val:.2f}';record[d+'_'+m]=100*val
    nums.append(r'\textbf{'+text+'}' if abs(val-top)<1e-12 else text)
  lines.append(' & '.join([t,str(ncase[t])]+nums)+r'\\')
  taskrecords.append(record)
wtl={}
for d in ['MAIN','LOCAL']:
 diffs=[vals[t,'v21_fixed_post',d]-vals[t,'direct',d] for t in tasks]
 wtl[d]={'win':sum(x>1e-12 for x in diffs),'tie':sum(abs(x)<=1e-12 for x in diffs),'loss':sum(x< -1e-12 for x in diffs)}
assert wtl=={'MAIN':{'win':21,'tie':20,'loss':3},'LOCAL':{'win':27,'tie':14,'loss':3}}
lines.append(r'\midrule')
lines.append(r'\multicolumn{8}{@{}l@{}}{\textbf{Ours vs. Direct (win / tie / loss):} MAIN 21 / 20 / 3; LOCAL 27 / 14 / 3.}\\')
(F/'alltasks193.tex').write_text(head+'\n'.join(lines)+'\n'+r'\bottomrule\end{tabularx}\end{table}'+'\n')
(P/'visibility_table_audit.json').write_text(json.dumps({'source':'Locked all_events.csv, all_three_main_and_strata.csv and all_three_tasks.csv','per_task_rows_verified':len(tr),'scope':scope,'all_tasks':taskrecords,'workflow_and_L4_comparison':rows,'ours_minus_V1_pp':{d:100*(float(post[d+'_Task_equal'])-float(v1[d+'_Task_equal'])) for d in ['MAIN','LOCAL']},'ours_vs_direct_task_WTL':wtl,'unchanged_scores':True},indent=2)+'\n')
print('Verified all 440 per-task values; built scope, category, L4 and 44-task tables.')
