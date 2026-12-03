"""Post-completion export only. Never starts/retries models or changes result locks."""
import argparse,csv,json,pathlib,subprocess,sys,time,datetime,ctypes
from run_v2 import H,ROOT,RUN,read,put,sha,verify_lock
from settings import DEVELOPMENT
import report_v21

def csvread(name):return list(csv.DictReader((H/'summary_development24'/name).open(encoding='utf-8-sig')))
def process_birth(pid):
    kernel=ctypes.windll.kernel32
    kernel.OpenProcess.restype=ctypes.c_void_p
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle:return None
    try:
        code=ctypes.c_ulong();assert kernel.GetExitCodeProcess(ctypes.c_void_p(handle),ctypes.byref(code))
        if code.value!=259:return None
        times=[ctypes.c_ulonglong() for _ in range(4)]
        assert kernel.GetProcessTimes(ctypes.c_void_p(handle),*[ctypes.byref(t) for t in times])
        return times[0].value/10_000_000-11644473600
    finally:kernel.CloseHandle(ctypes.c_void_p(handle))

def terminal_check():
    missing=[];reused=[]
    for p in RUN.glob('*/*/attempt_*/PROCESS.json'):
        e=p.parent/'PROCESS_EXIT.json'
        if not e.exists() or not read(e).get('exited'):missing.append(str(p.relative_to(ROOT)))
        else:
            born=process_birth(read(p)['pid'])
            if born is not None:
                ended=datetime.datetime.fromisoformat(read(e)['utc']).timestamp()
                if born>ended+1:reused.append({'original_process':str(p.relative_to(ROOT)),'note':'PID now belongs to a later process; original exit receipt preserved'})
                else:missing.append(str(p.relative_to(ROOT))+': original process may still be alive')
    for p in RUN.glob('*/*/attempt_*/EXECUTION.json'):
        if read(p).get('unresolved_active_turn'):missing.append(str(p.relative_to(ROOT))+': unresolved turn')
    assert not missing,'Unverified process/turn state: '+str(missing)
    return {'checked_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'missing':missing,'reused_pids':reused,'model_dispatch_performed_by_exporter':False}

def make_report():
    marker=read(H/'ANONYMOUS_COMPLETE_development24.json');assert set(marker['locks'])==set(DEVELOPMENT)
    for cid in DEVELOPMENT:
        assert sha(H/'scores'/f'{cid}.lock.json')==marker['locks'][cid]
    if not (H/'summary_development24').exists():report_v21.main('development24')
    table=csvread('MAIN_TABLE.csv');pairs=csvread('PAIRED_DIFFERENCES.csv');tasks=csvread('TASK_DIFFERENCES.csv');changes=csvread('HISTORICAL_REVIEW_DIFFERENCES.csv')
    cost=report_v21.cost();put(H/'COST_FINAL.json',cost)
    rows=[r for r in table if r['subset']=='ALL'];goal=[]
    for dim,target in [('MAIN',5),('LOCAL',8)]:
        for m in ['direct','reflect']:
            r=next(r for r in pairs if r['subset']=='ALL' and r['dimension']==dim and r['comparison']=='new_active - '+m)
            goal.append({'dimension':dim,'opponent':m,'difference_pp':float(r['difference_pp']),'target_pp':target,'met':float(r['difference_pp'])>=target})
    old=next(r for r in rows if r['method']=='old_active' and r['dimension']=='MAIN');new=next(r for r in rows if r['method']=='new_active' and r['dimension']=='MAIN')
    reliability=all(int(new[k])<=int(old[k]) for k in ['fact_error_cases','unsupported_cases'])
    put(H/'DEVELOPMENT_GOALS.json',{'coverage':goal,'reliability_case_counts_not_increased':reliability,'overall_met':all(g['met'] for g in goal) and reliability,'interpretation':'Development evidence only; no automatic formal dispatch or semantic resampling.'})
    names={'direct':'Direct','reflect':'REFLECT-adapted','old_active':'原主动 V1','new_active':'V2.1 主动'}
    lines=['# V2.1 开发结果与独立测试准备','',
      '原两例准入通过；原预选24例的新版诊断和四方匿名评审全部锁定后汇总。新生成合计26例；旧三方输出与冻结参考复用。没有机器人、172例重跑或正式新轨迹评测。','',
      '以下全部语义判断为方法名隐藏的独立AI审阅，不是人工Gold或独立测试结论。两例阶段的旧主动是V2；本24例的旧主动是V1，不能混为同一比较。','',
      '| 方法 | MAIN FULL/可判 | Task等权MAIN | LOCAL FULL/可判 | Task等权LOCAL | 事实错误案例 | 无依据确定断言案例 |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for m in names:
        a=next(r for r in rows if r['method']==m and r['dimension']=='MAIN');b=next(r for r in rows if r['method']==m and r['dimension']=='LOCAL')
        lines.append(f"| {names[m]} | {a['FULL']}/{a['denominator']} | {float(a['task_equal_FULL_percent']):.2f}% | {b['FULL']}/{b['denominator']} | {float(b['task_equal_FULL_percent']):.2f}% | {a['fact_error_cases']}/24 | {a['unsupported_cases']}/24 |")
    lines+=['','研发目标（不是正式假设检验）：']
    lines += [f"- {g['dimension']} 对 {names[g['opponent']]}：{g['difference_pp']:+.3f}pp；目标+{g['target_pp']}pp，{'达到' if g['met'] else '未达到'}。" for g in goal]
    lines += [f"- 关键事实错误和无依据断言案例数相对V1：{'未增加' if reliability else '存在增加，详见错误记录'}。",'',
      '各类别、两组12例、逐Task差值与全部退化见 summary_development24。某半组基线LOCAL达到100%时检查保持100%，不要求不可能的严格正增益；其余分半变化照实列出。没有删去不利案例或改分母。',
      f"旧三方相同报告在本次同场审阅中有{sum(r['changed']=='True' for r in changes)}条标签与历史不同；完整理由见 HISTORICAL_REVIEW_DIFFERENCES.csv，这不是旧方法能力变化。",'',
      'Q07/Q97的两例结果、前提核对和原图见 PILOT_GATE.json、engineering/PILOT_GATE_REVIEW.md 与 summary_pilot。部分更精确表述被评委认定为范围澄清，不能全部宣传为主动纠错。24例每项修订/触发来源和未决见 REVISIONS.json、CRITICAL_ERRORS.json、EVENT_SCORES.csv。', '',
      f"本轮已知实耗 {cost['known_total_tokens']:,} tokens；生成{cost['phase_known_tokens'].get('generation',0):,}，评审{cost['phase_known_tokens'].get('score',0):,}；缺回执Thread {len(cost['unknown_usage_threads'])}。缓存输入/推理输出包含于原字段，不重复相加。阶段内累计墙钟{sum(cost['stage_execution_elapsed_s'].values())/3600:.2f}小时，含服务和工具等待，不等于纯计算时间。历史生成成本不计本轮新增，协调者/工程审查未被实验回执计量。",'',
      'Q68首次初始化失败发生在Thread创建之前；旧Attempt原样保留，经过独立负向检查后以同一冻结输入创建新Attempt。使用普通用户宿主启动，子进程read-only沙箱、账号与权限未改。磁盘回收仅NTFS透明压缩，原逻辑字节逐文件Hash不变，没有删除冻结材料。其他故障按原记录列示。','',
      '正式设计建议见 design_addendum/TEST_DESIGN.md 和 DESIGN_FEASIBILITY.md：48失败/24Task+8成功，6条稳定性子集；Target50没有已证明开发未见Task，须补同版本Task50外材料与新采集。48的LOCAL目标精度不足，不能保证+8pp检出。固定新版能力原型只做离线验证，真实开发验证及最终版本选择仍在正式启动之前。成功对照和稳定性等额外成本单列，旧方案冲突处以该补充设计为准。','',
      '已完成范围到此停止，没有自动进入新采集、正式测试或下一语义版本。']
    (H/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    # Examples are source excerpts, not new coordinator semantic scoring.
    chunks=['# 取证与事件更新定位（原文摘录）','各条只是可追溯的原记录，不新增因果裁决。']
    for cid in DEVELOPMENT[:3]:
        p=ROOT/read(H/'generation_index'/f'{cid}.json')['path'];post=read(p/'POST_L4.json');qs=post['question_ledger'];qs=list(qs.values()) if isinstance(qs,dict) else qs
        chunks+=['','## '+cid,'来源：'+str(p.relative_to(ROOT))]
        if qs:chunks+=['```json',json.dumps(qs[0],ensure_ascii=False,indent=2),'```']
        chunks+=['L4显式修订：','```json',json.dumps(post['stages']['L4'].get('revisions',[]),ensure_ascii=False,indent=2),'```']
    (H/'EVIDENCE_CHAINS.md').write_text('\n'.join(chunks)+'\n',encoding='utf-8')
    index=['# 审阅入口','','1. RESULTS.md：开发结论、限制及实际成本。','2. summary_development24：总体、类别、半组、逐Task、逐项及旧分数差异。','3. generation_index与run原始记录：新版全部阶段、问答账本、证据及终态；历史报告按DEVELOPMENT_MANIFEST来源Hash关联。','4. design_addendum：正式测试设计、资格、离线精度/成本计算与未启动候选序列。','5. engineering：两例准入、独立检查、Q68初始化恢复及磁盘无损压缩证明。','','包含协调者私有映射供外部审阅；不得将整包交给后续盲评或诊断模型。PNG按Hash去重，PACKAGE_MEMBER_ALIASES.json恢复原交付路径；原视频仅来源索引，不重复打包。tokens不是计费金额，未知量不作零。']
    (H/'INDEX.md').write_text('\n'.join(index)+'\n',encoding='utf-8')
    put(H/'BACKGROUND_EXIT_CHECK.json',terminal_check())
    import package_v21
    if not (H/'DELIVERY.json').exists():package_v21.main()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--wait-for-pid',type=int);a=ap.parse_args()
    original_birth=process_birth(a.wait_for_pid) if a.wait_for_pid else None
    while a.wait_for_pid and original_birth is not None and process_birth(a.wait_for_pid)==original_birth:
        g=sum((H/'generation_index'/f'{c}.json').exists() for c in DEVELOPMENT)
        s=sum((H/'scores'/f'{c}.lock.json').exists() for c in DEVELOPMENT)
        # Counts only, no partial semantic unblinding.
        (H/'PROGRESS.md').write_text(f'# 当前状态\n\n原两例准入PASS；旧库24例开发生成{g}/24，匿名评分{s}/24。控制器PID {a.wait_for_pid}。正式新轨迹实验和机器人未启动。\n\n此文件仅状态计数；总体质量结论待24份匿名评分全部锁定。\n',encoding='utf-8')
        time.sleep(30)
    if not (H/'ANONYMOUS_COMPLETE_development24.json').exists():
        put(H/'EXPORT_WAITING.json',{'reason':'Controller exited before all anonymous results locked. No automatic redispatch by export helper.','utc':datetime.datetime.now(datetime.timezone.utc).isoformat()});return
    make_report()
    put(H/'EXPORT_COMPLETE.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'stop':True,'no_models_started_by_exporter':True})
if __name__=='__main__':main()
