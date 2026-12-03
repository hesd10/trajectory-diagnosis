"""Deterministic post-run checks and metrics. Does not read Gold."""
import base64
from collections import Counter
from datetime import datetime, timezone
import difflib
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Reports/S1C_VideoRSI_20261020T082428Z"
OLD = ROOT / "Reports/S1B_Diagnosis_20261020T065559Z"
ENG = Path(__file__).parent
def read(p):
    return json.loads(p.read_text(encoding="utf-8"))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p, value):
    with p.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
def write(p, value):
    with p.open("x", encoding="utf-8") as f:
        f.write(value)
def lines(p):
    return [json.loads(s) for s in p.read_text(encoding="utf-8").splitlines()]

lock = read(OUT / "DIAGNOSIS_LOCK.json")
assert all(sha(OUT / n) == h for n, h in lock["sha256"].items())
assert read(OUT / "execution_status.json")["status"] == "COMPLETED"
assert list(read(OUT / "stage_outputs.json")) == ["L1"]
protected = read(ENG / "PROTECTED_BEFORE.json")
assert all(sha(ROOT / p) == h for p, h in protected.items())

wire = lines(OUT / "app_server.jsonl")
oldwire = lines(OLD / "app_server.jsonl")
def sends(rows, method):
    return [r["message"] for r in rows if r["direction"] == "send" and r["message"].get("method") == method]
start = sends(wire, "thread/start")[0]["params"]
oldstart = sends(oldwire, "thread/start")[0]["params"]
policy = (ROOT / "p1/code/s1_diagnostics/observation_policy.md").read_text(encoding="utf-8")
assert start["baseInstructions"] == oldstart["baseInstructions"] + "\n\n" + policy
assert start["dynamicTools"] == oldstart["dynamicTools"]
assert start["model"] == oldstart["model"] == "gpt-6-astra"
assert start["config"]["model_reasoning_effort"] == oldstart["config"]["model_reasoning_effort"] == "high"
turns = sends(wire, "turn/start")
assert len(turns) == 1 and turns[0]["params"]["input"] == sends(oldwire, "turn/start")[0]["params"]["input"]
assert read(OUT / "thread_start.json")["thread"]["id"] != read(OLD / "thread_start.json")["thread"]["id"]
journal = Path(read(OUT / "case_and_version.json")["access_journal"])
events = lines(journal / "access_and_chain.jsonl")
images = []
calls = []
history_snapshots = [e for e in events if e["kind"] == "observation_history_snapshot"]
for request_file in sorted((OUT / "tool_evidence").glob("*_request.json")):
    req = read(request_file)
    resp = read(request_file.with_name(request_file.name.replace("_request", "_response")))
    inbound = next(r["message"] for r in wire if r["direction"] == "receive"
                   and r["message"].get("method") == "item/tool/call"
                   and r["message"]["params"]["callId"] == req["callId"])
    outbound = next(r["message"] for r in wire if r["direction"] == "send"
                    and r["message"].get("id") == inbound["id"] and "result" in r["message"])
    assert outbound["result"] == resp
    args = req["arguments"]
    calls.append({"callId": req["callId"], "request": args, "success": resp["success"]})
    if args["action"] == "evidence":
        assert args["parameters"]["operation"] in ("task", "video_info", "video_frames", "state_image")
    if not resp["success"]:
        continue
    first = json.loads(resp["contentItems"][0]["text"])
    if "evidence" not in first:
        continue
    refs = first["evidence"]
    event = next(e for e in events if e["kind"] == "tool_transport_return" and e["request_id"] == first["request_id"])
    assert refs == event["evidence"]
    for ref, block in zip(refs, resp["contentItems"][1:1+len(refs)]):
        data = (base64.b64decode(block["imageUrl"].split(",", 1)[1], validate=True)
                if block["type"] == "inputImage" else block["text"].encode("utf-8"))
        assert hashlib.sha256(data).hexdigest() == ref["payload_sha256"]
        assert ref["case_key"] == read(OUT / "case_and_version.json")["case"]["case_key"]
        if block["type"] == "inputImage":
            images.append(ref)
    hs = json.loads(resp["contentItems"][-1]["text"])["observation_history"]
    snapshot = next(e for e in history_snapshots if e["sequence"] > event["sequence"])
    assert hs["windows"] == [
        {k: v for k, v in row.items() if k not in ("evidence_refs", "novel_evidence_refs")}
        for row in snapshot["history"]["windows"]]
    assert all(row["log_sequence"] <= event["sequence"] for row in hs["windows"])

