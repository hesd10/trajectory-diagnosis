# 环境、入口与可复现边界

离线入口：Python 3.12；实际验收版本在 `configs/offline_environment.json`。核心标签聚合仅用标准库；数组核查/图像重绘另用锁定的 NumPy、Pillow、Matplotlib。安装：`python -m pip install -r requirements-offline.txt`。本次未联网安装；使用现有环境在脱离原项目的副本中验收。

正式运行配置：在线 Planner `gpt-6-astra/low`；诊断 `gpt-6-astra/high`；参考及评委 `gpt-6-astra/xhigh`。使用官方 Codex app-server stdio 接入，不是已验收的通用 REST API。历史 Windows 插件入口为 `26.1111.21308`，冻结可执行文件 SHA256 以三个 `startup_repair.py` 为准；二进制、账号与订阅不分发。模型名称和服务版本后续可用性未在本轮验证。

正式机器人父提交 `d257cb3f20c937c379c1814f5071dbc2a79cc853`；48 Task×6 seed 的顺序取 `formal_metadata` 中原设计；chunks=40、每 chunk 8 steps、settle=999、FullTask、Planner 100 turns。Memory 是原始任务快照，执行后内容不回流。原时间、history/reset语义、相机和动作配置以随附设计/运行源码/每例原结果为依据，不从图像猜测。

远端归档 `installed-environment.json` 日期为2026-10-09，Python3.10.12、完整requirements及三个权重分片SHA256已收录。它证明该日期的安装状态，**不能冒称11月三阶段每次运行的完整pip快照**。RLDX目录名为 `rldx-1-ft-rc365`；分片哈希可核验，未找到独立不可变模型仓revision与可公开下载授权的完整凭据，列入缺项。不得凭目录名推造revision。

运行逻辑位于 `runtime_snapshot/`（保持原相对拓扑）：正式各阶段 pipeline / pipeline_recovery、AllFailures 继承模块、p1/code/s1_diagnostics、V2.1Fixed_SixWay、V2.2及SharedDraft。`SOURCE_INDEX.csv` 与 DATA_MANIFEST 记录来源及原/发布hash。机器路径替换为 `<PROJECT_ROOT>/<ROBOT_ROOT>/<USER_HOME>/<ROBOT_HOST>/<ACCOUNT>`，只属于公开副本脱敏；哈希不同处不称字节一致。

`runtime_plan.py --entry ... --case ...` 只输出配置/源文件/材料计划，不启动模型。冻结源中的正式调用入口仍是 baseline / chain / reference / score 等原函数。它们保留防重派和隔离检查；当前依赖历史SQLite初始化证明、官方客户端/全局指令摘要及原FREEZE内容。独立环境真实重跑入口尚未全部可移植化，不能直接把脱敏源码当即插即用程序。禁止跳过这些检查以获得虚假的启动成功。详情见 MISSING_ITEMS.md。

`offline_contract_checks.py` 只执行从原代码提取的纯格式/时间边界函数并解析源码；`runtime_plan.py` 不等同于全部入口的运行mock。没有线上调用或机器人初始化验收。本轮原任务本来禁止它们。
