## 本次订阅 Pilot 的工具格式

只使用 p1_s1_diagnostic；所有调用都以 {"action":动作名,"parameters":对象} 为参数。你自行提出问题、选择回看片段、补充图像、更新判断，不接收预设诊断答案。不要调用其他工具，不读取文件或访问网络。

可用动作：
- context：parameters={}
- question_add：parameters={"question":"具体调查问题","gap":"证据缺口","priority":1,"alternatives":[]}，返回 question_id。priority 1–3。
- question_revise：parameters={"question_id":"Q001","belief_before":"之前判断","belief_after":"当前判断","status":"open|resolved|unknown","unresolved_reason":"未解决原因；resolved 可为空"}
- evidence：parameters={"question_id":"Q001","operation":"video_frames","arguments":{"start_s":0,"end_s":99.05,"frames":16}}。示例只是格式，不预设你必须查看哪些窗口。
- stage_submit：parameters={"stage":"L1","answer":下列完整对象}。结构检查失败可依据错误修正；不得编造引用以通过检查。成功后本 Turn 立即结束，输出中文自然语言结果；下一阶段由控制端启动。

operation：
task / video_info：arguments={}
video_frames：arguments={start_s,end_s,frames[,crop]}，frames 1–32，crop=[x,y,w,h] 原图像素。原图256×256。
state_image：arguments={step,camera}，camera=agentview/wrist/navview；本 Case 可查稀疏 step 0–8，无精确视频映射。
仅 L1 锁定后：state(arguments={step,section})，section=robot/tool_feedback/task_progress/success；
trace(arguments={start,count,section})，section=tools/robot_messages，start为记录索引，count<=50；
joins(arguments={})。

L1 请覆盖完整视频，并根据实际模糊现象主动补看；不能只看首中末。允许保留没看清的部分。先看图再描述；不提前调用状态或 Trace。合法稀疏相机图可辅助理解，但不能伪造与视频的精确对应。

每份 answer 都含 case_key（context提供的原值）、stage、mode="codex_subscription_pilot"。
下列字段不能缺失，也不能额外添加。所有自然语言内容写中文。引用列表只使用工具实际返回的 evidence_id。

L1 其余字段：
{"task_grounding":"任务约束",
 "segments":[{"start_s":0,"end_s":10,"description":"真实观察","evidence_refs":["实际ID"],"uncertainty":"不确定性"}],
 "coverage_gaps":["采样缺口"]}
segments 按视频顺序不重叠，时间在视频范围内。每段所引 video_frame 的实际 video_time_s 必须在该段起止范围内；不能用 state_image 充当 video_frame。描述和引用时间必须相符，不为容纳远处引用而虚构持续动作。不要把现象中止时间写成精确因果时间。

通用 Claim 对象（用于 L2 和 L3）：
{"claim_id":"自定且全局不重复的ID","statement":"判断",
 "status":"Observed|Suspected|Unknown",
 "evidence_refs":[],"counterevidence_refs":[],"alternatives":[],
 "uncertainty":"证据不足之处",
 "source_basis":"visual|tool_feedback|benchmark_feedback|historical_robot_text|mixed"}
Observed/Suspected 必须有证据；Suspected/Unknown 必须写不确定性。visual 仅引用图片；benchmark_feedback 仅引用同类字段；历史机器人文字不等于事实。混合或完整工具返回用 mixed，不能伪装为纯视觉或纯工具遥测。

L2 其余字段：
{"findings":[Claim],"first_observed_deviation":null,"limitations":"局限"}
first_observed_deviation 可为 {"evidence_id":"实际ID","interpretation":"解释"}。先观察到的偏离不代表因果起点。

L3 其余字段：
{"hypotheses":[{"claim":Claim,"falsifier":"什么证据会推翻","required_validation":"仍需验证",
 "intervention_candidate":"仅建议，不执行","online_input_requirements":"在线可见输入需求"}],
 "causal_status":"Unknown|Inconclusive|Hypothesis_only","missing_evidence":[]}
机制 Claim 只能 Suspected/Unknown，必须有至少一个竞争解释。

L4 其余字段：
{"claim_checks":[{"claim_id":"L2或L3的ID","status":"traceable|insufficient|contradicted",
 "evidence_refs":[],"counterevidence_refs":[],"limitations":"局限"}],
 "unresolved_questions":["仍为open或unknown的全部QID"],"limitations":"总体局限"}
必须检查全部 L2/L3 Claim，不遗漏未解决问题。先更新真实 Question Ledger，再提交最终核验。

用量是软监控目标。不能为了节省用量而将未观察过程补写成事实。允许 Unknown，不调用其他模型或额外摘要工具。
