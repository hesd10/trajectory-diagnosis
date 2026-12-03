"""Verify four locked runs and render original L1s. Never reads Gold."""
from collections import Counter
from datetime import datetime, timezone
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENG = Path(__file__).parent
def read(p):
    return json.loads(p.read_text(encoding="utf-8"))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p, v):
    with p.open("x", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=2)
def write(p, s):
    with p.open("x", encoding="utf-8") as f:
        f.write(s)
def rows(p):
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines()]

plan = read(Path(read(ENG / "PLAN_POINTER.json")["path"]))
OUT = Path(plan["output"])
all_locked = read(OUT / "ALL_FOUR_LOCKED.json")
assert all(sha(OUT / n / "DIAGNOSIS_LOCK.json") == h for n, h in all_locked["locks"].items())
assert all(sha(ROOT / p) == h for p, h in plan["frozen_code"].items())
policy = (ROOT / "p1/code/s1_diagnostics/observation_policy.md").read_text(encoding="utf-8")
metrics = {}
threads = []
inputs = {}
visuals = {}
checks = {}
for job in plan["jobs"]:
    name = job["id"]
    out = OUT / name
    lock = read(out / "DIAGNOSIS_LOCK.json")
    assert all(sha(out / p) == h for p, h in lock["sha256"].items())
    status = read(out / "execution_status.json")
    assert status["status"] == "COMPLETED" and status["stages"] == ["L1"]
    version = read(out / "case_and_version.json")
    case = version["case"]
    wires = rows(out / "app_server.jsonl")
    sent = [e["message"] for e in wires if e["direction"] == "send"]
    received = [e["message"] for e in wires if e["direction"] == "receive"]
    starts = [m for m in sent if m.get("method") == "thread/start"]
    turns = [m for m in sent if m.get("method") == "turn/start"]
    assert len(starts) == len(turns) == 1
    params = starts[0]["params"]
    assert params["model"] == "gpt-6-astra" and params["config"]["model_reasoning_effort"] == "high"
    assert params["ephemeral"] is True
    inputs[name] = {"instructions": params["baseInstructions"], "initial": turns[0]["params"]["input"],
                    "tools": params["dynamicTools"]}
    threads.append(status["thread"])
    journal = Path(version["access_journal"])
    events = rows(journal / "access_and_chain.jsonl")
    returned = [e for e in events if e["kind"] == "tool_transport_return"]
    assert all(e["operation"] in ("task", "video_info", "video_frames", "state_image") for e in returned)
    snapshots = [e for e in events if e["kind"] == "observation_history_snapshot"]
    assert bool(snapshots) == (job["variant"] == "B")
    image_refs = []
    attempts = []
    for request_file in sorted((out / "tool_evidence").glob("*_request.json")):
        request = read(request_file)
        response = read(request_file.with_name(request_file.name.replace("_request", "_response")))
        incoming = next(m for m in received if m.get("method") == "item/tool/call"
                        and m["params"]["callId"] == request["callId"])
        outgoing = next(m for m in sent if "result" in m and m.get("id") == incoming["id"])
        assert outgoing["result"] == response
        attempts.append({"callId": request["callId"], "arguments": request["arguments"], "success": response["success"]})
        if not response["success"]:
            continue
        first = json.loads(response["contentItems"][0]["text"])
        if "evidence" not in first:
            continue
        refs = first["evidence"]
        access = next(e for e in returned if e["request_id"] == first["request_id"])
        assert refs == access["evidence"]
        for ref, block in zip(refs, response["contentItems"][1:1+len(refs)]):
            data = base64.b64decode(block["imageUrl"].split(",", 1)[1], validate=True) if block["type"] == "inputImage" else block["text"].encode("utf-8")
            assert hashlib.sha256(data).hexdigest() == ref["payload_sha256"]
            assert ref["case_key"] == case["case_key"]
            source = next(f for f in case["files"] if f["name"] == ref["source_name"])
            assert source["sha256"] == ref["source_sha256"]
            if block["type"] == "inputImage":
                image_refs.append(ref)
        if job["variant"] == "B":
            history = json.loads(response["contentItems"][-1]["text"])["observation_history"]
            assert all(w["log_sequence"] <= access["sequence"] for w in history["windows"])
    history = read(out / "OBSERVATION_HISTORY.json")
    if snapshots:
        assert history == snapshots[-1]["history"]
    assert sum(w["image_blocks"] for w in history["windows"]) == len(image_refs)
    for w in history["windows"]:
        access = next(e for e in returned if e["sequence"] == w["log_sequence"])
        assert w["evidence_refs"] == [r["evidence_id"] for r in access["evidence"] if r["kind"] in ("video_frame", "state_image")]
    answer = read(out / "stage_outputs.json")["L1"]
    ledger = read(out / "QUESTION_LEDGER.json")
    usage = status["usage"][status["thread"]]["total"]
    start = next(e["elapsed_s"] for e in wires if e["direction"] == "send" and e["message"].get("method") == "turn/start")
    end = next(e["elapsed_s"] for e in wires if e["direction"] == "receive" and e["message"].get("method") == "turn/completed")
    def key(ref):
        loc = ref["locator"]
        return (ref["source_sha256"], loc.get("frame_index"), loc.get("tool_step"),
                tuple(loc.get("crop") or ()), ref["payload_sha256"])
    visuals[name] = {key(r) for r in image_refs}
    metrics[name] = {
        "variant": job["variant"], "case_key": case["case_key"], "video_sha256": case["video_sha256"],
        "thread": status["thread"], "segments": len(answer["segments"]),
        "image_blocks": len(image_refs), "unique_visual_keys": len(visuals[name]),
        "unique_video_pts": len({r["locator"]["video_time_s"] for r in image_refs if r["kind"] == "video_frame"}),
        "state_images": sum(r["kind"] == "state_image" for r in image_refs),
        "cropped_images": sum(bool(r["locator"].get("crop")) for r in image_refs),
        "tool_calls": len(attempts), "failed_tool_responses": sum(not a["success"] for a in attempts),
        "questions": len(ledger), "question_statuses": dict(Counter(q["status"] for q in ledger.values())),
        "turn_elapsed_s": end-start, "run_elapsed_s": status["elapsed_s"], "usage": usage,
        "observed_windows": history["windows"],
    }
    save(out / "TOOL_ACCESS_INDEX.json", attempts)
    text = f"# {job['case_name']} · {job['variant']}：锁定 L1 原文\n\n以下逐字段排版，不改写模型判断；Turn 结束的短回答另见 L1_ASTRA_RAW_OUTPUT.md。\n\n## 任务约束\n\n{answer['task_grounding']}\n\n"
    for seg in answer["segments"]:
        text += f"## {seg['start_s']}–{seg['end_s']} 秒\n\n{seg['description']}\n\n不确定性：{seg['uncertainty']}\n\n证据：{', '.join(seg['evidence_refs'])}\n\n"
    text += "## 观察缺口\n\n" + "\n\n".join(answer["coverage_gaps"]) + "\n"
    write(out / "L1_LOCKED_READABLE.md", text)
    checks[name] = {"locked": True, "image_hashes_and_stdio": True, "history_matches_actual_access": True,
                    "A_history_injected": False, "B_history_injected": job["variant"] == "B",
                    "L1_evidence_only": True, "one_turn": True, "failed_responses": metrics[name]["failed_tool_responses"]}

