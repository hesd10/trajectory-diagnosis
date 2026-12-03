"""Verify fixed-image delivery, render verbatim L1, then export separate offline evaluation."""
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENG = Path(__file__).parent
def read(p):
    return json.loads(p.read_text(encoding="utf-8"))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p, obj):
    with p.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
def copy(source, dest):
    with dest.open("xb") as f:
        f.write(source.read_bytes())

plan = read(Path(read(ENG / "PLAN_POINTER.json")["path"]))
OUT = Path(plan["output"])
locked = read(OUT / "BOTH_LOCKED.json")
assert all(sha(OUT / n / "DIAGNOSIS_LOCK.json") == h for n, h in locked["locks"].items())
assert all(sha(ROOT / p) == h for p, h in plan["protected_sha256"].items())
assert all(sha(ROOT / p) == h for p, h in plan["frozen_code"].items())
metrics = {}
threads = []
checks = {}
for job in plan["jobs"]:
    out = OUT / job["name"]
    lock = read(out / "DIAGNOSIS_LOCK.json")
    assert all(sha(out / n) == h for n, h in lock["sha256"].items())
    status = read(out / "execution_status.json")
    assert status["status"] == "COMPLETED" and status["stages"] == ["L1"]
    assert status["additional_image_blocks"] == 0
    threads.append(status["thread"])
    rows = [json.loads(line) for line in (out / "app_server.jsonl").open(encoding="utf-8")]
    sent = [r["message"] for r in rows if r["direction"] == "send"]
    turns = [m for m in sent if m.get("method") == "turn/start"]
    starts = [m for m in sent if m.get("method") == "thread/start"]
    assert len(turns) == len(starts) == 1
    p = starts[0]["params"]
    assert p["model"] == "gpt-6-astra" and p["config"]["model_reasoning_effort"] == "high"
    assert p["ephemeral"] and p["developerInstructions"] == ""
    assert p["baseInstructions"] == (out / "MODEL_INSTRUCTIONS.md").read_text(encoding="utf-8")
    assert "evidence" not in p["dynamicTools"][0]["inputSchema"]["properties"]["action"]["enum"]
    inputs = turns[0]["params"]["input"]
    manifest = read(out / "FIXED_EVIDENCE.json")
    assert len(inputs) == 1 + 2*len(manifest)
    for i, item in enumerate(manifest):
        meta, block = inputs[1+2*i:3+2*i]
        ref = item["reference"]
        assert meta["type"] == "text" and block["type"] == "image"
        assert json.loads(meta["text"]) == {
            "ordinal": item["ordinal"], "evidence_id": ref["evidence_id"],
            "source_sha256": ref["source_sha256"], "kind": ref["kind"], "locator": ref["locator"]}
        assert hashlib.sha256(base64.b64decode(block["url"].split(",", 1)[1])).hexdigest() == ref["payload_sha256"]
        assert sha(out / item["file"]) == ref["payload_sha256"]
    attempts = []
    for file in sorted((out / "tool_evidence").glob("*_request.json")):
        req = read(file)
        resp = read(file.with_name(file.name.replace("_request", "_response")))
        incoming = next(r["message"] for r in rows if r["direction"] == "receive" and
            r["message"].get("method") == "item/tool/call" and r["message"]["params"]["callId"] == req["callId"])
        actual = next(m["result"] for m in sent if m.get("id") == incoming["id"] and "result" in m)
        assert actual == resp
        assert all(b["type"] != "inputImage" for b in resp["contentItems"])
        assert req["arguments"]["action"] in ["context", "question_add", "question_revise", "stage_submit"]
        attempts.append({"action": req["arguments"]["action"], "success": resp["success"]})
    assert all(sha(ROOT / "Evidence/G0_Pilot_20261020" / p) == h for p, h in job["material_hashes"].items())
    answer = read(out / "stage_outputs.json")["L1"]
    text = f"# {job['name']} · S1-D 固定图像 L1 原文\n\n以下仅逐字段排版，不改写模型判断。末次聊天回答另见 L1_ASTRA_RAW_OUTPUT.md。\n\n## 任务约束\n\n{answer['task_grounding']}\n\n"
    for seg in answer["segments"]:
        text += f"## {seg['start_s']}–{seg['end_s']} 秒\n\n{seg['description']}\n\n不确定性：{seg['uncertainty']}\n\n证据：{', '.join(seg['evidence_refs'])}\n\n"
    text += "## 观察缺口\n\n" + "\n\n".join(answer["coverage_gaps"]) + "\n"
    with (out / "L1_LOCKED_READABLE.md").open("x", encoding="utf-8") as f:
        f.write(text)
    begin = next(r["elapsed_s"] for r in rows if r["direction"] == "send" and r["message"].get("method") == "turn/start")
    end = next(r["elapsed_s"] for r in rows if r["direction"] == "receive" and r["message"].get("method") == "turn/completed")
    metrics[job["name"]] = {
        "thread": status["thread"], "images": len(manifest), "additional_images": 0,
        "unique_png_hashes": len({m["reference"]["payload_sha256"] for m in manifest}),
        "segments": len(answer["segments"]), "tools": attempts,
        "turn_elapsed_s": end-begin, "run_elapsed_s": status["elapsed_s"],
        "usage": status["usage"][status["thread"]]["total"],
        "questions": len(read(out / "QUESTION_LEDGER.json"))}
    checks[job["name"]] = {"exact_original_A_bytes_order_and_timestamps": True,
        "only_L1": True, "additional_evidence": False, "raw_sources_unchanged": True}
