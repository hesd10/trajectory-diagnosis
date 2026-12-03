"""Fixed-image configuration experiment; existing transport and L1 validator unchanged."""
import base64
import copy
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time
from PIL import Image

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
ENG = Path(__file__).parent
sys.path.insert(0, str(ROOT / "Engineering/S1C_CrossTask_20261020"))
from run_cross import catalog, setup, prompts, read, sha, restricted_read
from s1_subscription_transport import OfficialCodex, write_json
from s1_diagnostics.subscription_binding import SubscriptionBinding, SPEC
from s1_diagnostics.interface import P1ToolBinding

SOURCE = ROOT / "Reports/S1C_CrossTask_20261020T084342Z"
JOBS = ["StoreLeftoversInBowl_s2__B0", "DeliverStraw_s1__B0R"]
EXPECTED = [93, 77]
ALLOWED = ["context", "question_add", "question_revise", "stage_submit"]
FIXED_SPEC = copy.deepcopy(SPEC)
FIXED_SPEC["inputSchema"]["properties"]["action"]["enum"] = ALLOWED
FIXED_SPEC["description"] = "Use already supplied fixed images, record unresolved questions and submit L1. No evidence retrieval."

class FixedBinding(P1ToolBinding):
    def call(self, request):
        if request.get("action") not in ALLOWED:
            return {"isError": True, "content": [{"type": "text", "text":
                "Fixed evidence only. No new images, state, trace, scores or arbitrary files. Record missing evidence without fetching it."}]}
        return super().call(request)

def wire_image_hashes(path):
    values = []
    for line in path.open(encoding="utf-8"):
        row = json.loads(line)
        if row["direction"] != "send":
            continue
        result = row["message"].get("result", {})
        for b in result.get("contentItems", []):
            if b["type"] == "inputImage":
                values.append(hashlib.sha256(base64.b64decode(b["imageUrl"].split(",", 1)[1])).hexdigest())
    return values

