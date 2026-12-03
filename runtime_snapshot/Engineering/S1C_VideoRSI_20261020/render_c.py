"""Render locked L1 verbatim and timing; no Gold access."""
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Reports/S1C_VideoRSI_20261020T082428Z"
OLD = ROOT / "Reports/S1B_Diagnosis_20261020T065559Z"
def read(p):
    return json.loads(p.read_text(encoding="utf-8"))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p, value):
    with p.open("x", encoding="utf-8") as f:
        f.write(value)

answer = read(OUT / "stage_outputs.json")["L1"]
text = "# 增强版 L1 完整锁定提交（Astra 原文）\n\n仅将 JSON 字段排版为 Markdown，未改写模型观察或不确定性。模型 Turn 最后的短回答另见 L1_ASTRA_RAW_OUTPUT.md。\n\n"
text += "## 任务约束\n\n" + answer["task_grounding"] + "\n\n"
for s in answer["segments"]:
    text += f"## {s['start_s']}–{s['end_s']} 秒\n\n{s['description']}\n\n不确定性：{s['uncertainty']}\n\n证据：{', '.join(s['evidence_refs'])}\n\n"
text += "## 观察缺口\n\n" + "\n\n".join(answer["coverage_gaps"]) + "\n"
write(OUT / "L1_LOCKED_READABLE.md", text)
timing = {}
for name, path in [("baseline", OLD), ("enhanced", OUT)]:
    rows = [json.loads(s) for s in (path / "app_server.jsonl").read_text(encoding="utf-8").splitlines()]
    start = next(r["elapsed_s"] for r in rows if r["direction"] == "send" and r["message"].get("method") == "turn/start")
    end = next(r["elapsed_s"] for r in rows if r["direction"] == "receive" and r["message"].get("method") == "turn/completed")
    timing[name] = {"turn_start_elapsed_s": start, "turn_completed_elapsed_s": end, "turn_duration_s": end-start}
write(OUT / "COMPARISON_TIMING.json", json.dumps(timing, indent=2))
write(OUT / "README_审阅入口.md", """# 审阅顺序

1. `S1C_RESULT_REPORT.md`：结果、实际改动与建议。
2. `L1_LOCKED_READABLE.md`：完整8段 Astra 原文；`L1_ASTRA_RAW_OUTPUT.md` 仅为最后短回答。
3. `OBSERVATION_HISTORY.json`、`QUESTION_LEDGER.json`：真实访问历史与模型判断。
4. `COMPARISON_METRICS.json`、`COMPARISON_TIMING.json`：旧新用量、图像、时间；旧 L1 不重跑。
5. `tool_evidence/`、`app_server.jsonl`：实际请求、图片响应、原始模型输入输出。
6. `MINIMAL_CODE_DIFF.patch`、`TRANSPORT_AND_ISOLATION_CHECK.json`：最小模块 Diff 及直接相关核验。

Frozen Gold 对照位于独立 PrivateEvaluation 目录及私有审阅包，不进入普通外审包或诊断输入。所有结论均针对这一条开发 Pilot，不代表统计显著性或泛化。没有执行增强版 L2–L4。
""")
lock = read(OUT / "DIAGNOSIS_LOCK.json")
assert all(sha(OUT / n) == h for n, h in lock["sha256"].items())
write(OUT / "RESULT_MANIFEST.json", json.dumps({
    "diagnosis_lock_sha256": sha(OUT / "DIAGNOSIS_LOCK.json"),
    "files": {p.relative_to(OUT).as_posix(): sha(p) for p in OUT.rglob("*") if p.is_file()}
}, ensure_ascii=False, indent=2))
print(json.dumps(timing))
