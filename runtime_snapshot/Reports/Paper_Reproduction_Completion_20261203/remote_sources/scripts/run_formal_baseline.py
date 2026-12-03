"""Fresh formal Target50 cohort, continuous slots, original RPent per episode.

No default execution. A separately recorded owner approval must match the frozen
run-lock SHA256. Smoke approvals cannot authorize this launcher.
"""
import argparse
import fcntl
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import subprocess
import socket
import shutil
import sys
import tempfile
import threading

from dynamic_worker_queue import Slot, run_queue
from run_worker_smoke import worker_env, classify, isolation_check, record, utc
from validate_baseline import check_manifest, expected_cells, validate

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "configs/t07-formal-baseline-candidate.json"
MANIFEST = ROOT / "configs/target50_v2_astra.json"
COHORT = "fresh_complete_340_exclude_all_smoke_from_score"
PATH_KEYS = {"TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
    "HF_HOME", "HF_HUB_CACHE", "CODEX_HOME", "TORCH_HOME", "TORCH_EXTENSIONS_DIR",
    "NUMBA_CACHE_DIR", "MPLCONFIGDIR", "CUDA_CACHE_PATH", "__GL_SHADER_DISK_CACHE_PATH"}
FILES = ["configs/t07-formal-baseline-candidate.json", "configs/target50_v2_astra.json",
    "scripts/run_formal_baseline.py", "scripts/dynamic_worker_queue.py",
    "scripts/run_worker_smoke.py", "scripts/run_recorded.py", "scripts/measure_process.py",
    "scripts/extract_episode.py", "scripts/validate_baseline.py", "scripts/read_account_limits.py",
    "scripts/env.sh", "scripts/network-relay-env.sh", "configs/egl-vendor.json",
    "reports/hf-small-files-verification.json", "reports/weight-verification.json",
    "reports/installed-environment.json", "reports/installed-requirements.txt",
    "reports/assets-install-status.json", "reports/assets-download-verification.json",
    "reports/t06-final-input-source-check.json", "reports/g2-observation-cost-01.json",
    "reports/t06-w2-02-post-acceptance.json", "reports/t06-w4-02-post-acceptance.json",
    "reports/t06-w8-01-post-acceptance.json", "vendor/certs/ca-bundle.pem", "tests/test_formal_baseline.py",
    "tests/test_dynamic_worker_queue.py", "tests/test_validate_baseline.py",
    "reports/t07-existing-evidence-review-02.json"]

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write_new(path, data):
    with Path(path).open("x") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")

def git(repo, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=str(ROOT / "config/gitconfig"))
    return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True).strip()

def check_plan(plan):
    manifest = check_manifest(MANIFEST)
    jobs = [{"index": i, "evaluation_split": split, "task": task, "seed": seed,
        "planner_timeout_s": manifest["splits"][split]["timeout_seconds"],
        "relative_output": f"{split}/{task}_s{seed}"}
        for i, (split, task, seed) in enumerate(expected_cells(manifest))]
    checks = {
        "run_id": "b0-astra-target50-01", "candidate_cohort": COHORT,
        "concurrency": 8, "physical_gpus": [4, 5, 6, 7], "workers_per_gpu": 2,
        "worker_slots": [{"slot": i, "physical_gpu": gpu}
                         for i, gpu in enumerate([4,4,5,5,6,6,7,7])],
        "model": "gpt-6-astra", "reasoning_effort": "low",
        "max_model_responses_per_cell": 100, "memory_profile": "local",
        "automatic_retries": 0, "valid_result_rerun_within_cohort": False,
        "cell_count": 340, "task_count": 50, "jobs": jobs,
        "manifest_sha256": digest(MANIFEST), "rldx": manifest["runtime_protocol"]}
    for key, value in checks.items():
        if plan.get(key) != value:
            raise ValueError(f"Unexpected formal plan field: {key}")
    if plan["scheduler"]["mode"] != "continuous_refill" or plan["scheduler"]["batch_barrier"]:
        raise ValueError("Continuous refill is required")
    return manifest

