# Video-RSI 最小增强来源

固定上游 commit：`5ad014499a5e009b75e3ef05ac83595b78adda09`。
原始五个文件及完整 MIT LICENSE 已保存在 `Engineering/S1B_Continuation_20261020/Video_RSI_source/`，本轮继续使用该审阅版本。

本轮借鉴 agent.py 的 `_observed_windows` 观察历史摘要、tools.py 的分级观察与 observation_goal、memory.py 的工具观察记忆、skill_policy.py 的条件策略选择。没有直接复制上游可执行代码；新增 `observation_history.py` 按 S1 访问事件和原 Evidence ID 编写，`observation_policy.md` 为通用调查策略。外审包保留上游来源清单与 MIT LICENSE，版权为 Copyright (c) 2026 Video-RSI Authors。

复用现有 Evidence Adapter 的 PNG/PTS/裁剪/state_image、Question Ledger、L1 契约与官方订阅传输；没有新增模型 Provider、QA Solver、OCR/ASR、Evolution Runtime。观察历史不评定“已充分看清”；模型问题状态明确标为自述。

本次仅新增两个模块及实验 Runner/针对性测试。旧代码、旧基线、Gold 和机器人 Runtime 不修改。新线程的基础契约、原任务、输出要求保持不变，仅附加上述通用策略与日志生成的观察摘要。