def prepare():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "Reports" / ("S1D_TaskGrounded_" + stamp)
    out.mkdir(exist_ok=False)
    old_plan = read(SOURCE / "PLAN.json")
    frozen = old_plan["frozen_code"]
    assert all(sha(ROOT / p) == h for p, h in frozen.items())
    jobs = []
    protected = {}
    for folder in [SOURCE, ROOT / "Reports/G0_Pilot_Gold_v1_Frozen_20261020"]:
        protected.update({str(p.relative_to(ROOT)): sha(p) for p in folder.rglob("*") if p.is_file()})
    for idx, name in enumerate(JOBS):
        old = SOURCE / (name + "__A")
        lock = read(old / "DIAGNOSIS_LOCK.json")
        assert all(sha(old / p) == h for p, h in lock["sha256"].items())
        entry = next(c for c in old_plan["cases"] if c["name"] == name)
        case = catalog().select(entry["case"]["cohort"], entry["case"]["identity"])
        assert case == entry["case"]
        dest = out / name
        dest.mkdir()
        (dest / "fixed_images").mkdir()
        manifest = []
        # Selection is mechanical: A only, original call order, all image blocks, duplicates retained.
        for response in sorted((old / "tool_evidence").glob("*_response.json")):
            r = read(response)
            if not r["success"]:
                continue
            blocks = [b for b in r["contentItems"] if b["type"] == "inputImage"]
            if not blocks:
                continue
            refs = json.loads(r["contentItems"][0]["text"])["evidence"]
            assert len(refs) == len(blocks)
            for ref, block in zip(refs, blocks):
                assert ref["kind"] == "video_frame" and ref["case_key"] == case["case_key"]
                assert ref["source_sha256"] == case["video_sha256"]
                data = base64.b64decode(block["imageUrl"].split(",", 1)[1], validate=True)
                assert hashlib.sha256(data).hexdigest() == ref["payload_sha256"]
                assert len(data) == ref["payload_bytes"]
                im = Image.open(io.BytesIO(data))
                assert list(im.size) == ref["locator"]["image_size"] and im.format == "PNG"
                im.verify()
                file = f"fixed_images/{len(manifest)+1:03d}.png"
                with (dest / file).open("xb") as f:
                    f.write(data)
                manifest.append({"ordinal": len(manifest)+1, "file": file, "reference": ref,
                                 "source_response": str(response.relative_to(ROOT)),
                                 "source_response_sha256": sha(response)})
        assert len(manifest) == EXPECTED[idx]
        assert [m["reference"]["payload_sha256"] for m in manifest] == wire_image_hashes(old / "app_server.jsonl")
        write_json(dest / "FIXED_EVIDENCE.json", manifest)
        s = setup(case, catalog(), "s1d-test-" + stamp + "-" + name)
        test = FixedBinding(s)
        for operation in ["video_frames", "state", "trace", "state_image"]:
            denied = test.call({"action": "evidence", "parameters": {"question_id": "Q001",
                "operation": operation, "arguments": {}}})
            assert denied["isError"]
        # Keep original L1 contract and exact output schema; fixed-evidence override below.
        base, _, _ = prompts(s, "A")
        fixed = """

## 本轮固定证据实验（覆盖此前主动取证安排）
本轮只有 L1。初始输入已给出全部合法图片、原始视频时间和 evidence_id。
图片按历史交付顺序排列，可能重复或时间回跳；依据每张图片自己的视频时间组织描述。
不开放 evidence 动作，不请求新帧、裁剪、相机、状态、评分或 Trace。
仅使用实际附图，不从来源路径读取文件。不要继承任何旧答案。
可登记尚未解决的问题并保持 unknown；将所需具体区间或视角记入 coverage_gaps，不实际获取。
使用原有 stage_submit / L1 字段和引用规则；图像由初始消息直接提供，引用其中的 evidence_id。
提交成功后结束，不进入 L2–L4。
"""
        instructions = base + fixed + "\n\n" + (ENG / "captioning_delta.md").read_text(encoding="utf-8")
        with (dest / "MODEL_INSTRUCTIONS.md").open("x", encoding="utf-8") as f:
            f.write(instructions)
        write_json(dest / "CASE.json", case)
        jobs.append({"name": name, "case": case, "material_hashes": entry["material_hashes"],
                     "fixed_evidence_sha256": sha(dest / "FIXED_EVIDENCE.json"),
                     "instructions_sha256": sha(dest / "MODEL_INSTRUCTIONS.md"),
                     "image_blocks": len(manifest), "source": str(old)})
    plan = {"output": str(out), "jobs": jobs, "frozen_code": frozen,
            "runner_sha256": sha(Path(__file__)), "delta_sha256": sha(ENG / "captioning_delta.md"),
            "selection": "A only; every actually delivered image in call/block order; retain duplicates and crops; no content-based selection.",
            "limitation": "Same visual bytes/PTS as A. Delivery is upfront instead of adaptive, so not a prompt-only causal estimate. B uses different evidence and is a secondary reference.",
            "authorization": "User authorizes one fresh L1 per case, subscription GPT-6 Astra/high, no retries, no extra evidence.",
            "tests": {"real_PNG_verified": True, "matches_actual_A_wire_order": True,
                      "new_evidence_denied": True, "L1_schema_unchanged": True},
            "protected_sha256": protected}
    write_json(out / "PLAN.json", plan)
    write_json(ENG / "PLAN_POINTER.json", {"path": str(out / "PLAN.json")})
    print(json.dumps({"prepared": str(out), "images": EXPECTED, "tests": plan["tests"]}), flush=True)

