"""Original Target50 scoring plus a strict, read-only result inventory check."""
import argparse
import copy
import json
from pathlib import Path
from robots.robocasa.eval.validate_target50 import validate_results

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "upstream/RPent/robots/robocasa/eval/target50_v2.json"
DERIVED = ROOT / "configs/target50_v2_astra.json"

def expected_cells(manifest):
    cells = []
    for split_name, split in manifest["splits"].items():
        for task in split["tasks"]:
            for seed in split["seeds"]:
                cells.append((split_name, task, seed))
    if len(cells) != 340 or len(set(cells)) != 340:
        raise ValueError("Target50 must contain exactly 340 distinct cells")
    if len({task for _, task, _ in cells}) != 50:
        raise ValueError("Target50 must contain exactly 50 tasks")
    return cells

def check_manifest(path):
    original = json.loads(ORIGINAL.read_text())
    manifest = json.loads(Path(path).read_text())
    permitted = copy.deepcopy(original)
    permitted["planner_reference"].update(model="gpt-6-astra",
        reasoning_effort="low", max_turns=100)
    if manifest != permitted:
        raise ValueError("Derived manifest differs beyond the approved planner reference")
    expected_cells(manifest)
    return manifest

def inventory_errors(root, manifest):
    root = Path(root)
    expected = {Path(split) / f"{task}_s{seed}" / "result.json"
                for split, task, seed in expected_cells(manifest)}
    issues = []
    seen = {}
    for path in sorted(root.rglob("result.json")):
        relative = path.relative_to(root)
        if relative not in expected:
            issues.append(f"{relative}: unexpected result path")
        try:
            result = json.loads(path.read_text())
            identity = (result["evaluation_split"], result["task_name"], result["seed"])
            if identity in seen:
                issues.append(f"{relative}: duplicate cell identity also in {seen[identity]}")
            seen[identity] = str(relative)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            issues.append(f"{relative}: inventory cannot read cell identity ({type(exc).__name__})")
    return issues

def validate(root, manifest_path=DERIVED):
    manifest = check_manifest(manifest_path)
    summary, original_errors = validate_results(root, manifest_path=manifest_path)
    extra_errors = inventory_errors(root, manifest)
    return summary, original_errors + extra_errors

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("results_root", type=Path)
    parser.add_argument("--manifest", type=Path, default=DERIVED)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("refusing to overwrite validation evidence")
    summary, errors = validate(args.results_root, args.manifest)
    report = {"summary": summary, "errors": errors,
              "scoring_implementation": "unmodified upstream validate_results",
              "extra_checks": "manifest derivation and result-path/identity inventory",
              "dependency_note": "Manifest dependency metadata is unchanged; actual installed exception is recorded in ADR 0001 and environment lock."}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"valid_cells": summary["valid_cells"], "expected_cells":340,
                      "errors":len(errors)}))
    return 0 if not errors else 1

if __name__ == "__main__":
    raise SystemExit(main())
