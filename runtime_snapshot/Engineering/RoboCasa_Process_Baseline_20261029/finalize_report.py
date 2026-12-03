"""Author review delivery; refuses to package active attempts. Never calls models."""
import json,csv,pathlib,hashlib,zipfile,datetime,collections,shutil,re
from prepare import ROOT,OUT,read,dump,csvwrite,sha
from build_review import main as build,PRIVATE
from run_v2 import ledger,verify_freeze
def main():
 active=[a for a in (OUT/'runs').glob('*/attempt_*') if not (a/'RESULT_LOCK.json').exists()]
 if active:raise RuntimeError('Refuse final packaging with unconfirmed attempts: '+str(active))
 verify_freeze()
 oldhashes=read(OUT/'preparation/HISTORICAL_LOCK_HASHES.json')
 for rel,h in oldhashes.items():
  if sha(ROOT/rel)!=h:raise ValueError('Historical lock changed: '+rel)
 retry_version=read(OUT/'preparation/E02_RETRY_VERSION.json')
 if sha(ROOT/retry_version['code'])!=retry_version['sha256']:raise ValueError('reviewed recovery entry changed')
 dump(OUT/'preparation/FINAL_SOURCE_PRESERVATION.json',{'frozen_v2_files':'PASS','historical_locks_unchanged':len(oldhashes),'reviewed_retry_source':'PASS','scope':'file integrity checks only; no repeated model or experiment tests'})
 build()
 with (OUT/'CASE_STATUS.csv').open(encoding='utf-8-sig',newline='') as f:status=list(csv.DictReader(f))
 with (OUT/'CASE_MANIFEST.csv').open(encoding='utf-8-sig',newline='') as f:manifest=list(csv.DictReader(f))
 with (PRIVATE/'PAIRED_FACT_AUDIT.csv').open(encoding='utf-8-sig',newline='') as f:refrows=list(csv.DictReader(f))
 sby={s['case_id']:s for s in status};delivery=OUT/'delivery';delivery.mkdir(exist_ok=True)
 rows=[]
 for m in manifest:
  d=dict(m);s=sby[m['case_id']];d['baseline_status_at_preparation']=d.pop('baseline_status');d.update(s);rows.append(d)
 csvwrite(delivery/'CASE_MANIFEST.csv',rows)
 csvwrite(delivery/'CLAIM_AUDIT.csv',refrows)
 plan=(OUT/'EXPERIMENT_PLAN.md').read_text(encoding='utf-8')
 plan+='\n\n'+(OUT/'preparation/EXPLANATION_TIME_ADAPTATION_v2.md').read_text(encoding='utf-8')
 plan+='\n\n## 执行来源补记（不改写原预注册快照）\n\n最终比较版本为 `run_v2.py` / REFLECT-adapted-v2。E01沿用未改变的已完成中间结果，仅修正时间过滤后的解释；E02一次明确终止的容量故障通过 `resume_e02.py --continue` 关联attempt_02，并继续同一冻结顺序。恢复入口不更改Prompt、模型或数据。初版 `run_baseline.py` 及FREEZE.json只保留技术试跑复核，不能将其最终解释混入v2比较。具体Hash、原锁、单次重试与预算记录见preparation/E02_RETRY_VERSION.json及SCOPED_REVIEW。全部运行已经停止；本文档不是追加调用授权。\n'
 (delivery/'EXPERIMENT_PLAN.md').write_text(plan,encoding='utf-8')
 cost=read(OUT/'RESOURCE_SUMMARY.json');total=cost['usage'].get('totalTokens',0);completed=[s['case_id'] for s in status if s['baseline_status']=='COMPLETE']
 budget=ledger()
 if budget['integrity_errors']:raise ValueError('Result lock integrity failure')
 if budget['charged_including_reserves']>5_000_000:raise ValueError('Budget exceeded: must explicitly report rather than normal completion')
 seen=set();receipt_count=0
 configured_threads=0
 for p in (OUT/'runs').glob('*/attempt_*/call_*/transport/thread_start.json'):
  t=read(p)
  if (t.get('model'),t.get('modelProvider'),t.get('reasoningEffort'))!=('gpt-6-astra','openai','high'):raise ValueError('Actual thread model/effort differs')
  configured_threads+=1
 for p in (OUT/'runs').glob('*/attempt_*/call_*/USAGE.json'):
  for tid,u in read(p).get('threads',{}).items():
   if tid in seen:raise ValueError('Duplicate cumulative thread usage')
   seen.add(tid);t=u['total'];receipt_count+=1
   if t['totalTokens']!=t['inputTokens']+t['outputTokens']:raise ValueError('Usage total inconsistent')
   if t.get('cachedInputTokens',0)>t['inputTokens'] or t.get('reasoningOutputTokens',0)>t['outputTokens']:raise ValueError('Usage subset inconsistent')
 dump(OUT/'preparation/FINAL_USAGE_CHECK.json',{'unique_reported_threads':receipt_count,'actual_gpt6_astra_high_threads':configured_threads,'total_equals_input_plus_output':'PASS','cache_reasoning_subsets':'PASS','missing_usage_kept_reserved':cost['calls_without_positive_usage_receipt'],'model_judge_calls':0})
 dump(OUT/'FINAL_BUDGET_LEDGER.json',budget)
 remaining=[s for s in status if s['applicability']=='INCLUDED_FAILURE' and s['baseline_status']!='COMPLETE']
 r=['# RoboCasa过程诊断比较：实际结果与待审阅边界','',f'生成时间：{datetime.datetime.now(datetime.timezone.utc).isoformat()}。**PROVISIONAL / 人工语义评价UNREVIEWED**。',
 '',f'原始清单10例，10/10与冻结Gold同execution；共同适用失败样本7例。当前完整REFLECT-adapted v2输出 **{len(completed)}/7**：{", ".join(completed)}。3例成功轨迹保留清单但不请求失败解释。没有增加案例、机器人运行或本方法重跑。',
 '',f'新增官方订阅Turn共 **{cost["new_calls"]}**，已收到用量回执合计 **{total:,} Tokens**（包括全部试跑、修复及失败调用已报告用量）。另有 **{cost["calls_without_positive_usage_receipt"]}** 次调用没有正用量回执，不能按零费用处理。包含失败/未决保守占额的账本为 **{budget["charged_including_reserves"]:,} / 5,000,000**。每次均为新的gpt-6-astra/high Thread；不声称托管revision与历史完全相同。未调用Judge。',
 '', '## 逐Case状态与成本','', '|Case|Task / cohort|适用性|v2状态|新增调用|全部新增Tokens|v2阶段墙钟秒|','|---|---|---|---|---:|---:|---:|']
 for s in status:r.append(f'|{s["case_id"]}|{s["task"]} / {s["cohort"]}|{s["applicability"]}|{s["baseline_status"]}|{s["calls"]}|{s["new_total_tokens"]}|{s["elapsed_s"]}|')
 r+=['','表中墙钟为最终所选Attempt；所有Attempt耗时另见CASE_MANIFEST的all_attempt_elapsed_s。E01新Attempt仅补解释，不含原试跑；E02若补试则继承首次成功摘要，不重复图像输入。不得将恢复Attempt耗时称作完整诊断成本。具体各调用、Thread/Turn、PNG与Usage保存于runs。历史L1、L2–L4用量分列，不将排除取证成本的新基线称为端到端节约。',
 '', 'E02原Attempt在首个子目标核验收到明确failed/serverOverloaded终态，摘要已完成。恢复限定一次、使用独立attempt_02，原Attempt、锁与650k保守占额保留；不更换模型、不改Prompt、不因答案重试。TERMINAL回执优先于随后interrupt返回的“无活动Turn”；后者不改变明确失败终态。',
 '', '## 实际实现和技术限制','', 'REFLECT-adapted保留三级摘要、逐目标核查与首个NO/全YES的执行/规划分支；替换原版多模态前端及LLM为Astra，允许UNKNOWN。没有音频、连续深度、接触力或准确3D场景图；任务派生目标不能冒充原Planner计划。来源与代码固定commit、MIT许可及偏离见EXPERIMENT_PLAN。',
 '', 'E01试跑发现数组索引不能当跨时钟顺序。v1全部保留但最终解释不进入v2比较；v2按实际原生locator筛选，并记录过滤数。E01只复用未改变的摘要与核查、补一次解释。不存在因答案不好而重跑或挑选最佳回答。',
 '', '输入包来自历史实际取得的原始图像/Trace，排除诊断账本与L1–L4结论、Gold、Judge、结构化全局评分和历史Memory正文。历史本方法曾看过被排除的评分/Memory，故不是严格逐字等信息对照；不能以该实验宣称纯算法因果收益。固定包也继承历史调查选择偏差。',
 '', '## 过程指标：目前可说与不能说','', '参考清单在基线产生前冻结：34个人工事件，35个待核验参考项（E18现象与机制假说分列），31项为全10例的严格分母候选。7个共同适用失败Case包含27项，其中24项严格分母候选、3项条件性/机制项不入严格分母。E14唯一项为条件性观察，应先核验总述才能确定是否有可评分直接事实；不能给它零分或从Case清单删除。原子化与语义对应尚未被负责人接受，不能把候选分母当已裁决准确率分母。',
 '', '|主维度|本轮材料|当前评分状态|','|---|---|---|',
 '|A 关键事实覆盖|相同预定义事实，双方FULL/PARTIAL/MISSING/CONTRADICTORY待填；partial不折0.5|UNREVIEWED；不能报覆盖准确率|',
 '|B 过程错误|原始候选声明、对象/顺序/进度/恢复与工具来源待核查|UNREVIEWED；缺Gold描述不等于错|',
 '|C 无依据确定断言|保留观察/反馈/假说/确定归因原话；矛盾与证据不足分开|UNREVIEWED；零断言率为N/A，不奖励全Unknown|',
 '|D 支持与可追溯性|引用ID、源SHA、图片和时间域可定位；事实成立需另核对|定位可检查，不等于语义正确|',
 '|E7|本轮固定证据，不比较主动取证能力|NOT_APPLICABLE|',
 '', 'CASE_MANIFEST及CASE_STATUS的完成统计是执行状态，不是质量评分。CLAIM_AUDIT提供双方匿名待审阅表，candidate_claims保留原始声明块；未经语义去重，不把声明块数当断言率分母。随机顺序已记录，原报告结构可能泄露方法，不称完全盲法。',
 '', 'E01可作初步阅读示例：两个流程均保留“工具/反馈完成不等于物理目标完成”以及未知的目标身份/接触机制；REFLECT-adapted在首个NO后只解释所选边界，本方法另记录后续恢复及竞争机制。完整基线三级摘要仍供全过程覆盖审查。此为待人工核验的阅读观察，不是胜负结论。',
 '', '## 未完成项及结论范围','']
 if remaining:
  r+=['未完成适用样本：']+[f'- {s["case_id"]}: {s["baseline_status"]}; {s["error"]}' for s in remaining]
 else:r+=['7个共同适用失败样本的基线生成与锁定已完成；10个历史Case均保留来源和排除说明。']
 r+=['','**尚未完成经人工裁决的既有方法质量比较。** 最小后续工作是在匿名配对材料中确认参考原子化、语义匹配和重要确定断言，重点回查对象关系、时间域与环境/视觉区别。无需重新运行模型或机器人。当前没有可支持“本方法更准确”的已审阅数量，也不将可追溯性自动等同准确性。','',
 '可用于论文：一个透明披露前端替换与缺失模态的REFLECT-adapted比较设置、实际调用成本、逐Case原始输出和待核验的事实/声明材料。不能写成独立Heldout、官方REFLECT复现、显著性、机器人成功率提升或三个reasoning-to-action gap的大样本验证。FailTime既有有利/不利结果保持不变。','',
 '预算限制：650k为保守占额，观测中断不是Provider硬cap；内部请求次数不可见。异常/未知占额以不可覆盖Attempt记录和ledger为准。未报告用量不被当作免费。','',
 '入口已停止后再打包；不自动恢复历史队列或启动下一批。']
 r += ['','## 预定义分母与实际待核验数量','',
       '|Case|参考候选项|严格分母候选|条件性/机制项|双方FULL/PARTIAL/MISSING/CONTRADICTORY|',
       '|---|---:|---:|---:|---|']
 for s in status:
  facts=[x for x in refrows if x['case_id']==s['case_id'] and x['method_label']=='Report_X']
  strict=sum(x['strict_denominator_candidate']=='True' for x in facts)
  state='UNREVIEWED（不是0）' if s['baseline_status']=='COMPLETE' else 'NOT_APPLICABLE_SUCCESS' if s['applicability']!='INCLUDED_FAILURE' else 'BASELINE_INCOMPLETE'
  r.append(f'|{s["case_id"]}|{len(facts)}|{strict}|{len(facts)-strict}|{state}|')
 r += ['','CLAIM_AUDIT中的candidate_quote由原生视频时间窗确定性定位，原文及不确定性逐字保留。它只是阅读导航，不自动证明FULL/PARTIAL；原报告中的trace-only证据还须结合CANDIDATE_CLAIMS及CLAIM_SOURCE_LINKS阅读。未定位到引用不能直接判为事实错误。',
       '', '严格指标对应：E1事实覆盖、E2时间/顺序、E3对象/关系、E4进展/回退、E5引用定位与事实支持分开、E6确定性/机制。尚无人工接受的断言分母，故过程错误率和无依据断言率均N/A，而非0%。不产生加权总分。',
       '', '首个核查NO仅为REFLECT-adapted分支选择，不自动等于物理失败起点。先前UNKNOWN不能被解释成已完成；全文保留前序未知与后续过程摘要。']
 r += ['', '参考范围限制：预定义计数项主要来自人工视频过程描述，不能代表完整L2–L4因果真值。原始Planner/工具记录已随固定证据包在生成前冻结；新增决策/机制声明需逐条回查这些记录，尚无人工裁决的独立Trace事实分母。历史L4仅作为待评输出，绝不作为判定正确的答案。不能仅凭当前视频事实覆盖率宣布完整诊断更准确。']
 (delivery/'RESULTS.md').write_text('\n'.join(r)+'\n',encoding='utf-8')
 # Human references included only in author-side review; never in inference inputs.
 hs=read(PRIVATE/'HUMAN_SOURCE.json');h=['# 10例人工原文（仅作者评价侧）','']
 for x in hs:
  ann=x['annotation'];h += ['## '+x['case_id'],f'Source: {x["source"]}; SHA256 {x["source_sha256"]}','',ann.get('human_description',''),'']
  for i,e in enumerate(ann['events']):h += [f'事件{i}: start_s={e["start_s"]}, end_s={json.dumps(e["end_s"])}, approximate={e["approximate"]}',e['observation'],'']
  h += ['独立不确定性原文：',ann.get('uncertainty',''),'']
 (PRIVATE/'HUMAN_REFERENCE_10.md').write_text('\n'.join(h),encoding='utf-8')
 # Preserve compact original method output; raw full histories remain at indexed source paths.
 olddir=delivery/'historical_outputs';olddir.mkdir(exist_ok=True)
 for m in manifest:
  p=ROOT/m['bridge_path']/'stage_outputs.json';shutil.copyfile(p,olddir/(m['case_id']+'_stage_outputs.json'))
 index='''# 作者审阅包阅读说明

先读delivery/RESULTS.md，再读delivery/EXPERIMENT_PLAN.md（包含v2修正）。
delivery/CASE_MANIFEST.csv为实际状态；delivery/CLAIM_AUDIT.csv为匿名待审阅事实表。
private_evaluation中有完整人工原文、匿名报告、声明块与私有映射键；不提供给任何诊断模型。
private_evaluation/PAIRED_REVIEW.md可直接逐事实阅读双方原文；时间重叠定位不等于语义匹配。
inputs包含原始实际取证的PNG与筛选后原始记录。runs保存全部新输出/回执/Usage与日志。
新日志内PNG引用可按SHA256在inputs/<Case>/images查找；ZIP省略重复PNG副本，不省略唯一原图。
PACKAGE_OMISSIONS.json记录省略项与图片替代位置。原始RESULT_LOCK不改写；ZIP文件校验使用SHA256SUMS，不能假设原锁列出的重复目录已原样打包。
v1试跑和v2解释均保留，只使用v2结果比较；历史大视频/完整app_server日志仍由原路径及锁Hash关联。
此包仅供作者/顾问审阅，含内部路径和人工Gold摘录，未做公开发布脱敏。无认证文件、API Key、OAuth或SSH私钥。
SHA256SUMS.json校验全部包内文件（自身除外）。ZIP完整性另保存在ZIP_VALIDATION.json。
目前没有人工Accepted质量分数，没有LLM Judge，没有模型胜负结论。
'''
 (OUT/'INDEX.md').write_text(index,encoding='utf-8')
 files=[];omissions=[]
 for parent in [delivery,PRIVATE,OUT/'inputs',OUT/'runs',OUT/'preparation']:
  for p in parent.rglob('*'):
   if not p.is_file() or p.name=='BATCH.lock' or p.name=='HUMAN_SOURCE.json':continue
   if parent==OUT/'runs' and ('delivered_images' in p.parts or p.name in ['account_type.json','app_server.stderr.txt']):
    duplicates=[x.relative_to(OUT).as_posix() for x in (OUT/'inputs').glob('*/images/'+p.name)] if 'delivered_images' in p.parts else []
    if 'delivered_images' in p.parts and not duplicates:raise ValueError('Unique delivered image would be omitted')
    omissions.append({'original_relative_path':p.relative_to(OUT).as_posix(),'sha256':sha(p),'reason':'byte-identical image available under inputs' if duplicates else 'account metadata or stderr excluded from author package; original preserved locally','replacement_paths':duplicates})
    continue
   if parent==OUT/'preparation' and p.name=='PROCESS_CHECK.json':continue
   arc=('private_evaluation/'+p.relative_to(PRIVATE).as_posix()) if parent==PRIVATE else p.relative_to(OUT).as_posix()
   files.append((p,arc))
 for p in [OUT/'INDEX.md',OUT/'FREEZE.json',OUT/'FREEZE_v2.json',OUT/'PILOT_VALIDATION.json',OUT/'RESOURCE_SUMMARY.json',OUT/'FINAL_BUDGET_LEDGER.json',OUT/'sources/reflect/LICENSE',OUT/'sources/reflect/LLM/prompts.json',OUT/'sources/reflect/main/exp.py',OUT/'sources/reflect_commit.json']:
  if p.exists():files.append((p,p.relative_to(OUT).as_posix()))
 for p in (ROOT/'Engineering/RoboCasa_Process_Baseline_20261029').glob('*.py'):files.append((p,'implementation/'+p.name))
 for p in (ROOT/'Engineering/RoboCasa_Process_Baseline_20261029/review').glob('*'):
  if p.is_file() and p.suffix in ['.py','.json']:files.append((p,'implementation/review/'+p.name))
 for rel in ['Engineering/FailTime_20261027/run.py','p1/code/s1_subscription_transport.py']:
  p=ROOT/rel;files.append((p,'reused_sources/'+rel))
 dump(OUT/'PACKAGE_OMISSIONS.json',omissions);files.append((OUT/'PACKAGE_OMISSIONS.json','PACKAGE_OMISSIONS.json'))
 files=list({arc:(p,arc) for p,arc in files}.values())
 secret_patterns=[r'"(?:access_token|refresh_token|id_token)"\s*:\s*"[A-Za-z0-9._-]{20,}"',r'\bsk-[A-Za-z0-9_-]{24,}\b',r'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',r'Authorization:\s*Bearer\s+[A-Za-z0-9._-]{20,}']
 scanned=0
 for p,arc in files:
  if p.suffix.lower() not in {'.json','.jsonl','.md','.txt','.py','.csv'}:continue
  raw=p.read_bytes()
  # PowerShell test transcripts may have a UTF-16 BOM. Decode strictly for
  # secret scanning while packaging the original bytes unchanged.
  text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig');scanned+=1
  if any(re.search(pattern,text) for pattern in secret_patterns):raise ValueError('Potential secret pattern; packaging blocked: '+arc)
 sums={arc:sha(p) for p,arc in files};dump(OUT/'SHA256SUMS.json',sums);files.append((OUT/'SHA256SUMS.json','SHA256SUMS.json'))
 dest=OUT/'ROBOCASA_PROCESS_BASELINE_REVIEW_20261029.zip'
 if dest.exists():raise FileExistsError('Do not overwrite review snapshot')
 with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p,arc in files:z.write(p,arc)
 with zipfile.ZipFile(dest) as z:
  assert z.testzip() is None;assert len(z.namelist())==len(files)
  for arc,h in sums.items():assert hashlib.sha256(z.read(arc)).hexdigest()==h
 dump(OUT/'ZIP_VALIDATION.json',{'files':len(files),'bytes':dest.stat().st_size,'sha256':sha(dest),'testzip':'PASS','all_file_hashes':'PASS','text_files_secret_scanned':scanned,'recognized_secret_patterns_found':0,'credential_files_excluded':True,'audience':'PRIVATE_AUTHOR_REVIEW'})
 print(json.dumps({'completed':completed,'calls':cost['new_calls'],'total_tokens':total,'zip':str(dest),'bytes':dest.stat().st_size},indent=2))
if __name__=='__main__':main()