def layout(plan, job, slot):
    label = f"{plan['run_id']}-j{job['index']:03d}"
    worker = ROOT / "state/workers" / plan["run_id"] / f"j{job['index']:03d}"
    episode = ROOT / "artifacts/B0" / plan["run_id"] / job["relative_output"]
    return label, worker, episode

def command_for(plan, job, slot):
    _, _, episode = layout(plan, job, slot)
    return ["rpent", "--robot", "robocasa", "--task-name", job["task"],
        "--split", "target", "--seed", str(job["seed"]),
        "--vla-model-path", str(ROOT / "checkpoints/rldx-1-ft-rc365"),
        "--cuda-device", str(slot.gpu), "--planner", "codex", "--model", "gpt-6-astra",
        "--reasoning-effort", "low", "--max-turns", "100",
        "--planner-timeout-s", str(job["planner_timeout_s"]),
        "--memory-profile", "local", "--memory-dir", str(ROOT / "memory/snapshot/robocasa"),
        "--output-dir", str(episode)]

def input_check():
    for name in ["t06-w2-02", "t06-w4-02", "t06-w8-01"]:
        if json.loads((ROOT / "reports" / f"{name}-post-acceptance.json").read_text())["accepted"] is not True:
            raise ValueError("Smoke acceptance missing")
    source = json.loads((ROOT / "reports/t06-final-input-source-check.json").read_text())
    for repo in source["source_repositories"]:
        path = ROOT / "upstream" / repo["repo"]
        if git(path, "rev-parse", "HEAD") != repo["commit"] or git(path, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError(f"Source changed: {repo['repo']}")
    inputs = json.loads((ROOT / "reports/hf-small-files-verification.json").read_text())
    for item in inputs:
        if digest(ROOT / item["path"]) != item["sha256"]:
            raise ValueError(f"Pinned input changed: {item['path']}")
    for item in json.loads((ROOT / "reports/weight-verification.json").read_text()):
        if not item["verified"] or (ROOT / item["path"]).stat().st_size != item["size"]:
            raise ValueError("Weight shard missing or wrong size")
    norm = lambda name: re.sub(r"[-_.]+", "-", name).lower()
    packages = {norm(d.metadata["Name"]): d.version for d in importlib.metadata.distributions()}
    expected = json.loads((ROOT / "reports/installed-environment.json").read_text())["packages"]
    if packages != {norm(k): v for k, v in expected.items()}:
        raise ValueError("Installed package set differs from recorded environment")
    return {"small_files_rehashed": len(inputs), "source_repositories": source["source_repositories"],
        "installed_packages": len(packages),
        "large_weights": "prior full SHA256 verification retained; current sizes checked"}

def require_approval(approval, lock_digest, plan):
    expected = {"kind": "formal_baseline_owner_approval", "run_lock_sha256": lock_digest,
        "run_id": plan["run_id"], "cohort": COHORT, "episodes": 340,
        "concurrency": 8, "physical_gpus": [4,5,6,7], "automatic_retries": 0,
        "approved": True}
    if any(approval.get(key) != value for key, value in expected.items()):
        raise ValueError("Explicit formal owner approval matching this run lock is required")
    if not approval.get("owner_message") or not approval.get("recorded_utc"):
        raise ValueError("Owner approval evidence is required")

def ensure_fresh(plan):
    for path in [ROOT / "artifacts/B0" / plan["run_id"],
                 ROOT / "state/workers" / plan["run_id"],
                 ROOT / "reports" / f"{plan['run_id']}-journal.jsonl"]:
        if path.exists():
            raise FileExistsError(f"Run already used; no automatic resume/retry: {path}")
    for directory in ["reports", "logs"]:
        if any((ROOT / directory).glob(f"{plan['run_id']}-j*")):
            raise FileExistsError("Per-cell evidence already exists")


def runtime_preflight():
    expected_proxy = "http://127.0.0.1:18443"
    if any(os.environ.get(key) != expected_proxy for key in ["HTTPS_PROXY","HTTP_PROXY","https_proxy","http_proxy"]):
        raise ValueError("Source the authorized network-relay-env.sh before preflight")
    if os.environ.get("CODEX_CA_CERTIFICATE") != str(ROOT / "vendor/certs/ca-bundle.pem"):
        raise ValueError("Expected verified enterprise CA configuration")
    if os.environ.get("ROBOCASA_ASSETS_PATH") != str(ROOT / "assets/robocasa"):
        raise ValueError("Source the recorded environment before preflight")
    if shutil.which("rpent") != str(ROOT / ".venv-robocasa/bin/rpent"):
        raise ValueError("Unexpected RPent executable")
    auth = ROOT / "state/codex-auth/auth.json"
    if not auth.is_file() or auth.stat().st_mode & 0o077:
        raise ValueError("Missing or insecure authorized account credentials")
    with socket.create_connection(("127.0.0.1",18443),timeout=5):
        pass
    gpu = subprocess.check_output(["nvidia-smi","--id=4,5,6,7",
        "--query-gpu=index,uuid,memory.used,utilization.gpu","--format=csv,noheader,nounits"],
        text=True,timeout=10)
    rows = [line.strip().split(", ") for line in gpu.splitlines() if line.strip()]
    if {int(row[0]) for row in rows} != {4,5,6,7}:
        raise ValueError("Authorized GPUs unavailable")
    if any(int(row[2]) > 1024 for row in rows):
        raise ValueError("Authorized GPUs have existing workloads; review before launch")
    return {"relay_tcp_reachable":True, "relay_note":"TCP readiness only; account/service availability may change",
        "gpus":[{"index":int(row[0]),"uuid":row[1],"memory_used_mib":int(row[2]),
                 "utilization_percent":int(row[3])} for row in rows]}

def preflight(plan, lock):
    check_plan(plan)
    if lock["plan_sha256"] != digest(PLAN) or lock["cohort"] != COHORT:
        raise ValueError("Frozen plan changed")
    if set(lock["files_sha256"]) != set(FILES):
        raise ValueError("Run-lock file inventory changed")
    for name, sha in lock["files_sha256"].items():
        if digest(ROOT / name) != sha:
            raise ValueError(f"Frozen file changed: {name}")
    ensure_fresh(plan)
    details = input_check()
    return {"preflight": "passed", "model_calls": 0, "episodes": 340,
        "splits": {"atomic":180, "composite_seen":80, "composite_unseen":80},
        "slots": plan["worker_slots"], "inputs": details, "runtime":runtime_preflight(), "owner_approval_checked": False}

def validate_cell(episode, job):
    # Isolate the completed cell from other workers' partially written results.
    with tempfile.TemporaryDirectory(prefix="formal-cell-validation-", dir=ROOT / "tmp") as tmp:
        cell = Path(tmp) / job["relative_output"]
        cell.mkdir(parents=True)
        (cell / "result.json").symlink_to(episode / "result.json")
        summary, errors = validate(Path(tmp))
    expected_missing = {f"{split}/{task}_s{seed}/result.json: missing result.json"
        for split, task, seed in expected_cells(check_manifest(MANIFEST))
        if f"{split}/{task}_s{seed}" != job["relative_output"]}
    # Keep exact original validator message formatting in one place.
    if summary["valid_cells"] != 1 or len(errors) != 339 or set(errors) != expected_missing:
        raise ValueError("Cell failed unchanged upstream protocol validation")

def live_worker_pids(worker, process_group=None):
    """Detect inherited worker env even if a descendant creates a new session.
    Read only selected variables; never persist/print arbitrary process env.
    """
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            if stat[0] == "Z":
                continue
            same_group = process_group is not None and int(stat[2]) == process_group
            values = (entry / "environ").read_bytes().split(b"\0")
            own_env = any(value == f"{key}={worker / relative}".encode()
                          for key, relative in [("CODEX_HOME","codex"), ("TMPDIR","tmp")]
                          for value in values)
            if same_group or own_env:
                found.append(int(entry.name))
        except (FileNotFoundError, ProcessLookupError):
            continue
        except PermissionError:
            # Other users' processes cannot inherit our fresh worker namespace.
            if entry.stat().st_uid == os.getuid():
                raise RuntimeError("Cannot inspect same-user process cleanup")
    return sorted(found)

def accept_cell(details, job, process_group=None):
    from PIL import Image
    import imageio_ffmpeg
    episode = Path(details["episode"])
    validate_cell(episode, job)
    issues = isolation_check([details])  # Ports may be reused by NON-overlapping episodes.
    remaining = live_worker_pids(Path(details["worker_root"]), process_group)
    if remaining:
        issues.append("Original episode processes remain alive")
    status = json.loads((ROOT / "reports" / f"{details['label']}-status.json").read_text())
    paths = status.get("child_environment_paths", {})
    if set(paths) != PATH_KEYS or not all(
        value and Path(value).is_relative_to(Path(details["worker_root"])) for value in paths.values()):
        issues.append("Effective writable paths not worker-local")
    if details["returncode"] != 0 or status["returncode"] != 0:
        issues.append("Nonzero original process exit")
    destination = ROOT / "reports" / f"{details['label']}-derived"
    subprocess.run([sys.executable, str(ROOT / "scripts/extract_episode.py"),
        "--episode", str(episode), "--launcher-status",
        str(ROOT / "reports" / f"{details['label']}-status.json"),
        "--resources", details["resource_summary"], "--output", str(destination)],
        cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    summary = json.loads((destination / "summary.json").read_text())
    issues.extend(summary["issues"])
    images = 0
    for path in episode.rglob("*.png"):
        if not path.is_file():
            continue
        with Image.open(path) as image:
            image.load()
        images += 1
    media = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error",
        "-i", str(episode / "episode.mp4"), "-f", "null", "-"],
        capture_output=True, timeout=180)
    if media.returncode or not images:
        issues.append("Media validation failed")
    for item in json.loads((destination / "artifact-inventory.json").read_text()):
        if digest(episode / item["path"]) != item["sha256"]:
            issues.append("Raw evidence changed during extraction")
    return {"accepted": not issues, "issues": issues, "live_worker_pids": remaining,
        "port_check": "three per-cell RPC ports observed; own process group and worker env have exited; historical port reuse allowed",
        "observed_ports": details["observed_ports"],
        "observed_codex_threads": details["observed_codex_threads"],
        "images": images, "video_decode_returncode": media.returncode,
        "derived_summary": str(destination / "summary.json")}

