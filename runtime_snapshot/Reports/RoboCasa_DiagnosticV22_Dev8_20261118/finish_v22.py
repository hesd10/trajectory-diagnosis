"""Offline post-lock export only. No model entry point or automatic next experiment."""
import csv,json,pathlib,collections,datetime,hashlib
from run_v2 import H,ROOT,RUN,read,put,sha,verify_lock,generation_path,CASES
import report_v22
NAMES={'direct':'Direct','reflect':'REFLECT-adapted','old_active':'V2.1 主动','new_fixed':'V2.2 固定','new_active':'V2.2 主动'}
def records(name):
 with (H/'summary_development8'/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def main():
 marker=read(H/'ANONYMOUS_COMPLETE_development8.json');assert set(marker['locks'])==set(CASES)
 for c,h in marker['locks'].items():assert sha(H/'scores'/f'{c}.lock.json')==h
 if not (H/'summary_development8').exists():report_v22.main('development8')
 table=records('MAIN_TABLE.csv');pairs=records('PAIRED_DIFFERENCES.csv');events=records('EVENT_SCORES.csv');oldchanges=records('HISTORICAL_REVIEW_DIFFERENCES.csv')
 usage=report_v22.cost();put(H/'COST_FINAL.json',usage)
 lookup={(r['case'],r['method'],r['event_id']):r for r in events};transitions=[]
 for c in CASES:
  for method in ['direct','reflect','old_active','new_fixed']:
   for r in [r for r in events if r['case']==c and r['method']=='new_active']:
    prev=lookup[c,method,r['event_id']]
    if (prev['status']=='FULL')!=(r['status']=='FULL'):
     transitions.append({'case':c,'dimension':r['dimension'],'event':r['event_id'],'comparison':'new_active - '+method,'before':prev['status'],'after':r['status'],'old_excerpt':prev['excerpt'],'new_excerpt':r['excerpt'],'old_location':prev['locations'],'new_location':r['locations'],'old_reason':prev['reason'],'new_reason':r['reason'],'common_assessable':r['common_assessable']})
 report_v22.csvout(H/'summary_development8/FULL_TRANSITIONS.csv',transitions)
 evidence=[];issues=[]
 for c in CASES:
  score=read(H/'scores'/f'{c}.json')
  if score['protocol_issues']:issues.append({'case':c,'issues':score['protocol_issues']})
  modes={}
  for mode in ['fixed','active']:
   p=generation_path(c,mode);d=read(p/'POST_L4.json');base=read(p/'INPUT_RECEIPT.json')
   counts=collections.Counter(t['operation'] for q in d['question_ledger'].values() for t in q['tools'])
   extras={k:v for k,v in d['delivered_evidence'].items() if v.get('origin')!='common_initial_package'}
   if mode=='fixed':assert not extras and set(counts)<= {'base_records'},'Fixed-path delivery escaped base'
   modes[mode]={'path':str(p.relative_to(ROOT)),'input_receipt':base,'tool_counts':dict(counts),'supplemental_ids':list(extras),'supplemental_image_hashes':sorted({r['payload_sha256'] for r in extras.values() if r['kind'] in ['video_frame','state_image']}),'question_count':len(d['question_ledger'])}
  assert modes['fixed']['input_receipt']==modes['active']['input_receipt'],'Mode initial material differs'
  evidence.append({'case':c,'modes':modes})
 put(H/'EVIDENCE_DIFFERENCES.json',evidence);put(H/'REFERENCE_ISSUES.json',issues)
 # Terminal/cost are distinct: unknown usage alone is not missing completion.
 receipts=[]
 for p in RUN.glob('*/*/attempt_*/EXECUTION.json'):
  out=p.parent;ex=read(p);px=out/'PROCESS_EXIT.json'
  assert px.exists() and read(px).get('exited') is True,'Missing process-exit receipt'
  assert not ex.get('unresolved_active_turn'),'Unknown in-flight request'
  receipts.append({'attempt':str(out.relative_to(ROOT)),'execution_sha256':sha(p),'process_exit':read(px)})
 put(H/'EXIT_RECEIPTS.json',receipts)
 from exit_check import terminal_check
 put(H/'BACKGROUND_EXIT_CHECK.json',terminal_check())
 rows=[r for r in table if r['subset']=='ALL'];lines=['# V2.2 八例开发回归结果','',
 '固定8例、16条新诊断及8份五方匿名AI审阅已锁定后汇总。历史Direct、REFLECT、V2.1与冻结参考复用；不属于随机样本或未见Task测试。所有语义判断为方法名隐藏的AI审阅，不是人工Gold。','',
 '|方法|MAIN FULL/可判|Task等权MAIN|LOCAL FULL/可判|Task等权LOCAL|事实错误案例|无依据确定断言案例|',
 '|---|---:|---:|---:|---:|---:|---:|']
 for m,n in NAMES.items():
  a=next(r for r in rows if r['method']==m and r['dimension']=='MAIN');b=next(r for r in rows if r['method']==m and r['dimension']=='LOCAL')
  def pct(r):return f"{float(r['task_equal_FULL_percent']):.2f}%" if r['task_equal_FULL_percent'] else 'N/A'
  lines.append(f"|{n}|{a['FULL']}/{a['denominator']}|{pct(a)}|{b['FULL']}/{b['denominator']}|{pct(b)}|{a['fact_error_cases']}/8|{a['unsupported_cases']}/8|")
 lines+=['','主动V2.2配对差值（百分点）：']
 for r in pairs:
  if r['subset']=='ALL':lines.append(f"- {r['dimension']}，{r['comparison']}：{float(r['difference_pp']):+.3f}；有效Task {r['tasks']}。")
 lines+=['',f"参考/协议提示 {len(issues)} 例，详见REFERENCE_ISSUES.json；共同未决逐项保留，不作方法错误或零分。",
 f"旧三份未改变报告有 {sum(r['changed']=='True' for r in oldchanges)} 项标签与上轮不同，见HISTORICAL_REVIEW_DIFFERENCES.csv；重评分差异不是诊断能力改善。",
 'MAIN +5pp、LOCAL +8pp研发目标保留；8例目的选例均值不能替代原24例或未来独立验证。没有得分导向的重生成或改变参考。','',
 f"已知新增用量 {usage['known_total_tokens']:,} tokens；生成 {usage['phase_known_tokens'].get('generation',0):,}、评审 {usage['phase_known_tokens'].get('score',0):,}；缺回执Thread {len(usage['unknown_usage_threads'])}。阶段内累计耗时 {sum(usage['stage_execution_elapsed_s'].values())/3600:.2f} 小时（含工具/服务等待）。缓存输入与推理输出已包含，不重复相加；历史复用成本和未计量协调者工作不算新增实验回执。",'',
 'MECHANISM_REVIEW.md区分已识别后丢失、初稿未表达、反馈对照不充分及来源升级。EVIDENCE_DIFFERENCES.json记录固定/主动实际查询和补充图像差异，送达不等于理解。EVIDENCE_CHAINS.md保留阶段链与评委原理由，不以检查字段存在宣称机制已修复。','',
    '本轮到此停止；不启动172重跑、正式新轨迹、机器人或下一版本。最终版本建议须结合逐项回退/新错误和阶段原文，不只依据平均覆盖率。']
 (H/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 # Keep gains AND regressions before any coordinator synthesis, no new judging.
 chosen=[]
 for direction in ['regression','gain']:
  for r in transitions:
   if r['comparison']!='new_active - old_active':continue
   if (r['before']=='FULL') != (direction=='regression'):continue
   if r['case'] not in chosen:chosen.append(r['case'])
   if len(chosen)>= (2 if direction=='regression' else 4):break
 for c in CASES:
  if len(chosen)>=4:break
  if c not in chosen:chosen.append(c)
 text=['# 阶段证据链原文定位','以下为原始阶段检查/修订与同场评分依据，并非新增协调者评分。原文、查询和反证见run目录。']
 for c in chosen[:4]:
  d=read(generation_path(c,'active')/'POST_L4.json')
  text+=['','## '+c,'来源：'+str(generation_path(c,'active').relative_to(ROOT))]
  for stage,key in [('L2','phase_checks'),('L4','omission_checks')]:
   checks=[r for r in d['stages'][stage][key] if r['scope'] in ['relation_retention','consequential_conflicts','source_strength']]
   text+=['### '+stage,'```json',json.dumps(checks,ensure_ascii=False,indent=2),'```']
  text+=['L4明确修订：','```json',json.dumps(d['stages']['L4']['revisions'],ensure_ascii=False,indent=2),'```']
  for r in transitions:
   if r['case']==c and r['comparison']=='new_active - old_active':text+=['```json',json.dumps(r,ensure_ascii=False,indent=2),'```']
 (H/'EVIDENCE_CHAINS.md').write_text('\n'.join(text),encoding='utf-8')
 (H/'INDEX.md').write_text('# 阅读入口\n\nRESULTS.md：五方结果、限制和成本。\nMECHANISM_REVIEW.md：172例索引与8例定向原文核查。\nsummary_development8：逐事件/Task/分类差值、旧标签变化、错误和修订。\nengineering：修复、独立检查与源码差异。\ninputs/private/hash：匿名输入、协调者映射和来源核验；勿将整个包交给新的盲评会话。\nrun：原始阶段、工具、终态和实际用量；大视频只引用，不重复打包。\n',encoding='utf-8')
 import package_v22
 package_v22.main()
 put(H/'EXPORT_COMPLETE.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'no_new_dispatch':True,'model_exit_receipts_checked':True})
 (H/'PROGRESS.md').write_text('固定8例：16/16诊断路径、8/8匿名评审已锁定，离线导出完成。没有后续模型派发；控制器完成返回后退出。见RESULTS.md与DELIVERY.json。\n',encoding='utf-8')
if __name__=='__main__':main()
