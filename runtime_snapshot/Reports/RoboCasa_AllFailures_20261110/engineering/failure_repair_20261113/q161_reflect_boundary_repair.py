"""Resume Q161 REFLECT after a deterministic summary index validation failure.

The completed summary contained one out-of-range event index (9 for a
9-event array).  Only that index is removed; all summary text and references
are preserved.  Verification and explanation are then run under the frozen
REFLECT contract.  The original incomplete attempt is never overwritten.
"""
from __future__ import annotations
import copy, json, pathlib, shutil, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[4]
B = ROOT / "Reports/RoboCasa_AllFailures_20261110"
RUN = ROOT / "p1/runs/robocasa-allfailures-20261110"
OLD = RUN / "reflect/Q161/attempt_01"
OUT = RUN / "reflect/Q161/attempt_resume_01"

def read(p): return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))

def main():
    assert read(OLD / "RESULT_LOCK.json")["status"] == "INCOMPLETE"
    lock = read(OLD / "RESULT_LOCK.json")
    assert lock.get("error") == {"type": "ValueError", "message": "goal event boundary"}
    call0 = OLD / "call_00_summary"
    assert read(call0 / "TERMINAL.json")["turn"]["status"] == "completed"
    assert read(call0 / "PROCESS_EXIT.json")["exited"] is True
    summary = read(call0 / "OUTPUT.json")
    before = copy.deepcopy(summary)
    repairs = []
    for goal in summary["subgoals"]:
        invalid = [i for i in goal["event_indices"] if i >= len(summary["events"])]
        assert invalid == [len(summary["events"])]
        goal["event_indices"] = [i for i in goal["event_indices"] if i < len(summary["events"])]
        repairs.append({"goal_id": goal["id"], "before": invalid, "after": []})
    # Re-read the exact input bundle and validate the repaired summary.
    sys.path.insert(0, str(ROOT / "Reports/RoboCasa_AllFailures_20261110/engineering/failure_repair_20261113"))
    sys.path.insert(1, str(ROOT / "Reports/RoboCasa_AllFailures_20261110"))
    import binding
    binding.install()
    import generate_baseline as G
    import baseline_contract as V
    from common import sha, lock as lock_tree, put, now
    root = B / "base_inputs/Q161"
    bundle = read(root / "bundle.json")
    records = bundle["records"]
    allowed = {r["id"] for r in records}
    V.validate_summary(summary, allowed)
    assert before != summary and len(summary["events"]) == 9
    assert not OUT.exists()
    OUT.mkdir(parents=True)
    put(OUT / "CLAIM.json", {
        "case": "Q161", "utc": now(), "selection_sha256": sha(B / "SELECTION.json"),
        "input_lock_sha256": sha(root / "INPUT_LOCK.json"),
        "protocol": "REFLECT-adapted-v2; deterministic summary index repair",
    })
    shutil.copytree(call0, OUT / "call_00_summary")
    shutil.copy2(OLD / "DELIVERY_INDEX.json", OUT / "DELIVERY_INDEX.json")
    put(OUT / "SUMMARY_INDEX_REPAIR.json", {
        "source": str((call0 / "OUTPUT.json").relative_to(ROOT)),
        "source_sha256": sha(call0 / "OUTPUT.json"),
        "original_lock_sha256": sha(OLD / "RESULT_LOCK.json"),
        "changes": [{"goal_id": g["id"], "removed_indices": [len(before["events"])],
                     "retained_indices": g["event_indices"]} for g in before["subgoals"]],
        "reason": "The summary has 9 events indexed 0..8; only the invalid index 9 was removed.",
        "model_calls_for_summary": 0,
    })
    start = time.monotonic(); status = "INCOMPLETE"; error = None
    try:
        verified = []; failed = None
        for i, goal in enumerate(summary["subgoals"]):
            sourceids = set(goal.get("end_refs", []) + goal.get("plan_refs", []))
            context = {
                "task": bundle["task_language"], "goal": goal,
                "source_records": [V.wire_record(r) for r in records if r["id"] in sourceids],
                "sensory_observations": [s for s in summary["sensory_input"] if sourceids.intersection(s.get("refs", []))],
            }
            v = G.call(OUT, f"call_{i+1:02d}_verify", G.P.VERIFY,
                       [{"type": "text", "text": json.dumps(context, ensure_ascii=False)}], allowed)
            V.validate_verifier(v, goal, allowed); verified.append(v)
            if v["status"] == "NO": failed = goal; break
        branch = "EXECUTION" if failed else ("PLANNING" if all(v["status"] == "YES" for v in verified) else "UNRESOLVED")
        selected = summary
        if failed:
            selected, rec = V.execution_context(summary, failed, records)
            put(OUT / "NATIVE_TIME_FILTER.json", rec)
        final = G.call(OUT, f"call_{len(verified)+1:02d}_explain", G.P.EXPLAIN,
                       [{"type": "text", "text": json.dumps({"branch": branch, "task": bundle["task_language"],
                                                                  "verification": verified, "summary": selected}, ensure_ascii=False)}], allowed)
        V.validate_final(final, branch, allowed)
        put(OUT / "DIAGNOSIS.json", {"protocol": "REFLECT-adapted-v2", "hierarchy": summary,
                                      "verification": verified, "explanation": final,
                                      "status": "MODEL_GENERATED_UNREVIEWED",
                                      "mechanical_repair_record": "SUMMARY_INDEX_REPAIR.json"})
        status = "COMPLETE"
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        lock_tree(OUT, status, error=error, elapsed_s=time.monotonic() - start,
                  elapsed_scope="verification/explanation after deterministic summary-index repair",
                  original_attempt=str(OLD.relative_to(ROOT)))
    assert status == "COMPLETE"
    # Register the repaired method output for subsequent fixed/active stages.
    sys.path.insert(0, str(ROOT / "Reports/RoboCasa_AllFailures_20261110"))
    import phase
    phase.save_method("Q161", "reflect", OUT)
    print(json.dumps({"case": "Q161", "status": status, "attempt": str(OUT.relative_to(ROOT)),
                      "summary_model_calls": 0, "repair": repairs}, ensure_ascii=False))

if __name__ == "__main__": main()