def execute_job(plan, job, slot, journal, seen_threads, seen_lock):
    label, worker, episode = layout(plan, job, slot)
    env = worker_env(worker, slot.gpu)
    command = command_for(plan, job, slot)
    resources = ROOT / "reports" / f"{label}-resources.jsonl"
    outer = [sys.executable, "scripts/run_recorded.py", "--label", label, "--",
        sys.executable, "scripts/measure_process.py", "--gpu-device", str(slot.gpu),
        "--output", str(resources), "--", *command]
    details = {"label": label, "job": job, "slot": slot.index, "physical_gpu": slot.gpu,
        "worker_root": str(worker), "codex_home": env["CODEX_HOME"], "episode": str(episode),
        "command": command, "resource_summary": str(resources.with_suffix(".summary.json"))}
    write_new(ROOT / "reports" / f"{label}-launch.json", details)
    record(journal, {"event": "episode_started", **details})
    with (ROOT / "logs" / f"{label}-supervisor.log").open("x") as log:
        process = subprocess.Popen(outer, cwd=ROOT, env=env, stdout=log,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        details["returncode"] = process.wait()
    outcome = classify(episode, details["returncode"])
    try:
        acceptance = accept_cell(details, job, process.pid)
        with seen_lock:
            for thread in acceptance["observed_codex_threads"]:
                if thread in seen_threads:
                    acceptance["issues"].append("Codex thread reused across episodes")
                seen_threads.add(thread)
        acceptance["accepted"] = not acceptance["issues"]
    except Exception as exc:
        acceptance = {"accepted": False, "error_type": type(exc).__name__}
    write_new(ROOT / "reports" / f"{label}-acceptance.json", acceptance)
    if not acceptance["accepted"]:
        outcome = dict(outcome, original_classification=outcome["classification"],
                       classification="evidence_or_cleanup_requires_review")
    record(journal, {"event":"episode_accepted", "label":label, "acceptance":acceptance, **outcome})
    return dict(outcome, label=label, acceptance=acceptance)

def quota_snapshot(run_id, when):
    destination = ROOT / "reports" / f"{run_id}-account-limits-{when}.json"
    result = subprocess.run([sys.executable, str(ROOT / "scripts/read_account_limits.py"),
                             "--output", str(destination)], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=50)
    return {"path": str(destination), "process_returncode": result.returncode}

def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    plan = json.loads(PLAN.read_text())
    check_plan(plan)
    if args.freeze:
        inputs = input_check()
        ensure_fresh(plan)
        lock = {"schema":1, "created_utc":utc(), "run_id":plan["run_id"], "cohort":COHORT,
            "formal_execution_authorized":False, "plan_sha256":digest(PLAN),
            "files_sha256":{name:digest(ROOT / name) for name in FILES},
            "harness_code_commit":git(ROOT,"rev-parse","HEAD"), "inputs":inputs}
        write_new(args.lock, lock)
        print(json.dumps({"run_lock":str(args.lock), "sha256":digest(args.lock), "model_calls":0}))
        return 0
    lock = json.loads(args.lock.read_text())
    if args.run:
        if args.approval is None:
            parser.error("--run requires matching formal owner approval")
        require_approval(json.loads(args.approval.read_text()), digest(args.lock), plan)
    lock_file = (ROOT / "state/worker-queue.lock").open("a")
    fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    report = preflight(plan, lock)
    if args.preflight:
        if args.report:
            write_new(args.report, report)
        print(json.dumps(report))
        return 0
    # No output directories, auth copies or inference before approval + preflight.
    run_root = ROOT / "artifacts/B0" / plan["run_id"]
    run_root.mkdir(parents=True, exist_ok=False)
    journal = ROOT / "reports" / f"{plan['run_id']}-journal.jsonl"
    record(journal, {"event":"formal_started", "run_lock_sha256":digest(args.lock),
                     "approval_sha256":digest(args.approval), "cohort":COHORT})
    for when in ["before"]:
        try:
            record(journal, {"event":"account_snapshot", "when":when, **quota_snapshot(plan["run_id"],when)})
        except Exception as exc:
            record(journal, {"event":"account_snapshot_unavailable", "error_type":type(exc).__name__})
    seen_threads, seen_lock = set(), threading.Lock()
    slots = [Slot(s["slot"],s["physical_gpu"]) for s in plan["worker_slots"]]
    jobs = [dict(job, job_id=job["relative_output"]) for job in plan["jobs"]]
    results = run_queue(jobs, slots,
        lambda job, slot:execute_job(plan,job,slot,journal,seen_threads,seen_lock),
        lambda event:record(journal,event))
    write_new(ROOT / "reports" / f"{plan['run_id']}-queue.json", results)
    summary, errors = validate(run_root)
    try:
        final_inputs = input_check()
    except Exception as exc:
        final_inputs = {"error_type":type(exc).__name__}
        errors.append("Final immutable input verification failed")
    complete = not results["halted"] and not results["pending_job_ids"] and not errors and summary["valid_cells"] == 340
    write_new(ROOT / "reports" / f"{plan['run_id']}-final.json",
        {"accepted_complete_baseline":complete, "errors":errors, "valid_cells":summary["valid_cells"],
         "official_score":summary if complete else None, "final_inputs":final_inputs,
         "automatic_retries":0, "smoke_included":False})
    try:
        record(journal, {"event":"account_snapshot", "when":"after", **quota_snapshot(plan["run_id"],"after")})
    except Exception as exc:
        record(journal, {"event":"account_snapshot_unavailable", "error_type":type(exc).__name__})
    record(journal, {"event":"formal_finished", "accepted":complete})
    print(json.dumps({"accepted_complete_baseline":complete,"valid_cells":summary["valid_cells"]}))
    return 0 if complete else 1

if __name__ == "__main__":
    raise SystemExit(main())
