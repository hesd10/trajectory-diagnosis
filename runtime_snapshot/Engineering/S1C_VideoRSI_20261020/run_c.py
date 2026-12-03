"""One new L1 only, using the existing authorized subscription transport."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "p1/code"))
from s1_subscription_transport import OfficialCodex, write_json
from s1_diagnostics.core import Catalog, Journal
from s1_diagnostics.evidence import EvidenceAdapter
from s1_diagnostics.chain import DiagnosticSession
from s1_diagnostics.subscription_binding import SubscriptionBinding, SPEC
from s1_diagnostics.observation_history import HistoryBinding, observation_history

def read(p):
    return json.loads(p.read_text(encoding="utf-8"))

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def restricted_read(event, args, out):
    if event == "open" and isinstance(args[0], (str, bytes)):
        p = Path(args[0]).resolve()
        if (ROOT / "PrivateEvaluation") in p.parents:
            raise PermissionError("Private evaluation is not diagnosis input")
        if (ROOT / "Reports") in p.parents and not p.is_relative_to(out):
            raise PermissionError("Historical reports are not diagnosis input")

def setup(name):
    cat = Catalog(ROOT / "p1/configs/s1a/catalog.json",
                  read(ROOT / "p1/configs/s1a/catalog.lock.json")["sha256"],
                  ROOT / "Evidence/G0_Pilot_20261020")
    case = cat.select("B0", "composite_seen/DeliverStraw_s1")
    assert case["case_key"] == "0ebaa3852f3e35dd464f9cba82865dfb77486aac7e22fc7aea53acd6318623ba"
    journal = Journal(ROOT, ROOT / "p1/runs" / name)
    session = DiagnosticSession(EvidenceAdapter(cat, case, journal), mode="codex_subscription_pilot")
    return case, session

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    assert sys.argv[1:] == ["--execute"]
    test = read(Path(__file__).with_name("TARGETED_TEST_RESULT.json"))
    assert test["passed"]
    assert all(sha(ROOT / p) == h for p, h in test["code_sha256"].items())
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "Reports" / ("S1C_VideoRSI_" + stamp)
    out.mkdir(exist_ok=False)
    cwd = out / "empty_workspace"
    cwd.mkdir()
    sys.addaudithook(lambda event, args: restricted_read(event, args, out))
    case, session = setup("s1c-real-" + stamp)
    binding = SubscriptionBinding(session, out / "tool_evidence")
    binding.binding = HistoryBinding(session)
    protocol = (ROOT / "p1/code/s1_diagnostics/subscription_protocol.md").read_text(encoding="utf-8")
    policy = (ROOT / "p1/code/s1_diagnostics/observation_policy.md").read_text(encoding="utf-8")
    # Exact original baseline instructions, plus only the generic observation policy.
    base = session.contract + "\n\n" + protocol + "\n\n本实验每 Turn 只完成当前阶段。提交成功后输出本阶段中文自然语言结果并结束。相互独立的工具请求可并列发出；避免重复请求已有证据，但不得省略必要观察。"
    instructions = base + "\n\n" + policy
    before = {f["relative_path"]: sha(ROOT / "Evidence/G0_Pilot_20261020" / f["relative_path"])
              for f in case["files"]}
    write_json(out / "case_and_version.json", {
        "case": case, "access_journal": str(session.journal.output),
        "code_sha256": test["code_sha256"],
        "prompt_base_sha256": hashlib.sha256(base.encode("utf-8")).hexdigest(),
        "prompt_with_policy_sha256": hashlib.sha256(instructions.encode("utf-8")).hexdigest(),
        "upstream_commit": "5ad014499a5e009b75e3ef05ac83595b78adda09",
        "original_case_sha256": before, "old_L1_or_Gold_in_input": False,
        "mode": "exploratory_development_pilot_not_strict_blind",
    })
    client = None
    tid = None
    status = "NOT_SENT"
    start = time.monotonic()
    try:
        client = OfficialCodex(out, cwd)
        tid = client.new_thread(instructions, [SPEC])
        write_json(Path(__file__).with_name("C_DISPATCHED.json"), {
            "thread": tid, "output": str(out),
            "authorization": "User authorizes one enhanced L1 on DeliverStraw B0; no L2-L4"
        })
        prompt = "开始 L1。任务原文：" + session.adapter.task_language + "\nCase Key：" + case["case_key"] + \
            "\n视频时长 99.1 秒，最后一帧 99.05 秒。请自主调查整个执行过程；先登记问题，再查看视频和需要的其他图像。" \
            "本 Turn 仅完成并提交 L1，不查询评分或 Trace。观察不清时明确 Unknown。"
        print(json.dumps({"stage": "L1", "event": "start", "out": str(out)}), flush=True)
        result = client.turn(tid, [{"type": "text", "text": prompt}], binding.call, timeout_s=1800)
        text = "\n\n".join(i["text"] for i in result["turn"].get("items", []) if i["type"] == "agentMessage")
        with (out / "L1_ASTRA_RAW_OUTPUT.md").open("x", encoding="utf-8") as f:
            f.write(text + "\n")
        status = "COMPLETED" if result["turn"]["status"] == "completed" and list(session.outputs) == ["L1"] else "PARTIAL"
    except Exception as e:
        status = "STOPPED"
        write_json(out / "STOP_ERROR.json", {"type": type(e).__name__, "message": str(e)})
    finally:
        if client:
            client.close()
        assert all(sha(ROOT / "Evidence/G0_Pilot_20261020" / p) == h for p, h in before.items())
        write_json(out / "stage_outputs.json", session.outputs)
        write_json(out / "QUESTION_LEDGER.json", session.questions)
        write_json(out / "OBSERVATION_HISTORY.json", observation_history(session))
        write_json(out / "image_deliveries.json", binding.delivery)
        write_json(out / "execution_status.json", {
            "status": status, "thread": tid, "elapsed_s": time.monotonic() - start,
            "usage": client.usage if client else {}, "stages": list(session.outputs),
            "tool_calls": binding.count, "image_blocks": len(binding.delivery),
            "original_case_files_unchanged": True, "gold_evaluation": "NOT_PERFORMED",
            "internal_request_count": None, "automatic_full_experiment_retry": False,
            "strict_blind_test": False, "L2_L4_executed": False,
        })
        if status == "COMPLETED":
            write_json(out / "DIAGNOSIS_LOCK.json", {
                "locked_at": datetime.now(timezone.utc).isoformat(),
                "sha256": {n: sha(out / n) for n in [
                    "stage_outputs.json", "QUESTION_LEDGER.json", "OBSERVATION_HISTORY.json",
                    "app_server.jsonl", "L1_ASTRA_RAW_OUTPUT.md"]},
                "gold_evaluation_started": False,
            })
        print(json.dumps({"status": status, "out": str(out)}), flush=True)

if __name__ == "__main__":
    main()
