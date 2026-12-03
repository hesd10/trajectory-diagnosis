# 离线验收（2026-12-03）

本次没有调用模型、机器人、诊断或评分，没有修改论文、原数据和旧锁。完成的是作者审阅发布候选，**不是全部线上重跑条件已满足**。

| 检查 | 实际结果 | 证据 |
|---|---|---|
| 原正式源绑定 | 1554项冻结来源检查、远端17个指定文件hash相符；不以当前同名文件冒充原版 | SOURCE_INDEX.csv；REMOTE_SOURCE_CHECKS.json；原冻结记录 |
| 共同初始交付 | 193例×4路径=772份有序文本/图像回执匹配 | provenance/COMMON_INPUT_RECEIPT_CHECKS.json |
| 完整输入/视频 | 193段原视频；18,528个视频采样记录；25,884张全部交付图像按原SHA256关联 | results/evidence_checks.json；DATA_MANIFEST.json |
| 正式判断复算 | 6200标签、193例、965报告、18复评；60聚合行、440Task值与冻结值一致 | results/reproduced_results.json；additional_checks.json |
| 采集/集合 | 288有效终态=95成功+193失败；正式与选型execution无重叠，正式与开发task/seed无重叠 | collection288.json；evidence_checks.json |
| 人工/选型/探针 | 48例作者/AI对照；24例四方；共享初稿4执行×2重复原值复算 | results/tables/；96原匿名文本hash验证 |
| 早期干预 | O1=5/12与6/12，4对follow-up=1/4与1/4；rg=106次、0次residual、1/4与0/4 | results/intervention_and_scope_checks.json |
| 直接VLA语言 | 640个原NPZ校验；4对首8非语言输入一致；首预测动作4/4改变；指定放置0/8 | PROBE_ARRAY_CHECKS.json；intervention_and_scope_checks.json |
| 成本 | 1952唯一Thread最终回执；已知2055018551 tokens；88未知不计零 | results/cost_receipt_checks.json |
| 图片/表 | 数字表重算；定性表保留原引文和旧判断；4图按原数据/原像素/原裁剪重绘 | results/tables/、results/figures/；source_tex/ |
| 干净目录 | OS临时目录脱离工程；新venv继承已装依赖；三条入口exit0；无联网安装 | provenance/CLEAN_ACCEPTANCE.json及3份日志 |
| 纯契约/源码 | 227份源码AST；REFLECT同时间域、空候选与无边界负向检查通过 | results/offline_contract_checks.json |
| 分包完整性 | 26包CRC与逐成员SHA256通过，最大328,866,925字节 | DATA_PACKAGES.json |
| 真实重跑/完整mock | **未通过完整可移植线上入口及全部入口端到端mock**；未执行在线验收 | MISSING_ITEMS.md；ENVIRONMENT.md |

图2–4的重绘保留遮挡和时间域限定，不把可视展示作为新的FULL/PARTIAL裁决。原TeX片段保留；未安装LaTeX，不声称排版字节一致。Table12外部行仅核对存档引用/转录，未联网查外部当前页面。

包内公开副本可能做机器路径脱敏，original_sha256与sha256区分。未改物理描述、标签、假说和修订语义。95个成功slot原先未生成诊断execution_id，保留null，用原slot/task/seed/终态/视频hash定位。

本次依赖解析不代表动态导入闭包已执行通过；老环境的客户端、SQLite、全局指令与freeze门禁仍是可移植重跑障碍。没有绕过它们。外部下载和再分发授权也不假造。
