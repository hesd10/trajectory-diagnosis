"""Deterministic export after both anonymous scores have been locked; no model calls."""
import sys,pathlib,json,csv,io,collections,zipfile,hashlib
sys.dont_write_bytecode=True
import workflow as w
B=w.B;ROOT=w.ROOT;RUN=w.RUN
NAMES={'direct':'Direct','reflect':'REFLECT-adapted','fixed_pre':'固定 pre-L4','fixed_post':'固定 post-L4','active_pre':'主动 pre-L4','active_post':'主动 post-L4'}
def table(rows,fields):
 s=io.StringIO(newline='');x=csv.DictWriter(s,fields);x.writeheader();x.writerows(rows);return s.getvalue()
def md(s):return str(s).replace('|','\\|').replace('\n',' ')
def selected_out(cid,phase):
 if cid=='E10' and phase=='score' and (B/'RECOVERY_RESULT_INDEX.json').exists():return ROOT/w.read(B/'RECOVERY_RESULT_INDEX.json')['E10_score']
 return RUN/phase/cid/'attempt_01'
def context_usage(cid,phase,out):
 attempts=sorted((RUN/phase/cid).glob('attempt_*'));bythread={};elapsed=0;images=0;tools=0;failed_final_missing=0;nonmonotonic=False
 for p in attempts:
  w.verify_lock(p);u=w.read(p/'USAGE.json');o=w.read(p/'OUTCOME.json');elapsed+=o['elapsed_s']
  tools+=sum(1 for _ in (p/'ACCESS.jsonl').open(encoding='utf-8')) if (p/'ACCESS.jsonl').exists() else 0
  images+=sum(1 for _ in (p/'IMAGE_ACCESS.jsonl').open(encoding='utf-8')) if (p/'IMAGE_ACCESS.jsonl').exists() else 0
  if o['status']!='completed':failed_final_missing+=1
  for tid,receipt in u.get('threads',{}).items():
   total=receipt['total']
   if tid in bythread and total['totalTokens']<bythread[tid]['totalTokens']:nonmonotonic=True
   if tid not in bythread or total['totalTokens']>=bythread[tid]['totalTokens']:bythread[tid]=total
 assert len(bythread)<=1,'Recovery must retain one independent scoring context'
 total=next(iter(bythread.values())) if bythread else None
 return {'case_id':cid,'phase':phase,'threads':list(bythread),'input_tokens':total.get('inputTokens') if total else None,'cached_input_tokens':total.get('cachedInputTokens') if total else None,'output_tokens':total.get('outputTokens') if total else None,'reasoning_output_tokens':total.get('reasoningOutputTokens') if total else None,'total_tokens':total.get('totalTokens') if total else None,'failed_turn_final_usage_unknown':failed_final_missing,'nonmonotonic_receipt':nonmonotonic,'elapsed_s':elapsed,'status':w.read(out/'OUTCOME.json')['status'],'tool_requests':tools,'image_blocks':images,'source':str(out.relative_to(ROOT)),'attempts':[str(p.relative_to(ROOT)) for p in attempts],'usage_policy':'Latest/max observable cumulative receipt per unique Thread, never add original and resumed totals. Failed streaming tail may be unreceipted.'}