def run(index):
    plan = read(Path(read(ENG / "PLAN_POINTER.json")["path"]))
    assert sha(Path(__file__)) == plan["runner_sha256"]
    assert all(sha(ROOT / p) == h for p, h in plan["frozen_code"].items())
    job = plan["jobs"][index]
    out = Path(plan["output"]) / job["name"]
    write_json(out / "RUN_STARTED.json", {"time": datetime.now(timezone.utc).isoformat(), "retry": False})
    sys.addaudithook(lambda event, args: restricted_read(event, args, out))
    assert sha(out / "FIXED_EVIDENCE.json") == job["fixed_evidence_sha256"]
    assert sha(out / "MODEL_INSTRUCTIONS.md") == job["instructions_sha256"]
    cat = catalog()
    case = cat.select(job["case"]["cohort"], job["case"]["identity"])
    assert case == job["case"]
    session = setup(case, cat, out.parent.name + "-" + job["name"])
    session.contract += "\n本轮固定图片，仅 L1；不可请求新证据。"
    binding = SubscriptionBinding(session, out / "tool_evidence")
    binding.binding = FixedBinding(session)
    manifest = read(out / "FIXED_EVIDENCE.json")
    inputs = [{"type": "text", "text": "完成本轮固定图像 L1。任务原文：" + session.adapter.task_language +
        "\nCase Key：" + case["case_key"] + f"\n视频时长 {case['duration_s']} 秒。以下为全部固定图片及原始时间。只提交 L1。"}]
    for item in manifest:
        ref = item["reference"]
        data = (out / item["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == ref["payload_sha256"]
        # No prior requests, questions, captions, state or model text imported.
        inputs.extend([{"type": "text", "text": json.dumps({
            "ordinal": item["ordinal"], "evidence_id": ref["evidence_id"],
            "source_sha256": ref["source_sha256"], "kind": ref["kind"],
            "locator": ref["locator"]}, ensure_ascii=False)},
            {"type": "image", "url": "data:image/png;base64," + base64.b64encode(data).decode()}])
        session.adapter.delivered[ref["evidence_id"]] = ref
    session.journal.record("fixed_image_input_prepared", count=len(manifest),
        evidence_manifest_sha256=job["fixed_evidence_sha256"], actual_send="see app_server.jsonl")
    cwd = out / "empty_workspace"
    cwd.mkdir()
    client = None
    tid = None
    status = "NOT_SENT"
    start = time.monotonic()
    try:
        client = OfficialCodex(out, cwd)
        tid = client.new_thread((out / "MODEL_INSTRUCTIONS.md").read_text(encoding="utf-8"), [FIXED_SPEC])
        print(json.dumps({"event": "start", "case": job["name"], "thread": tid}), flush=True)
        result = client.turn(tid, inputs, binding.call, timeout_s=1800)
        raw = "\n\n".join(i["text"] for i in result["turn"].get("items", []) if i["type"] == "agentMessage")
        with (out / "L1_ASTRA_RAW_OUTPUT.md").open("x", encoding="utf-8") as f:
            f.write(raw + "\n")
        status = "COMPLETED" if result["turn"]["status"] == "completed" and list(session.outputs) == ["L1"] else "PARTIAL"
    except Exception as e:
        status = "STOPPED"
        write_json(out / "STOP_ERROR.json", {"type": type(e).__name__, "message": str(e)})
    finally:
        if client:
            client.close()
        write_json(out / "stage_outputs.json", session.outputs)
        write_json(out / "QUESTION_LEDGER.json", session.questions)
        write_json(out / "execution_status.json", {
            "status": status, "thread": tid, "elapsed_s": time.monotonic()-start,
            "usage": client.usage if client else {}, "tool_calls": binding.count,
            "initial_image_blocks": len(manifest), "additional_image_blocks": len(binding.delivery),
            "stages": list(session.outputs), "journal": str(session.journal.output),
            "gold_evaluation": "NOT_PERFORMED", "retry": False,
            "internal_request_count": None, "strict_blind_test": False})
        if status == "COMPLETED":
            write_json(out / "DIAGNOSIS_LOCK.json", {
                "locked_at": datetime.now(timezone.utc).isoformat(),
                "sha256": {n: sha(out / n) for n in ["stage_outputs.json", "QUESTION_LEDGER.json",
                    "app_server.jsonl", "L1_ASTRA_RAW_OUTPUT.md", "FIXED_EVIDENCE.json", "MODEL_INSTRUCTIONS.md"]},
                "Gold_evaluation_started": False})
        print(json.dumps({"event": "finish", "case": job["name"], "status": status}), flush=True)
    return 0 if status == "COMPLETED" else 1

def batch():
    plan = read(Path(read(ENG / "PLAN_POINTER.json")["path"]))
    for i in range(2):
        result = subprocess.run([sys.executable, "-B", str(Path(__file__)), "--run", str(i)])
        if result.returncode:
            return result.returncode
    root = Path(plan["output"])
    write_json(root / "BOTH_LOCKED.json", {
        "locked_at": datetime.now(timezone.utc).isoformat(), "Gold_evaluation_started": False,
        "locks": {j["name"]: sha(root / j["name"] / "DIAGNOSIS_LOCK.json") for j in plan["jobs"]}})
    return 0

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--prepare"]:
        prepare()
    elif sys.argv[1:] == ["--batch"]:
        sys.exit(batch())
    elif len(sys.argv) == 3 and sys.argv[1] == "--run":
        assert int(sys.argv[2]) in range(2)
        sys.exit(run(int(sys.argv[2])))
    else:
        raise ValueError("Use --prepare / --batch / --run 0|1")
