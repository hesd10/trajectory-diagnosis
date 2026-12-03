"""Separate offline export only after all four diagnoses have closed and locked."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENG = Path(__file__).parent
PRIVATE = ROOT / "PrivateEvaluation/S1C_CrossTask_20261020"
FROZEN = ROOT / "Reports/G0_Pilot_Gold_v1_Frozen_20261020"
def read(p):
    return json.loads(p.read_text(encoding="utf-8"))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def copy_new(source, dest):
    with dest.open("xb") as f:
        f.write(source.read_bytes())
def save(p, value):
    with p.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)

plan = read(Path(read(ENG / "PLAN_POINTER.json")["path"]))
OUT = Path(plan["output"])
all_locked = read(OUT / "ALL_FOUR_LOCKED.json")
assert read(OUT / "VERIFICATION.json")["all_four_locked"]
for job in plan["jobs"]:
    out = OUT / job["id"]
    assert sha(out / "DIAGNOSIS_LOCK.json") == all_locked["locks"][job["id"]]
    assert read(out / "execution_status.json")["status"] == "COMPLETED"
    assert all(sha(out / p) == h for p, h in read(out / "DIAGNOSIS_LOCK.json")["sha256"].items())
PRIVATE.mkdir(exist_ok=True)
frozen_hashes = read(FROZEN / "SHA256SUMS.json")
assert all(sha(FROZEN / p) == v["sha256"] for p, v in frozen_hashes.items())
case_manifest = read(FROZEN / "CASE_MANIFEST.json")
selected = []
sources = {}
for entry in plan["cases"]:
    c = entry["case"]
    matches = [g for g in case_manifest["cases"] if g["identity"] == c["identity"] and g["cohort"] == c["cohort"]]
    assert len(matches) == 1
    g = matches[0]
    assert g["video_sha256"] == c["video_sha256"] and g["origin"] == c["origin"]
    source = FROZEN / g["frozen_file"]
    assert sha(source) == g["sha256"]
    copy_new(source, PRIVATE / (entry["name"] + "__GOLD.json"))
    selected.append(g)
    sources[str(source.relative_to(ROOT))] = sha(source)
for job in plan["jobs"]:
    out = OUT / job["id"]
    for name, suffix in [("stage_outputs.json", "__L1.json"), ("L1_LOCKED_READABLE.md", "__L1.md"),
                         ("QUESTION_LEDGER.json", "__LEDGER.json")]:
        copy_new(out / name, PRIVATE / (job["id"] + suffix))
        sources[str((out / name).relative_to(ROOT))] = sha(out / name)
copy_new(OUT / "CROSS_TASK_METRICS.json", PRIVATE / "CROSS_TASK_METRICS.json")
save(PRIVATE / "EVALUATION_PROVENANCE.json", {
    "created_utc": datetime.now(timezone.utc).isoformat(), "all_four_locked_at": all_locked["locked_at"],
    "actor": "Codex engineering controller, separate offline semantic evaluation after four model processes closed",
    "new_evaluation_model_calls": 0, "human_accepted": False, "strict_blind_evaluation": False,
    "feedback_to_diagnostic_threads": False, "gold_cases": selected, "source_sha256": sources,
    "all_four_lock_sha256": sha(OUT / "ALL_FOUR_LOCKED.json"),
    "frozen_Gold_entries_verified": len(frozen_hashes), "Gold_unchanged": True,
    "single_run_per_cell": True, "fixed_A_then_B_order": True,
    "not_statistically_powered": True, "no_default_strategy_change": True})
print(json.dumps({"private_export": str(PRIVATE), "Gold_cases": len(selected), "locked_runs": 4}))