assert len(set(threads)) == 4
pairs = {}
for entry in plan["cases"]:
    name = entry["name"]
    a, b = name + "__A", name + "__B"
    assert inputs[b]["instructions"] == inputs[a]["instructions"] + "\n\n" + policy
    assert inputs[a]["initial"] == inputs[b]["initial"] and inputs[a]["tools"] == inputs[b]["tools"]
    assert metrics[a]["video_sha256"] == metrics[b]["video_sha256"] == entry["case"]["video_sha256"]
    assert all(sha(ROOT / "Evidence/G0_Pilot_20261020" / p) == h for p, h in entry["material_hashes"].items())
    pairs[name] = {"shared_visual_keys": len(visuals[a] & visuals[b]),
                   "B_visual_keys_not_in_A": len(visuals[b]-visuals[a]),
                   "A_visual_keys_not_in_B": len(visuals[a]-visuals[b])}
save(OUT / "CROSS_TASK_METRICS.json", {"runs": metrics, "pair_visual_overlap": pairs})
save(OUT / "VERIFICATION.json", {
    "verified_at": datetime.now(timezone.utc).isoformat(), "all_four_locked": True,
    "all_four_fresh_threads": True, "AB_only_history_policy_difference": True,
    "same_task_case_video_tools_contract": True, "frozen_code_unchanged": True,
    "raw_materials_unchanged": True, "Gold_not_read_by_verifier": True, "runs": checks,
    "strict_blind_test": False, "native_internal_instruction_inventory_not_fully_observable": True,
    "fixed_AB_order_single_run_limitation": True})
print(json.dumps({n: {k: v for k, v in m.items() if k != "observed_windows"} for n, m in metrics.items()}, ensure_ascii=True))
