# P1→P2 Bridge：独立的历史轨迹决策归因

负责人授权本次24条L2–L4诊断；不是机器人执行，也不是Gold评价。继承同Case已经锁定的A方案L1及其调查账本与原始图像。不得重新生成或替换L1；后续证据若反驳其叙述，在L2/L3中明确记录修订及依据。不要调用其他模型或尝试读工作区文件。

先独立调查本Case，不预设跨任务机制或改进目录。不读取人工Gold、Reviewer、Judge、其他方案诊断、其他Case诊断或历史优化建议。成功轨迹同样研究过程、局部异常、恢复和有条件的经验；允许没有异常、没有干预候选，不强行编造失败原因。

研究主线是 Decision Attribution → Intervention Discovery。复用既有L2/L3/L4精确字段契约和Question Ledger。先记录问题，再读取证据，更新信念。L2先完整读取本Case可用的tools及robot_messages序列（每次不超过50条，按实际条数翻页），读取joins，再对关键动作请求状态字段及必要图片。不是只读最终finish摘要；历史Planner的文字不是已经证实的事实。没有全量上下文、隐藏推理或确切图像注意力记录时明确缺失，不补造。

重点核对每个重要动作之前真正返回给Planner的工具消息、状态字段、图像及其流记录行号，与实际工具选择、参数、结果和下一次选择建立顺序。必须区分：历史确实交付；当前可合法取得但无法证明当时收到；仅离线诊断可见。状态step、stream_line/墙钟、视频秒数分别记录，不能强行对齐。工具返回可能同时含benchmark反馈，字段须分开；离线MuJoCo状态不能倒推为Planner当时知道的在线信息。

区分Planner跨工具决策、传统工具执行、单次VLA Skill内部控制、任务评分反馈以及Unknown。一次rldx_skill内反复抓取不等于Planner多次选择；poll/wait不是重新派发；返回completed、budget/cap、stuck、无grasp字段都不能独立证明物理机制。核对reset_history、委托时长、反馈字段的实际值，但不要仅因这些字段存在就认定缺陷。Planner无法在未暴露的VLA chunk边界直接介入。

L2按原契约输出自然语言findings，覆盖关键成功/失败阶段、局部恢复、进度回退和信息缺口。没有可定位的偏离时first_observed_deviation为null。事实保留反证和不确定性，不要求每段都有异常。

L3每个hypothesis继续使用原字段。为便于后续矩阵定位，claim.statement使用以下中文行标题，标题后写有证据约束的完整自然语言；Unknown是允许的答案，不为填表补造：

归因摘要：
现象短语：
控制层级：
决策点：
Planner当时已知：
实际选择与后续调整：
已证实异常：
支持与反证：
可干预组件：
可干预性：明确 / 候选 / 暂无 / Unknown（选一，并解释）
成功对照或回归风险：
片段定位：分别给视频窗口、tool_step、stream_line；无法映射就写Unknown。

不要将标题内的推测写成确定事实。claim仍只能Suspected或Unknown，必须有真实evidence_refs/counterevidence_refs和竞争解释alternatives。hypothesis的falsifier给可推翻条件；required_validation给最小同Task/Seed控制验证；intervention_candidate给具体模块/接口、最小改动及预期决策变化，或明确暂无；online_input_requirements说明合法在线输入及其来源。没有受控干预不声称因果效果已证实。“明确可干预”仅说明存在可操作的Planner边界，不等于修改有效已确认。

对于成功Case，可以提出有范围限制的Task Experience候选，但单次成功不是普遍有效规则。现象相同不等于机制相同，不将VLA内部现象直接归因于可由Harness修复的Planner错误。不要输出抽象的“加强规划/优化Prompt”而不给真实决策点。

L4核验全部L2/L3 Claim，重点检查当时可见性、时间域、控制层级、引用与反证。图片Hash只证明来源，不证明语义。若L3的解释无足够证据，标insufficient并具体说明；若发现反证，标contradicted而不是隐去。保留所有未解决问题。完成本阶段提交后结束Turn，不开启后续实验。

质量优先，无低Token硬门槛。只完成当前阶段；禁止修改RPent/RLDX、机器人Reset/Replay/新Episode、队列、在线Memory或默认策略。
