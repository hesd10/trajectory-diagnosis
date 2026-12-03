"""Configuration-only A/B wrapper. Reuses frozen S1 strategies and transport."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
ENG = Path(__file__).parent
sys.path.insert(0, str(ROOT / "p1/code"))
sys.path.insert(0, str(ROOT / "Engineering/S1C_VideoRSI_20261020"))
from run_c import restricted_read
from s1_subscription_transport import OfficialCodex, write_json
from s1_diagnostics.core import Catalog, Journal
from s1_diagnostics.evidence import EvidenceAdapter
from s1_diagnostics.chain import DiagnosticSession
from s1_diagnostics.subscription_binding import SubscriptionBinding, SPEC
from s1_diagnostics.observation_history import HistoryBinding, observation_history

PAIRS = [("StoreLeftoversInBowl_s2__B0", "B0", "composite_seen/StoreLeftoversInBowl_s2"),
         ("DeliverStraw_s1__B0R", "B0R", "composite_seen/DeliverStraw_s1")]
FROZEN = ROOT / "Engineering/S1C_VideoRSI_20261020/TARGETED_TEST_RESULT.json"
def read(p):
    return json.loads(p.read_text(encoding="utf-8"))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def catalog():
    return Catalog(ROOT / "p1/configs/s1a/catalog.json",
                   read(ROOT / "p1/configs/s1a/catalog.lock.json")["sha256"],
                   ROOT / "Evidence/G0_Pilot_20261020")
def setup(case, cat, name):
    j = Journal(ROOT, ROOT / "p1/runs" / name)
    return DiagnosticSession(EvidenceAdapter(cat, case, j), mode="codex_subscription_pilot")
def prompts(session, variant):
    case = session.adapter.case
    last = (case["frame_count"] - 1) / case["fps"]
    protocol = (ROOT / "p1/code/s1_diagnostics/subscription_protocol.md").read_text(encoding="utf-8")
    # Only case metadata substitutions; same exact substitutions for A and B.
    steps = sorted(session.adapter.state_map)
    assert steps == list(range(steps[-1]+1))
    protocol = protocol.replace('"end_s":99.05', '"end_s":' + f"{last:g}")
    protocol = protocol.replace("原图256×256", f"原图{case['width']}×{case['height']}")
    protocol = protocol.replace("step 0–8", f"step 0–{steps[-1]}")
    base = session.contract + "\n\n" + protocol + "\n\n本实验每 Turn 只完成当前阶段。提交成功后输出本阶段中文自然语言结果并结束。相互独立的工具请求可并列发出；避免重复请求已有证据，但不得省略必要观察。"
    policy = (ROOT / "p1/code/s1_diagnostics/observation_policy.md").read_text(encoding="utf-8")
    instructions = base + ("\n\n" + policy if variant == "B" else "")
    initial = "开始 L1。任务原文：" + session.adapter.task_language + "\nCase Key：" + case["case_key"] + \
        f"\n视频时长 {case['duration_s']:g} 秒，最后一帧 {last:g} 秒。请自主调查整个执行过程；先登记问题，再查看视频和需要的其他图像。" \
        "本 Turn 仅完成并提交 L1，不查询评分或 Trace。观察不清时明确 Unknown。"
    return base, instructions, initial

def prepare():
    frozen = read(FROZEN)
    assert frozen["passed"] and all(sha(ROOT / p) == h for p, h in frozen["code_sha256"].items())
    cat = catalog()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = ROOT / "Reports" / ("S1C_CrossTask_" + stamp)
    root.mkdir(exist_ok=False)
    cases = []
    tests = []
    for name, cohort, identity in PAIRS:
        case = cat.select(cohort, identity)
        s = setup(case, cat, "s1c-cross-test-" + stamp + "-" + name)
        a, ia, ua = prompts(s, "A")
        _, ib, ub = prompts(s, "B")
        policy = (ROOT / "p1/code/s1_diagnostics/observation_policy.md").read_text(encoding="utf-8")
        assert ia == a and ib == a + "\n\n" + policy and ua == ub
        q = s.question("TEST ONLY", "Version and material check; no semantic observation")
        plain = SubscriptionBinding(s, s.journal.output / "A_wire")
        enhanced = SubscriptionBinding(s, s.journal.output / "B_wire")
        enhanced.binding = HistoryBinding(s)
        call = {"tool": SPEC["name"], "callId": "test", "arguments": {"action": "context", "parameters": {}}}
        ra, rb = plain.call(call), enhanced.call(call)
        assert ra["contentItems"][0] == rb["contentItems"][0]
        assert len(ra["contentItems"]) == 1 and len(rb["contentItems"]) == 2
        for tool, args in [("video_frames", {"start_s": 0, "end_s": .1, "frames": 2}),
                           ("state_image", {"step": 0, "camera": "wrist"})]:
            r = enhanced.call({"tool": SPEC["name"], "callId": tool, "arguments": {
                "action": "evidence", "parameters": {"question_id": q, "operation": tool, "arguments": args}}})
            assert r["success"] and any(x["type"] == "inputImage" for x in r["contentItems"])
        denied = plain.call({"tool": SPEC["name"], "callId": "test-score", "arguments": {
            "action": "evidence", "parameters": {"question_id": q, "operation": "state",
                                                  "arguments": {"step": 0, "section": "success"}}}})
        assert not denied["success"]
        cases.append({"name": name, "case": case,
                      "material_hashes": {f["relative_path"]: sha(cat.root / f["relative_path"]) for f in case["files"]}})
        tests.append({"case": name, "metadata_only_prompt_substitution": True,
                      "AB_only_planned_difference": True, "real_video_and_wrist_images": True,
                      "L1_score_denied": True, "test_journal": str(s.journal.output)})
    jobs = [{"id": name + "__" + variant, "case_name": name, "variant": variant}
            for name, _, _ in PAIRS for variant in ["A", "B"]]
    plan = {"output": str(root), "cases": cases, "jobs": jobs,
            "frozen_code": frozen["code_sha256"], "runner_sha256": sha(Path(__file__)),
            "tests": tests, "execution_order": [j["id"] for j in jobs],
            "controller_rationale_not_model_input": "User-selected two additional development cases: a different task and the other cohort of the prior task. No case-specific observations or predicted errors supplied.",
            "order_limitation": "Fixed A then B, single run per cell; not randomized or statistically powered.",
            "authorization": "User authorizes exactly four new independent L1 runs; no automatic retry or L2-L4."}
    write_json(root / "PLAN.json", plan)
    write_json(ENG / "PLAN_POINTER.json", {"path": str(root / "PLAN.json")})
    print(json.dumps({"prepared": str(root), "jobs": 4, "tests_passed": True}), flush=True)

def run(index):
    plan = read(Path(read(ENG / "PLAN_POINTER.json")["path"]))
    assert sha(Path(__file__)) == plan["runner_sha256"]
    assert all(sha(ROOT / p) == h for p, h in plan["frozen_code"].items())
    job = plan["jobs"][index]
    entry = next(c for c in plan["cases"] if c["name"] == job["case_name"])
    out = Path(plan["output"]) / job["id"]
    out.mkdir(exist_ok=False)
    cwd = out / "empty_workspace"
    cwd.mkdir()
    sys.addaudithook(lambda event, args: restricted_read(event, args, out))
    cat = catalog()
    case = cat.select(entry["case"]["cohort"], entry["case"]["identity"])
    assert case == entry["case"]
    session = setup(case, cat, out.parent.name + "-" + job["id"])
    binding = SubscriptionBinding(session, out / "tool_evidence")
    if job["variant"] == "B":
        binding.binding = HistoryBinding(session)
    base, instructions, prompt = prompts(session, job["variant"])
    write_json(out / "case_and_version.json", {
        "job": job, "case": case, "access_journal": str(session.journal.output),
        "base_prompt_sha256": hashlib.sha256(base.encode()).hexdigest(),
        "model_instructions_sha256": hashlib.sha256(instructions.encode()).hexdigest(),
        "frozen_code": plan["frozen_code"], "runner_sha256": plan["runner_sha256"],
        "metadata_substitutions_only": True, "Gold_or_old_answers_supplied": False})
    client = None
    tid = None
    status = "NOT_SENT"
    start = time.monotonic()
    try:
        client = OfficialCodex(out, cwd)
        tid = client.new_thread(instructions, [SPEC])
        write_json(ENG / (job["id"] + "_DISPATCHED.json"), {"thread": tid, "out": str(out)})
        print(json.dumps({"event": "start", "job": job["id"], "out": str(out)}), flush=True)
        result = client.turn(tid, [{"type": "text", "text": prompt}], binding.call, timeout_s=1800)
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
        assert all(sha(cat.root / p) == h for p, h in entry["material_hashes"].items())
        write_json(out / "stage_outputs.json", session.outputs)
        write_json(out / "QUESTION_LEDGER.json", session.questions)
        # A history is generated after model exit, never injected into A.
        write_json(out / "OBSERVATION_HISTORY.json", observation_history(session))
        write_json(out / "image_deliveries.json", binding.delivery)
        write_json(out / "execution_status.json", {
            "status": status, "job": job["id"], "thread": tid, "elapsed_s": time.monotonic()-start,
            "usage": client.usage if client else {}, "tool_calls": binding.count,
            "image_blocks": len(binding.delivery), "stages": list(session.outputs),
            "raw_material_unchanged": True, "Gold_evaluation": "NOT_PERFORMED",
            "automatic_retry": False, "internal_request_count": None, "strict_blind_test": False})
        if status == "COMPLETED":
            write_json(out / "DIAGNOSIS_LOCK.json", {
                "locked_at": datetime.now(timezone.utc).isoformat(),
                "sha256": {n: sha(out / n) for n in ["stage_outputs.json", "QUESTION_LEDGER.json",
                    "OBSERVATION_HISTORY.json", "app_server.jsonl", "L1_ASTRA_RAW_OUTPUT.md"]},
                "Gold_evaluation_started": False})
        print(json.dumps({"event": "finish", "job": job["id"], "status": status}), flush=True)
    return 0 if status == "COMPLETED" else 1

def batch():
    plan = read(Path(read(ENG / "PLAN_POINTER.json")["path"]))
    for i in range(4):
        result = subprocess.run([sys.executable, "-B", str(Path(__file__)), "--run", str(i)])
        if result.returncode:
            print("Stopped after incomplete job; no retry.", flush=True)
            return result.returncode
    root = Path(plan["output"])
    write_json(root / "ALL_FOUR_LOCKED.json", {
        "locked_at": datetime.now(timezone.utc).isoformat(), "Gold_evaluation_started": False,
        "locks": {j["id"]: sha(root / j["id"] / "DIAGNOSIS_LOCK.json") for j in plan["jobs"]}})
    return 0

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--prepare"]:
        prepare()
    elif sys.argv[1:] == ["--batch"]:
        sys.exit(batch())
    elif len(sys.argv) == 3 and sys.argv[1] == "--run":
        assert int(sys.argv[2]) in range(4)
        sys.exit(run(int(sys.argv[2])))
    else:
        raise ValueError("Use --prepare, --batch or --run 0..3")