def main():
 assert (B/'ANONYMOUS_COMPLETION.json').exists(),'Do not unblind before both score locks'
 for rel,h in w.read(B/'ANONYMOUS_COMPLETION.json')['files'].items():assert w.sha(B/rel)==h
 w.verify_freeze();summary=[];events=[];errors=[];revisions=[];usage=[];sources={};percase=[]
 for cid in w.CASES:
  ref=w.read(B/'references'/f'{cid}.json');score=w.read(B/'scores'/f'{cid}.json');mapping=w.read(B/'private'/f'{cid}_mapping.json')['labels'];ev={e['event_id']:e for e in ref['events']}
  assert not ref['protocol_issues'] and not score['protocol_issues']
  for phase in ['reference','score']:
   out=selected_out(cid,phase);assert w.verify_lock(out)['status']=='COMPLETE';target=B/('references' if phase=='reference' else 'scores')/f'{cid}.json';w.verify_target(target,out)
   usage.append(context_usage(cid,phase,out))
  for s in score['scores']:
   e=ev[s['event_id']];events.append({'case_id':cid,'method':mapping[s['label']],'anonymous_label':s['label'],'event_id':s['event_id'],'dimension':e['dimension'],'status':s['status'],'reference_assessability':e['assessability'],'report_locations':json.dumps(s['report_locations'],ensure_ascii=False),'report_excerpt':s['report_excerpt'],'reason':s['reason'],'evidence':json.dumps(s['evidence'],ensure_ascii=False),'review_status':'AI_REVIEW_NOT_HUMAN_GOLD'})
  for label,method in mapping.items():
   for dim in ['MAIN','LOCAL','BOUNDARY']:
    ss=[s for s in score['scores'] if s['label']==label and ev[s['event_id']]['dimension']==dim];c=collections.Counter(s['status'] for s in ss);n=len(ss)-c['UNRESOLVED']
    summary.append({'case_id':cid,'method':method,'dimension':dim,'assessable':n,'FULL':c['FULL'],'PARTIAL':c['PARTIAL'],'MISSING':c['MISSING'],'ERROR':c['ERROR'],'UNRESOLVED':c['UNRESOLVED'],'full_rate':c['FULL']/n if n else 'N/A'})
  for e in score['critical_errors']:errors.append({'case_id':cid,'method':mapping[e['label']],**e})
  for r in score['revisions']:revisions.append({'case_id':cid,'before_method':mapping[r['before_label']],'after_method':mapping[r['after_label']],**r})
  lines=[f'# {cid}：参考修订与 AI 评分','', '原始匿名判断已锁定；以下方法对应仅在全部评分完成后恢复。旧参考、旧分数不覆盖。','', '## 旧项映射','', '| 旧ID | 动作 | 新ID | 理由 |','|---|---|---|---|']
  for x in ref['old_mapping']:lines.append(f"| {x['old_id']} | {x['action']} | {', '.join(x['new_ids'])} | {md(x['reason'])} |")
  lines+=['','## 新事件及逐输出结果','']
  for e in ref['events']:
   lines += [f"### {e['event_id']} / {e['dimension']} / {e['assessability']}",'',e['core_event'],'','必要成分：'+ '; '.join(e['necessary_components']),'','辅助证据（不要求复述）：'+ '; '.join(e['auxiliary_evidence']),'','重要性：'+e['importance'],'','证据：'+ '; '.join(e['evidence']),'','时间域：'+e['time_scope'],'','| 输出 | 状态 | 原文位置／摘录 | 理由 |','|---|---|---|---|']
   for s in score['scores']:
    if s['event_id']==e['event_id']:lines.append(f"| {NAMES[mapping[s['label']]]} ({s['label']}) | {s['status']} | {md('; '.join(s['report_locations'])+' '+s['report_excerpt'])} | {md(s['reason'])} |")
   lines.append('')
  lines+=['## 关键错误（非逐句断言审计）','']
  for e in [x for x in errors if x['case_id']==cid]:lines += [f"- {NAMES[e['method']]} / {e['error_id']} / {e['kind']}: {e['assertion']}", '  '+ '; '.join(e['report_locations'])+'；'+e['impact']+'；'+e['reason']+'；证据：'+'; '.join(e['evidence'])]
  if not score['critical_errors']:lines.append('本轮未登记已核实关键错误；这不证明报告不存在任何错误。')
  lines+=['','## L4变化','']
  for r in [x for x in revisions if x['case_id']==cid]:lines += [f"- {NAMES[r['before_method']]} → {NAMES[r['after_method']]} / {r['type']}: {r['reason']}",'  初始：'+r['earlier_statement_location']+'；增量：'+r['revision_location']+'；后续证据：'+r['later_evidence']+'；触发：'+r['trigger']]
  lines+=['','## 限制','']+['- '+x for x in ref['limitations']+score['limitations']]
  w.write(B/f'{cid}_RESULTS.md','\n'.join(lines));percase.append(cid)
 w.write(B/'EVENT_SCORES.csv',table(events,list(events[0])))
 w.write(B/'SIX_OUTPUT_RESULTS.csv',table(summary,list(summary[0])))
 w.put(B/'CRITICAL_ERRORS.json',errors);w.put(B/'L4_REVISIONS.json',revisions);w.put(B/'COSTS.json',usage)
 combined=[]
 for method in w.materials.METHODS:
  for dim in ['MAIN','LOCAL','BOUNDARY']:
   rr=[r for r in summary if r['method']==method and r['dimension']==dim];valid=[r for r in rr if r['full_rate']!='N/A']
   combined.append({'method':method,'dimension':dim,'applicable_cases':len(valid),'mean_case_full_rate':sum(r['full_rate'] for r in valid)/len(valid) if valid else 'N/A',**{k:sum(r[k] for r in rr) for k in ['assessable','FULL','PARTIAL','MISSING','ERROR','UNRESOLVED']}})
 w.write(B/'TWO_CASE_RESULTS.csv',table(combined,list(combined[0])))
 lines=['# 关键过程评价：两例开发验证','', '语义判断均为方法名隐藏的 AI 审阅，不是人工 Gold。仅E06/E10；不作总体排名、显著性或加权总分。新旧指标必要成分和分母不同，不能把重新评分变化称为诊断能力改善。','', '## 逐例六行','', '| Case | 方法 | 主要过程 FULL/可判 | 局部 FULL/可判 | 边界 FULL/可判 | 关键错误：反驳/无依据确定/未决 |','|---|---|---|---|---|---|']
 for cid in w.CASES:
  for method in w.materials.METHODS:
   rr={r['dimension']:r for r in summary if r['case_id']==cid and r['method']==method};counts=collections.Counter(e['kind'] for e in errors if e['case_id']==cid and e['method']==method)
   def frac(dim):
    r=rr[dim]
    return f"{r['FULL']}/{r['assessable']}" if r['assessable'] else (f"0可判；{r['UNRESOLVED']}未决" if r['UNRESOLVED'] else 'N/A')
   lines.append(f"| {cid} | {NAMES[method]} | {frac('MAIN')} | {frac('LOCAL')} | {frac('BOUNDARY')} | {counts['CONTRADICTED']}/{counts['UNSUPPORTED_DEFINITE']}/{counts['UNRESOLVED']} |")
 lines+=['','每项PARTIAL/MISSING/ERROR/UNRESOLVED见SIX_OUTPUT_RESULTS.csv；原文、证据、理由及旧项映射见各例RESULTS。','', '## 含关键错误的案例数','', '| 方法 | 至少一条已核实关键错误/完成案例 | 含未决错误案例 |','|---|---|---|']
 for method in w.materials.METHODS:
  bad={e['case_id'] for e in errors if e['method']==method and e['kind']!='UNRESOLVED'};pending={e['case_id'] for e in errors if e['method']==method and e['kind']=='UNRESOLVED'}
  lines.append(f"| {NAMES[method]} | {len(bad)}/2 | {len(pending)}/2 |")
 lines+=['','## 本轮成本（不含历史诊断生成）','', '| 阶段 | 已知 total tokens | 无任何回执的上下文 | 活跃秒数 | 24例按两例平均外推 tokens / 小时 |','|---|---|---|---|---|']
 ranges_text=[]
 for phase in ['reference','score']:
  rr=[u for u in usage if u['phase']==phase];known=sum(u['total_tokens'] or 0 for u in rr);missing=sum(u['total_tokens'] is None for u in rr);elapsed=sum(u['elapsed_s'] for u in rr)
  est='UNKNOWN' if missing else f'{known*12:,} / {elapsed*12/3600:.2f}'
  lines.append(f"| {phase} | {known:,} | {missing} | {elapsed:.1f} | {est} |")
  values=[u['total_tokens'] for u in rr if u['total_tokens'] is not None]
  if len(values)==2:ranges_text.append(f'{phase} 按观测单例最小/最大外推24例：{min(values)*24:,}–{max(values)*24:,} tokens；这是两例成本情景范围，非置信区间。')
 lines+=['']+ranges_text
 known=sum(u['total_tokens'] or 0 for u in usage);missing=sum(u['total_tokens'] is None for u in usage)
 exit_path=RUN/('RECOVERY_EXIT.json' if (RUN/'RECOVERY_EXIT.json').exists() else 'CONTROLLER_EXIT.json')
 start=w.read(RUN/'CONTROLLER_START.json')['utc'];end=w.read(exit_path)['utc'];wall=(w.datetime.datetime.fromisoformat(end)-w.datetime.datetime.fromisoformat(start)).total_seconds()
 lines+=['',f'两例已知合计 {known:,} tokens，完全无用量回执的上下文 {missing} 个；四会话活跃时间 {sum(u["elapsed_s"] for u in usage)/60:.2f} 分钟，批次实际墙钟 {wall/60:.2f} 分钟（不含派发前工程准备）。']
 failed_unknown=sum(u['failed_turn_final_usage_unknown'] for u in usage)
 if failed_unknown:lines+=['',f'另有 {failed_unknown} 条服务失败Turn的最终流式生成用量没有回执，增量为UNKNOWN；前述已知总量不是精确总消耗。E10在同一评分Thread续接，原失败Attempt保留，累计回执未重复相加。24例外推数仅基于已知用量，未回执增量不填0。']
 lines+=['','累计输入包含缓存重读；cached input和reasoning是组成项，不额外相加。COSTS.json按唯一Thread最后累计回执计量。协调工程审阅/本会话无独立可观测账单，未计入上述诊断评测实耗，不称为全部研究成本。24例估算仅覆盖一轮参考修订+评分，实测包含本轮一次服务故障及同Thread续接；未来故障频率未知，不含诊断生成、额外抽查或重新设计。','', '## 可解释性与限制','', '请结合逐事件理由检查：FULL只要求核心和必要成分；辅助字段省略不降级。覆盖、边界、关键错误分列；无适用项N/A，未知参考不进可判分母。两条链的明确修订单列，原本正确与修订后正确最终质量同等。','', '全部匿名结果先锁定再揭盲。报告结构仍可能暗示方法；全局通用工程指令披露于隔离回执。AI裁决可能错误，已查看的图像和日志可复核；不将双方报告并集视为完整轨迹真值。两例开发验证不能证明未知任务泛化或完整召回。','', '停止边界：本轮只运行2个参考修订与2个评分会话，不运行24例重评。']
 w.write(B/'RESULTS.md','\n'.join(lines))
 # Confirm all source snapshots and source trees still intact before delivery.
 assert w.source_check()==w.read(B/'SOURCE_MANIFEST.json')
 w.put(B/'FINAL_VALIDATION.json',{'utc':w.now(),'original_sources_unchanged':True,'cases':2,'reference_contexts':2,'scoring_contexts':2,'semantic_results':'AI_REVIEW','controller_exit':w.read(exit_path),'old_controller_exit':w.read(RUN/'CONTROLLER_EXIT.json')})
 print('RESULTS_EXPORTED',flush=True)