history = read(OUT / "OBSERVATION_HISTORY.json")
assert history == history_snapshots[-1]["history"]
assert len(images) == sum(row["image_blocks"] for row in history["windows"])
ledger = read(OUT / "QUESTION_LEDGER.json")
oldledger = read(OLD / "S1B_QUESTION_LEDGER.json")
oldrefs = []
for p in sorted((OLD / "tool_evidence").glob("*_response.json")):
    v = read(p)
    if v["success"]:
        meta = json.loads(v["contentItems"][0]["text"])
        oldrefs += [r for r in meta.get("evidence", []) if r["kind"] in ("video_frame", "state_image")]
def visual_key(ref):
    loc = ref["locator"]
    return (ref["kind"], ref["source_sha256"], loc.get("frame_index"),
            loc.get("tool_step"), tuple(loc.get("crop") or ()), ref["payload_sha256"])
oldkeys = {visual_key(r) for r in oldrefs}
newkeys = {visual_key(r) for r in images}
newpts = {r["locator"]["video_time_s"] for r in images if r["kind"] == "video_frame"}
oldpts = {r["locator"]["video_time_s"] for r in oldrefs if r["kind"] == "video_frame"}
def usage(path):
    status = read(path / "execution_status.json")
    return status["usage"][status["thread"]]["total"]
stats = {
    "baseline": {"image_blocks": len(oldrefs), "unique_visual_keys": len(oldkeys),
                 "unique_video_pts": len(oldpts), "questions": len(oldledger),
                 "question_statuses": dict(Counter(q["status"] for q in oldledger.values())),
                 "segments": len(read(OLD / "stage_outputs.json")["L1"]["segments"]),
                 "tool_calls": len(list((OLD / "tool_evidence").glob("*_request.json"))),
                 "elapsed_s": read(OLD / "execution_status.json")["stages"][0]["elapsed_s"],
                 "usage": usage(OLD)},
    "enhanced": {"image_blocks": len(images), "unique_visual_keys": len(newkeys),
                 "unique_video_pts": len(newpts), "questions": len(ledger),
                 "question_statuses": dict(Counter(q["status"] for q in ledger.values())),
                 "segments": len(read(OUT / "stage_outputs.json")["L1"]["segments"]),
                 "tool_calls": len(calls),
                 "elapsed_s": read(OUT / "execution_status.json")["elapsed_s"],
                 "usage": usage(OUT),
                 "video_image_blocks": sum(r["kind"] == "video_frame" for r in images),
                 "state_image_blocks": sum(r["kind"] == "state_image" for r in images),
                 "cropped_blocks": sum(bool(r["locator"].get("crop")) for r in images)},
    "comparison": {"shared_visual_keys": len(oldkeys & newkeys),
                   "enhanced_unique_not_in_baseline": len(newkeys - oldkeys),
                   "new_video_pts": sorted(newpts-oldpts),
                   "shared_video_pts": sorted(newpts & oldpts)},
    "new_evidence_is_not_by_itself_semantic_improvement": True,
}
save(OUT / "COMPARISON_METRICS.json", stats)
save(OUT / "TOOL_ACCESS_INDEX.json", calls)
save(OUT / "TRANSPORT_AND_ISOLATION_CHECK.json", {
    "passed": True, "original_prompt_plus_only_generic_policy": True,
    "initial_task_input_identical_to_baseline": True, "fresh_thread": True,
    "same_model_effort_tool_spec": True, "one_model_turn": True,
    "all_tool_responses_match_stdio": True, "all_image_hashes_match_evidence": True,
    "history_reconciled_to_actual_log": True, "history_contains_no_future_access": True,
    "no_state_progress_trace_requests": True, "protected_files_unchanged": len(protected),
    "Gold_not_provided_by_engineering_inputs": True,
    "strict_internal_isolation_proof": False,
    "limitation": "Native Codex internal instruction/tool inventory not fully observable; exploratory Pilot."
})
diff = ""
for name in ["observation_history.py", "observation_policy.md"]:
    p = ROOT / "p1/code/s1_diagnostics" / name
    diff += "".join(difflib.unified_diff([], p.read_text(encoding="utf-8").splitlines(keepends=True),
                                       fromfile="/dev/null", tofile="p1/code/s1_diagnostics/" + name))
write(OUT / "MINIMAL_CODE_DIFF.patch", diff)
save(OUT / "POST_RUN_VERIFICATION.json", {
    "verified_at": datetime.now(timezone.utc).isoformat(), "diagnosis_lock_sha256": sha(OUT / "DIAGNOSIS_LOCK.json"),
    "protected_before_manifest_sha256": sha(ENG / "PROTECTED_BEFORE.json"),
    "all_protected_sources_match": True, "Gold_read_by_this_verifier": False,
})
sys.stdout.reconfigure(encoding="utf-8")
print(json.dumps(stats, ensure_ascii=False))
