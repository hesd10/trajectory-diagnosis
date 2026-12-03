"""Deterministic offline repair for Q158's revision-label schema mismatch.

The model returned a complete score, but used the post-output label as both
revision endpoints.  OUTPUT_RANGES uniquely identifies the corresponding
pre-output label by shared source prefix.  This script preserves the original
attempt and only repairs those labels; it never calls a model.
"""
from __future__ import annotations
import json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parents[4]
B = ROOT / "Reports/RoboCasa_KeyProcess_AllFailures_20261110"
RUN = ROOT / "p1/runs/robocasa-keyprocess-allfailures-20261110"
OLD = RUN / "score/Q158/attempt_01"
NEW = RUN / "score/Q158/attempt_repair_01"

def read(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))

def write_json(p, obj):
    pathlib.Path(p).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

def main():
    assert OLD.exists() and read(OLD / "RESULT_LOCK.json")["status"] == "COMPLETE"
    assert read(OLD / "EXECUTION.json")["complete"] is True
    raw = json.loads((OLD / "RAW_REVIEW.md").read_text(encoding="utf-8"))
    ranges = read(B / "inputs/score/Q158/OUTPUT_RANGES.json")
    expected = {(a, b) for a, x in ranges.items() for b, y in ranges.items()
                if len(x["ordered_sources"]) == 1 and len(y["ordered_sources"]) == 2
                and x["ordered_sources"][0] == y["ordered_sources"][0]}
    changed = []
    for rev in raw["revisions"]:
        actual = (rev["before_label"], rev["after_label"])
        if actual in expected:
            continue
        after = rev["after_label"]
        candidates = [k for k, v in ranges.items()
                      if len(v["ordered_sources"]) == 1
                      and len(ranges[after]["ordered_sources"]) == 2
                      and v["ordered_sources"][0] == ranges[after]["ordered_sources"][0]]
        assert rev["before_label"] == after and len(candidates) == 1, (actual, candidates)
        rev["before_label"] = candidates[0]
        changed.append({"from": actual, "to": (rev["before_label"], after)})
    assert {(x["before_label"], x["after_label"]) for x in raw["revisions"]} == expected
    if not NEW.exists():
        shutil.copytree(OLD, NEW)
        # Preserve original files verbatim inside the new, independently locked attempt.
        shutil.copy2(NEW / "RESULT_LOCK.json", NEW / "ORIGINAL_RESULT_LOCK.json")
        shutil.copy2(NEW / "RAW_REVIEW.md", NEW / "ORIGINAL_RAW_REVIEW.md")
        NEW.joinpath("RAW_REVIEW.md").write_text(json.dumps(raw, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        write_json(NEW / "DETERMINISTIC_REPAIR.json", {
            "case_id": "Q158", "operation": "revision_before_label_from_unique_output_range",
            "model_calls": 0, "source_attempt": str(OLD.relative_to(ROOT)), "changes": changed,
            "semantic_content_added": False,
        })
    else:
        assert not (NEW / "RESULT_LOCK.json").exists(), "repair already materialized; reconcile instead"
        assert read(NEW / "DETERMINISTIC_REPAIR.json")["changes"] == [
            {"from": list(x["from"]) if isinstance(x.get("from"), tuple) else x["from"],
             "to": list(x["to"]) if isinstance(x.get("to"), tuple) else x["to"]}
            for x in changed
        ]
    sys.path.insert(0, str(ROOT / "Reports/RoboCasa_AllFailures_20261110"))
    sys.path.insert(0, str(ROOT / "Reports/RoboCasa_KeyProcess_AllFailures_20261110"))
    from common import lock
    lock(NEW, "COMPLETE", source_attempt=str(OLD.relative_to(ROOT)), deterministic_repair=True)
    sys.path.insert(0, str(ROOT / "Reports/RoboCasa_KeyProcess_AllFailures_20261110"))
    import stage_runner
    target = stage_runner.register("Q158", "score", NEW)
    print(json.dumps({"target": str(target.relative_to(ROOT)), "attempt": str(NEW.relative_to(ROOT)), "changes": changed}, ensure_ascii=False))

if __name__ == "__main__":
    main()