assert len(set(threads)) == 2
save(OUT / "METRICS.json", metrics)
save(OUT / "VERIFICATION.json", {
    "time": datetime.now(timezone.utc).isoformat(), "both_locked": True,
    "two_fresh_threads_one_turn_each": True, "old_outputs_Gold_and_frozen_code_unchanged": True,
    "Gold_not_parsed_or_injected_before_locks": True, "Gold_before_run_access": "SHA256 integrity snapshot only", "runs": checks,
    "strict_blind_test": False,
    "limitation": "Raw image bytes and original PTS are controlled; upfront delivery versus original adaptive delivery is an additional difference. Native internals not fully observable."})

# Separate offline export starts only here, after both model processes ended and locks verified.
private = ROOT / "PrivateEvaluation" / OUT.name
private.mkdir(exist_ok=False)
frozen = ROOT / "Reports/G0_Pilot_Gold_v1_Frozen_20261020"
hashes = read(frozen / "SHA256SUMS.json")
assert all(sha(frozen / n) == v["sha256"] for n, v in hashes.items())
gold_manifest = read(frozen / "CASE_MANIFEST.json")
sources = {}
for job in plan["jobs"]:
    case = job["case"]
    matches = [g for g in gold_manifest["cases"] if g["identity"] == case["identity"] and g["cohort"] == case["cohort"]]
    assert len(matches) == 1
    gold = matches[0]
    assert gold["video_sha256"] == case["video_sha256"] and gold["origin"] == case["origin"]
    src = frozen / gold["frozen_file"]
    assert sha(src) == gold["sha256"]
    copy(src, private / (job["name"] + "__GOLD.json"))
    sources[str(src.relative_to(ROOT))] = sha(src)
    for variant, folder in [("A", Path(job["source"])), ("B", Path(job["source"].replace("__A", "__B"))), ("D", OUT / job["name"])]:
        for file, suffix in [("stage_outputs.json", "__L1.json"), ("L1_LOCKED_READABLE.md", "__L1.md")]:
            src = folder / file
            copy(src, private / (job["name"] + "__" + variant + suffix))
            sources[str(src.relative_to(ROOT))] = sha(src)
save(private / "EVALUATION_PROVENANCE.json", {
    "time": datetime.now(timezone.utc).isoformat(), "both_locked_at": locked["locked_at"],
    "actor": "Engineering controller, separate offline comparison; no additional model calls",
    "feedback_to_models": False, "human_accepted": False, "source_sha256": sources,
    "primary_comparator": "A, exactly same images and PTS; B is secondary with different images",
    "Gold_unchanged": True, "not_independent_Heldout": True})
print(json.dumps({"output": str(OUT), "private": str(private), "metrics": metrics}, ensure_ascii=True))
