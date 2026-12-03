# E10服务故障及同上下文续接

原始评分 `score/E10/attempt_01` 在 2026-11-02 08:03 UTC 返回 `failed`，错误为 `serverOverloaded` / “Selected model is at capacity”。无本地主动interrupt；原进程退出回执已保存。原始36,563字符流式回答不是完整有效终态评分，未修补、拼接或计作完成。

原请求在失败前已有累计用量回执 1,894,269 tokens，但最终流式输出的完整用量未回执，尾段增量 UNKNOWN，不能把早前回执称为精确总消耗。旧RAW、终态、用量和锁保持不变。

仅 `resume_e10.py` 允许对同一个Thread `01a19b40-8cb4-71a0-a1aa-291e3f5e2900` 进行一次续接。它先读取实时Thread状态和最新Turn，确认非在途且最新仍为原failed Turn；保留冻结输入、主评分prompt、模型xhigh及工具白名单。没有新建评委、重新抽参考或提供分数/方法反馈。新消息只说明服务中断，要求复用调查及既有判断并完成原任务。不自动无限重派。

恢复入口沿用既有隔离传输层；仍检查模型、effort、全局指令、工作区、禁用记忆及agents配置。新增Attempt单独保存，原入口和FREEZE_V3不变。恢复源码发现的一处输出路径变量错误在派发前修正，专项15项模拟检查通过；不涉及评分内容。

官方协议说明 `thread/resume` 继续原Thread，原动态工具随持久化会话恢复；本次实际使用的字段同时对照已保存的本地API schema。[Codex App Server 官方文档](https://learn.chatgpt.com/docs/app-server)。没有修改认证、Provider或模型。

计量按同一Thread最后可观测累计回执合并，绝不将旧累计与续接累计相加。活跃耗时包含失败Attempt与续接；中间工程排查等待计入批次墙钟，不计入模型活跃时间。失败Turn未回执增量仍单列UNKNOWN，不以新Turn完成抹去历史缺口。

是否完成以新Attempt实际completed终态、完整原始回答、结构校验及锁为准。旧失败永不改写为completed。若续接再次失败或有实质协议问题，保留产物并停止，不再自动创建第二次恢复。
