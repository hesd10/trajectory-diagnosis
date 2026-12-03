"""Independent remote RPent smoke workers; never launches the formal baseline."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import threading
from validate_baseline import check_manifest, expected_cells, validate

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_GPUS = {4, 5, 6, 7}
SUPPORT_REVISION = "4b9f870d1287e0d38d7eb1445e6d8c60afe66dd7"
journal_lock = threading.Lock()

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def completed_identities():
    identities = set()
    for path in (ROOT / "artifacts").rglob("result.json"):
        try:
            record = json.loads(path.read_text())
            if record.get("valid") is True:
                identities.add((record["task_name"], record["seed"]))
        except (OSError, ValueError, KeyError):
            continue
    return identities

def preflight(plan):
    manifest = check_manifest(ROOT / "configs/target50_v2_astra.json")
    matrix = {(task, seed): split for split, task, seed in expected_cells(manifest)}
    existing = completed_identities()
    seen = set()
    if plan.get("planner") != {"model": "gpt-6-astra", "reasoning_effort": "low",
                              "max_turns": 100, "timeout_s": 1800}:
        raise ValueError("Smoke planner settings must match the reviewed original settings")
    if plan.get("full_baseline_authorized") is not False:
        raise ValueError("This launcher does not accept a formal baseline authorization")
    if plan.get("purpose") != "independent_worker_smoke":
        raise ValueError("Only smoke plans are accepted; formal baseline is separately gated")
    for stage in plan["stages"]:
        if not re.fullmatch(r"t06-w[248]-[0-9]{2}", stage["id"]):
            raise ValueError("Invalid stage identifier")
        if stage["workers"] not in (2, 4, 8) or len(stage["jobs"]) != stage["workers"]:
            raise ValueError("Stage requires exactly 2, 4 or 8 jobs matching worker count")
        if stage["id"].split("-")[1] != f"w{stage['workers']}":
            raise ValueError("Stage name and concurrency disagree")
        assignments = {}
        for job in stage["jobs"]:
            if type(job["seed"]) is not int:
                raise ValueError("Seed must be an integer")
            identity = (job["task"], job["seed"])
            if identity not in matrix or identity in existing or identity in seen:
                raise ValueError(f"Unknown, repeated or already-valid cell: {identity}")
            if matrix[identity] != "atomic":
                raise ValueError("This approved smoke plan is restricted to atomic cells")
            if job["gpu"] not in ALLOWED_GPUS:
                raise ValueError("GPU outside owner-authorized allocation")
            seen.add(identity)
            assignments[job["gpu"]] = assignments.get(job["gpu"], 0) + 1
        if max(assignments.values()) > (2 if stage["workers"] == 8 else 1):
            raise ValueError("Unsupported GPU sharing")
        if (ROOT / "artifacts/t06" / stage["id"]).exists():
            raise FileExistsError(f"Existing stage output: {stage['id']}")
    return manifest

def record(journal, event):
    with journal_lock:
        with journal.open("a") as stream:
            stream.write(json.dumps(dict(recorded_utc=utc(), **event)) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

def classify(episode, returncode):
    result_path = episode / "result.json"
    if result_path.is_file():
        result = json.loads(result_path.read_text())
        if result.get("valid") is True:
            kind = ("valid_success" if result.get("success") else
                    "valid_planner_timeout" if result.get("termination_reason") == "planner_timeout"
                    else "valid_failure")
            return {"classification": kind, "automatic_retry": False, "result": result}
    environment_evidence = (episode / "states.json").is_file()
    return {"classification": "infrastructure_or_invalid_result_requires_review",
            "environment_evidence_present": environment_evidence,
            "absence_of_environment_evidence_proves_retryable": False,
            "automatic_retry": False, "returncode": returncode}

def worker_env(worker, gpu):
    env = dict(os.environ)
    worker.mkdir(parents=True, exist_ok=False)
    auth_home = worker / "codex"
    auth_home.mkdir(mode=0o700)
    auth_file = auth_home / "auth.json"
    shutil.copyfile(ROOT / "state/codex-auth/auth.json", auth_file)
    auth_file.chmod(0o600)
    assignments = {
        "TMPDIR": "tmp", "XDG_CACHE_HOME": "cache/xdg",
        "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data",
        "TORCH_HOME": "cache/torch", "TORCH_EXTENSIONS_DIR": "cache/torch-extensions",
        "NUMBA_CACHE_DIR": "cache/numba", "MPLCONFIGDIR": "cache/matplotlib",
        "CUDA_CACHE_PATH": "cache/cuda", "__GL_SHADER_DISK_CACHE_PATH": "cache/nvidia",
        "HF_HOME": "cache/huggingface", "HF_HUB_CACHE": "cache/huggingface/hub",
    }
    for name, relative in assignments.items():
        path = worker / relative
        path.mkdir(parents=True, exist_ok=True)
        env[name] = str(path)
    snapshot_relative = Path("models--RLWRLD--RLDX-1-VLM/snapshots") / SUPPORT_REVISION
    source = ROOT / "cache/huggingface/hub" / snapshot_relative
    if not source.is_dir():
        raise FileNotFoundError(source)
    destination = Path(env["HF_HUB_CACHE"]) / snapshot_relative
    destination.parent.mkdir(parents=True)
    destination.symlink_to(source, target_is_directory=True)
    env.update(CODEX_HOME=str(auth_home), CUDA_VISIBLE_DEVICES=str(gpu),
               MUJOCO_EGL_DEVICE_ID=str(gpu), MUJOCO_GL="egl", PYOPENGL_PLATFORM="egl",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               RLDX_MAX_CHUNKS="40", RLDX_SETTLE_PATIENCE="999",
               RLDX_ACTION_STEPS_PER_CHUNK="8", PYTHONUNBUFFERED="1",
               PYTHONPATH=str(ROOT / "upstream/RPent"))
    return env

def execute_job(stage, index, job, manifest, journal):
    label = f"{stage['id']}-w{index:02d}-{job['task']}-s{job['seed']}"
    worker = ROOT / "state/workers" / stage["id"] / f"w{index:02d}"
    episode = ROOT / "artifacts/t06" / stage["id"] / "atomic" / f"{job['task']}_s{job['seed']}"
    env = worker_env(worker, job["gpu"])
    command = ["rpent", "--robot", "robocasa", "--task-name", job["task"],
        "--split", "target", "--seed", str(job["seed"]),
        "--vla-model-path", str(ROOT / "checkpoints/rldx-1-ft-rc365"),
        "--cuda-device", str(job["gpu"]), "--planner", "codex", "--model", "gpt-6-astra",
        "--reasoning-effort", "low", "--max-turns", "100", "--planner-timeout-s", "1800",
        "--memory-profile", "local", "--memory-dir", str(ROOT / "memory/snapshot/robocasa"),
        "--output-dir", str(episode)]
    resource_path = ROOT / "reports" / f"{label}-resources.jsonl"
    outer = [str(ROOT / ".venv-robocasa/bin/python"), "scripts/run_recorded.py",
        "--label", label, "--", str(ROOT / ".venv-robocasa/bin/python"),
        "scripts/measure_process.py", "--gpu-device", str(job["gpu"]),
        "--output", str(resource_path), "--", *command]
    details = {"worker_index": index, "job": job, "worker_root": str(worker),
        "episode": str(episode), "command": command,
        "codex_home": env["CODEX_HOME"], "hf_home": env["HF_HOME"],
        "shared_read_only_inputs": ["RLDX weights", "pinned VLM support snapshot", "frozen Memory"],
        "resource_summary": str(resource_path.with_suffix(".summary.json")),
        "launcher_source_sha256": {name: hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
            for name in ["run_worker_smoke.py", "run_recorded.py", "measure_process.py"]}}
    (ROOT / "reports" / f"{label}-launch.json").write_text(json.dumps(details, indent=2)+"\n")
    record(journal, {"event": "started", "label": label, **details})
    with (ROOT / "logs" / f"{label}-supervisor.log").open("x") as log:
        result = subprocess.run(outer, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    outcome = classify(episode, result.returncode)
    record(journal, {"event": "finished", "label": label, **outcome})
    return dict(details, label=label, returncode=result.returncode, **outcome)

def isolation_check(jobs):
    errors = []
    owners = {}
    for job in jobs:
        episode = Path(job["episode"])
        ports = set()
        for name in ["env_server.log", "vla_server.log", "run.log"]:
            path = episode / name
            if path.is_file():
                import re
                ports.update(re.findall(r"(?:RPC server listening on|ready at) http://127\.0\.0\.1:(\d+)", path.read_text()))
        threads = set()
        for stream in episode.glob("*.stream.jsonl"):
            for line in stream.read_text().splitlines():
                try:
                    payload = json.loads(line).get("payload", {})
                    if payload.get("thread_id"):
                        threads.add(payload["thread_id"])
                except (ValueError, AttributeError):
                    errors.append(f"{job['label']}: malformed stream")
        if len(ports) < 3 or len(threads) != 1:
            errors.append(f"{job['label']}: missing distinct env/VLA/MCP ports or single Codex thread")
        for kind, values in [("port", ports), ("thread", threads),
                             ("output", {job["episode"]}), ("codex_home", {job["codex_home"]}),
                             ("worker_root", {job["worker_root"]})]:
            for value in values:
                key = (kind, value)
                if key in owners:
                    errors.append(f"{kind} collision between {owners[key]} and {job['label']}")
                owners[key] = job["label"]
        job["observed_ports"] = sorted(ports)
        job["observed_codex_threads"] = sorted(threads)
    return errors

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--stage", required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    selected = [stage for stage in plan["stages"] if stage["id"] == args.stage]
    if len(selected) != 1:
        parser.error("choose exactly one known stage")
    stage = selected[0]
    selected_plan = dict(plan, stages=selected)
    manifest = preflight(selected_plan)
    if args.preflight:
        print(json.dumps({"stage": stage["id"], "workers": stage["workers"],
                          "jobs": stage["jobs"], "preflight": "passed", "inference_calls": 0}))
        return 0
    approval_path = ROOT / "state/worker-smoke-approval.json"
    approval = json.loads(approval_path.read_text())
    digest = hashlib.sha256(args.plan.read_bytes()).hexdigest()
    if approval.get("plan_sha256") != digest or stage["id"] not in approval.get("approved_stages", []):
        raise ValueError("No owner budget approval matching this concrete smoke plan")
    lock_file = (ROOT / "state/worker-queue.lock").open("a")
    fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    journal = ROOT / "reports" / f"{stage['id']}-journal.jsonl"
    if journal.exists():
        raise FileExistsError(journal)
    (ROOT / "artifacts/t06" / stage["id"]).mkdir(parents=True)
    record(journal, {"event": "stage_started", "plan_sha256": digest, "stage": stage["id"]})
    outcomes = []
    with ThreadPoolExecutor(max_workers=stage["workers"]) as pool:
        futures = [pool.submit(execute_job, stage, i, job, manifest, journal)
                   for i, job in enumerate(stage["jobs"])]
        for future in as_completed(futures):
            try:
                outcomes.append(future.result())
            except Exception as exc:
                record(journal, {"event": "worker_exception", "error_type": type(exc).__name__,
                                 "automatic_retry": False})
    errors = isolation_check(outcomes)
    if len(outcomes) != stage["workers"]:
        errors.append("one or more workers did not produce an outcome record")
    summary, validation_errors = validate(ROOT / "artifacts/t06" / stage["id"])
    expected_missing = 340 - stage["workers"]
    if summary["valid_cells"] != stage["workers"] or len(validation_errors) != expected_missing or any(
            "missing result.json" not in error for error in validation_errors):
        errors.append("present smoke cells failed original protocol validation")
    report = {"stage": stage, "jobs": outcomes, "isolation_errors": errors,
              "valid_smoke_cells": summary["valid_cells"], "formal_baseline": False,
              "whole_device_gpu_metrics_are_shared": stage["workers"] == 8,
              "automatic_retries": 0}
    (ROOT / "reports" / f"{stage['id']}-acceptance.json").write_text(json.dumps(report,indent=2)+"\n")
    record(journal, {"event": "stage_finished", "accepted": not errors})
    print(json.dumps({"stage": stage["id"], "accepted": not errors, "errors": errors}))
    return 0 if not errors else 1

if __name__ == "__main__":
    raise SystemExit(main())
