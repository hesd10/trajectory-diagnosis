# V2.2 固定八例开发回归

顺序 Q62、Q131、Q135、Q94、Q07、Q97、Q28、Q123，不替换、不扩样。每例 fixed/active 各一次完整 L1–L4，共16路径；pre/post保留但不额外评分。旧 Direct、REFLECT、V2.1主动全部复用；Q07/Q97绑定V2.1先导而非V2。本文目录为独立新版本，旧答案/锁不变。

同一通用提示、阶段、输出契约，生成 gpt-6-astra/high、英文。fixed仅可用共同初始材料及base_records重读；active允许同execution原adapter补查。共同文本/原图逐字节receipt与历史初始包相等。固定权限在session.call执行；失败调用不返回原adapter证据。不注入研究分析、参考、旧评分、案例缺口。初始原始任务和历史Planner/Memory按原权限保留，各来源语义不得混淆。

L2 phase_checks及L4 omission_checks复用已有结构，加入三个简短通用整合检查scope：relation_retention、consequential_conflicts、source_strength。无需问题时可以明确无发现；检查使用原始证据，改动写回已有event/revision/report。L4最终叙述含最终事件ID定位，程序只验证结构，不冒充语义验证。不增加新的原子主张账本，不强制追加取证。具体依据见MECHANISM_REVIEW.md。

16条全部COMPLETE并验证来源后才开始8例评审。每例全新非继承上下文，gpt-6-astra/xhigh，随机R01–R05/中性文件名。完整旧报告与阶段增量全部交付，私有映射不可见；记忆、项目文档自动注入、通用shell与子Agent关闭，复用原隔离接口。结构可能提示流程，称方法名隐藏审阅，不称绝对盲评。

参考沿用各例锁定版本，不重新构建、不按新输出修改。FULL/PARTIAL/MISSING/ERROR/UNRESOLVED、关键事实错误及无依据确定断言、明确关联L4修订均沿原口径。新参考争议保留原判断并单列，不任意改分母，不重评分到满意。原不可判项全部方法一致处理。五方评委prompt仅机械调整人数与完整读取字段。

汇总仅在全部匿名评分锁定后揭盲。execution内比例→同Task平均→Task等权，MAIN与LOCAL分列，报告FULL/可判计数、关键错误案例数。比较active与V2.1/Direct/REFLECT/同版本fixed；逐事件增益回退、旧文重评分变化分别导出。8例为有目的开发样本，不做独立测试或总体显著性宣称。MAIN +5pp与LOCAL +8pp的原开发目标保留，不以本8例均值取代原24例或未来正式判断。

串行复用既有已验证生命周期；所有token ACCOUNTING_ONLY。单Turn正常2400秒超时不变，非token阈值。明确终态基础设施失败沿原同Thread有限恢复，成功阶段复用，未知在途不得重发。初始化错误先修本机环境，不原样连试。单例安全故障隔离；共享服务/隔离问题暂停受影响派发。完成8例与汇总后退出，不启动机器人、172重跑、正式采集或论文修改。