def package():
 assert (B/'FINAL_VALIDATION.json').exists()
 include={}
 for p in B.rglob('*'):
  if not p.is_file():continue
  rel=p.relative_to(B)
  if any(x.startswith('review_fixtures') or x=='__pycache__' for x in rel.parts):continue
  if p.suffix=='.zip' or p.name in {'INITIAL.txt','PACKAGE_HASHES.json','PACKAGE_VALIDATION.json'} or 'images' in rel.parts:continue
  include['review/'+rel.as_posix()]=p
 pool={}
 for p in RUN.rglob('*'):
  if not p.is_file() or p.name=='controller.lock':continue
  if 'delivered_images' in p.parts:
   pool[w.sha(p)]=p;continue
  include['runs/'+p.relative_to(RUN).as_posix()]=p
 for h,p in pool.items():include['pixels/'+h+'.png']=p
 w.write(B/'INDEX.md','# 阅读说明\n\n先读 RESULTS.md，再看 E06_RESULTS.md / E10_RESULTS.md；完整状态表为 CSV。协议与实际两类 prompt 同目录。references/scores 是锁定结构，原始模型回答与访问/终态/用量在 runs。inputs 中性文本加 OUTPUT_RANGES 可还原匿名输出，private 是评分完成后供作者审阅的映射，运行时未提供给评委。\n\n模型实际查看的像素按 SHA256 去重放 pixels；IMAGE_ACCESS 的 saved/origin 和输入 evidence_records 可定位。未查看的历史图片及完整视频不重复打包，SOURCE_MANIFEST 关联原件。INITIAL 是已打包材料的确定性拼接，避免重复；其Hash保留在输入清单。\n\n本包为作者/外部复核私有资料，包含内部来源路径，不等于公开发布许可；无认证资料或完整视频。所有语义结论为 AI 审阅。\n')
 include['review/INDEX.md']=B/'INDEX.md'
 manifest={k:{'sha256':w.sha(p),'bytes':p.stat().st_size} for k,p in include.items()};w.put(B/'PACKAGE_HASHES.json',manifest)
 target=B/'ROBOCASA_KEYPROCESS_DEV_20261102.zip'
 with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name,p in include.items():z.write(p,name)
  z.write(B/'PACKAGE_HASHES.json','PACKAGE_HASHES.json')
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None and len(z.namelist())==len(include)+1
  for name,d in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==d['sha256']
 w.put(B/'PACKAGE_VALIDATION.json',{'zip':str(target),'sha256':w.sha(target),'bytes':target.stat().st_size,'files':len(include)+1,'crc_and_all_sha256':'PASS'})
 print(str(target),flush=True)
if __name__=='__main__':
 if sys.argv[1]=='export':main()
 elif sys.argv[1]=='package':package()
