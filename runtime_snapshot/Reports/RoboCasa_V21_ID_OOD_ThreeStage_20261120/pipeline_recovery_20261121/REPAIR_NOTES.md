# 评测启动恢复

2026-11-21：采集已完成96/96（27成功、69有效失败、失败涉及40 Task）。本次只恢复已授权的评测侧，不增加机器人执行。

## 原因与实际核验

- 原276个EXECUTION均在官方Codex初始化时退出；逐条原日志只发initialize，无Thread或Turn，进程退出记录齐全。原产物完整保存并绑定Hash。V1提示元数据Journal另因放在Reports目录而被原p1/runs边界拒绝。
- 全局配置指定旧 `D:\CodexData\<ACCOUNT>\sqlite`。仅注入环境变量没有改变实际使用目录。通过官方CLI参数显式指定任务专属SQLite后，数据库错误消除。
- 首次新数据库需要官方历史会话索引，短检查停止后留下running记录，后续检查不能据此认定初始化已经可用。最终让官方程序在独立新目录自然完成backfill；只读检查为complete，并收到initialize响应。没有手改迁移状态，没有覆盖原数据库。
- 通过修复后的原客户端完成无模型启动检查：3.53秒，ChatGPT订阅类型pro；未创建Thread。仍为原CLI哈希、原账号、原模型配置及只读模型沙箱。不改ACL、不复制凭据、不关闭模型沙箱。
- V1元数据Journal移到独立p1/runs子目录；两个不同合法路径生成的提示字节相同。未放宽Journal路径保护。

## 防重与运行

- 原失败目录12477件文件清单及Hash绑定；变化、新增旧Attempt或产物均阻止恢复。新旧控制器共享旧controller锁、四槽锁及逐案例锁，未知请求不会以新目录名绕过。
- 独立恢复目录与原目录有明确来源映射；原冻结代码、原锁和旧失败均未覆盖。原提示、模型high/xhigh、四路径五输出、参考和评分规则保持。
- 初始化异常停止新增派发。暂停门禁覆盖已运行worker内的后续Thread/Turn，同时允许原请求接收工具、终态及用量。
- 仅在原创建/恢复回执、当前active Turn和completed终态身份一致时归档本实验会话；不归档未知/失败在途，不触碰用户其他对话。归档失败保留有效结果并停新派发。
- 独立审查36项针对性检查通过，精确版本见INDEPENDENT_REVIEW.json。修复前发现及负测保留在independent_review/。这是工程审查，不是诊断质量验收。

## 已实际恢复的工作

`LAUNCH_01.json`记录后台PID90912。入口先执行C001（TurnOnElectricKettle/s2002）的真实参考构建；已获得gpt-6-astra/xhigh、新Thread/Turn及原图交付、用量回执，见LIVE_STAGE_START.json。首条参考完整锁定且无暂停原因后，自动进入原69例四路队列，成功阶段按原锁复用。

本说明不宣称69例已完成。实时状态看resume_01.stdout.log、resume_01.stderr.log、REAL_STAGE_VALIDATED.json、CONTROLLER_STATUS.json及正式阶段锁。没有完成标记的阶段保持未完成。

14:43补充：C001参考于14:41完成并锁定，实际耗时247.69秒；归档成功。四路已自动启动并取得实际模型回执：C001 Direct/high，C004、C005、C006参考/xhigh。当前1份参考完成，诊断和评分仍在推进；无暂停。C001原回答的历史Memory范围提示保留，未把历史内容当作本轨迹物理事实，也未据此修改参考或重复请求。现场见FOUR_SLOT_LIVE_CHECK.json。
