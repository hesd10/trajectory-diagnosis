"""Post-lock offline summary. No further model work or packaging side effects."""
import csv,collections,json
from run_v2 import H,ROOT,RUN,CASES,read,put,sha,generation_path
import report_v22 as report
NAMES={'direct':'Direct','reflect':'REFLECT-adapted','v21_fixed':'V2.1固定','old_active':'V2.1主动','new_fixed':'V2.2固定','new_active':'V2.2主动'}
def rows(n):
 with (H/'summary_development8'/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def main():
 assert set(read(H/'ANONYMOUS_COMPLETE_development8.json')['locks'])==set(CASES)
 if not (H/'summary_development8').exists():report.main('development8')
 events=rows('EVENT_SCORES.csv');table=rows('MAIN_TABLE.csv');pairs=rows('PAIRED_DIFFERENCES.csv');old=rows('HISTORICAL_REVIEW_DIFFERENCES.csv')
 lookup={(r['case'],r['method'],r['event_id']):r for r in events};trans=[]
 for after,before in [('old_active','v21_fixed'),('new_active','new_fixed'),('v21_fixed','direct'),('v21_fixed','reflect'),('v21_fixed','new_fixed')]:
  for r in [x for x in events if x['method']==after]:
   b=lookup[r['case'],before,r['event_id']]
   if b['status']!=r['status']:trans.append({'case':r['case'],'event':r['event_id'],'dimension':r['dimension'],'comparison':after+' - '+before,'before':b['status'],'after':r['status'],'common_assessable':r['common_assessable'],'before_excerpt':b['excerpt'],'after_excerpt':r['excerpt'],'before_locations':b['locations'],'after_locations':r['locations'],'before_reason':b['reason'],'after_reason':r['reason']})
 report.csvout(H/'summary_development8/EVENT_TRANSITIONS.csv',trans)
 issues=[];evidence=[]
 entries={e['case_id']:e for e in read(H/'DEVELOPMENT_MANIFEST.json')['cases']}
 for c in CASES:
  d=read(H/'scores'/f'{c}.json')
  if d['protocol_issues']:issues.append({'case':c,'issues':d['protocol_issues']})
  e=entries[c];mode_data={}
  for m,p in [('v21_fixed',generation_path(c,'fixed')),('old_active',ROOT/e['comparison_active']['path']),('new_fixed',ROOT/e['v22_paths']['fixed']['path']),('new_active',ROOT/e['v22_paths']['active']['path'])]:
   post=read(p/'POST_L4.json');counts=collections.Counter(t['operation'] for q in post['question_ledger'].values() for t in q['tools'])
   extra={k:v for k,v in post['delivered_evidence'].items() if v.get('origin')!='common_initial_package'}
   if m in ['v21_fixed','new_fixed']:assert not extra and set(counts)<={'base_records'}
   mode_data[m]={'source':str(p.relative_to(ROOT)),'input_receipt_sha256':sha(p/'INPUT_RECEIPT.json'),'tool_counts':dict(counts),'supplemental_ids':list(extra),'revisions':post['stages']['L4']['revisions']}
  assert read(generation_path(c,'fixed')/'INPUT_RECEIPT.json')==read(ROOT/e['comparison_active']['path']/'INPUT_RECEIPT.json')
  evidence.append({'case':c,'modes':mode_data})
 put(H/'EVIDENCE_DIFFERENCES.json',evidence);put(H/'REFERENCE_ISSUES.json',issues)
 cost=report.cost();put(H/'COST_FINAL.json',cost)
 from exit_check import terminal_check
 put(H/'BACKGROUND_EXIT_CHECK.json',terminal_check())
 text=['# V2.1固定补测：八例六方同轮比较','',
 '8条新V2.1固定L1–L4和8份六方评审已锁定，其他五种诊断复用。全部语义结果为方法名隐藏AI审阅，不是人工Gold。本轮8个execution、8个Task；与SharedDraft四例平均值不混用。','',
 '|方法|MAIN FULL/可判|MAIN Task等权|LOCAL FULL/可判|LOCAL Task等权|关键事实错误案例|无依据确定断言案例|未决事件判断/疑似错误|',
 '|---|---:|---:|---:|---:|---:|---:|---:|']
 errs=read(H/'summary_development8/CRITICAL_ERRORS.json')
 for m,name in NAMES.items():
  a=next(r for r in table if r['subset']=='ALL' and r['method']==m and r['dimension']=='MAIN');b=next(r for r in table if r['subset']=='ALL' and r['method']==m and r['dimension']=='LOCAL')
  u=sum(r['method']==m and r['status']=='UNRESOLVED' for r in events);ue=sum(r['method']==m and r['kind']=='UNRESOLVED' for r in errs)
  text.append(f"|{name}|{a['FULL']}/{a['denominator']}|{float(a['task_equal_FULL_percent']):.2f}%|{b['FULL']}/{b['denominator']}|{float(b['task_equal_FULL_percent']):.2f}%|{a['fact_error_cases']}/8|{a['unsupported_cases']}/8|{u}/{ue}|")
 text+=['','## 配对差值（百分点）','']
 for r in pairs:
  if r['subset']=='ALL':text.append(f"- {r['dimension']} / {r['comparison']}: {float(r['difference_pp']):+.4f}，Task={r['tasks']}。")
 text+=['','## 限制与成本','',
 'Q135-K12 BOUNDARY依照本轮事先冻结的旁表对六方共同UNRESOLVED，原参考正文不改，MAIN/LOCAL分母不变；依赖同一未决身份/支撑问题的疑似断言另列。其他新争议见REFERENCE_ISSUES.json。',
 f"旧五份内容未变而本轮事件标签变化{sum(r['changed']=='True' for r in old)}项，见HISTORICAL_REVIEW_DIFFERENCES.csv；这是评审波动或本轮预先声明的未决处置，不是方法生成改善。",
 '固定/主动各自独立生成，不能排除生成随机性。相同初始包含原始记录与工具视图，权限差别在包外补查；实际取证见EVIDENCE_DIFFERENCES.json，送达不等于理解。',
 f"新增已知{cost['known_total_tokens']:,} tokens，生成{cost['phase_known_tokens'].get('generation',0):,}、评分{cost['phase_known_tokens'].get('score',0):,}；缺回执{len(cost['unknown_usage_threads'])}个Thread。cached input/reasoning均为总量组成，不重复加总。旧五种生成成本另见COST_ESTIMATE.json中历史账本，未算作本轮新增。协调者/工程审查未由实验回执计量。",
 '本轮保持V2.1候选身份，停止派发；不扩样、不调优、不修改论文。逐项关系与增益/回退的协调者说明在锁定后追加，不重新评分。']
 (H/'RESULTS.md').write_text('\n'.join(text)+'\n',encoding='utf-8')
 (H/'INDEX.md').write_text('# 阅读入口\n\nRESULTS.md：统一六方本轮结果与成本。\nsummary_development8：逐事件、逐Task、分类、差值、旧标签变化及错误/修订。\nSOURCE_BINDINGS.json：真实六方来源（新固定独立生成）。\nKNOWN_REFERENCE_DISPOSITION.json：事先冻结的Q135-K12共同未决及来源。\nengineering：独立工程检查、版本差异与退出核对。\n匿名原始评审、阶段输出及证据访问在run目录；原视频只引用。\n',encoding='utf-8')
 put(H/'SUMMARY_COMPLETE.json',{'cases':CASES,'new_generation':8,'reviews':8,'no_more_dispatch':True,'known_reference_pending':['Q135-K12']})
if __name__=='__main__':main()
