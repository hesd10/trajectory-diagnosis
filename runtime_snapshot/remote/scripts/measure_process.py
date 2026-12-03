"""External deployment/smoke resource sampler; never edits planner input or results."""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--interval", type=float, default=2.0)
parser.add_argument("--gpu-device", type=int, default=None, help="Physical GPU for separate whole-device metrics")
parser.add_argument("command", nargs=argparse.REMAINDER)
args = parser.parse_args()
command = args.command[1:] if args.command[:1] == ["--"] else args.command
if not command or args.interval <= 0:
    parser.error("command and positive interval required")
args.output.parent.mkdir(parents=True, exist_ok=True)
if args.output.exists():
    parser.error("refusing to overwrite existing resource evidence")
def device_metrics():
    if args.gpu_device is None:
        return None
    try:
        result = subprocess.run(
            ["nvidia-smi", f"--id={args.gpu_device}",
             "--query-gpu=index,uuid,memory.used,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, check=True)
        fields = [value.strip() for value in result.stdout.strip().split(",")]
        return {"index": int(fields[0]), "uuid": fields[1],
                "used_mib": int(fields[2]), "utilization_percent": int(fields[3])}
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as exc:
        return {"error_type": type(exc).__name__}

device_before = device_metrics()
started = time.monotonic()
child = subprocess.Popen(command)
tracked = {child.pid}
peak_rss = 0
peak_gpu = None
peak_device_gpu = None
sample_count = 0
gpu_query_successes = 0
errors = []
with args.output.open("x") as stream:
    while True:
        processes = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                status = {}
                for line in (entry / "status").read_text().splitlines():
                    key, _, value = line.partition(":")
                    if key in ("PPid", "VmRSS"):
                        status[key] = int(value.strip().split()[0])
                processes[int(entry.name)] = (status.get("PPid"),
                                              status.get("VmRSS", 0))
            except (OSError, ValueError, IndexError):
                continue
        current = {child.pid}
        while True:
            descendants = {pid for pid, data in processes.items() if data[0] in current}
            if descendants.issubset(current):
                break
            current |= descendants
        tracked |= current
        rss = sum(processes[pid][1] for pid in current if pid in processes)
        gpu = []
        try:
            query = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,gpu_uuid,used_gpu_memory",
                                    "--format=csv,noheader,nounits"], capture_output=True,
                                   text=True, timeout=5, check=True)
            gpu_query_successes += 1
            for line in query.stdout.splitlines():
                fields = [x.strip() for x in line.split(",")]
                if len(fields) == 3 and int(fields[0]) in current:
                    gpu.append({"pid": int(fields[0]), "gpu_uuid": fields[1],
                                "used_mib": int(fields[2]) if fields[2].isdigit() else None})
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            errors.append(type(exc).__name__)
        gpu_values = [item["used_mib"] for item in gpu if item["used_mib"] is not None]
        if gpu_values:
            peak_gpu = max(peak_gpu or 0, sum(gpu_values))
        device = device_metrics()
        if device and "used_mib" in device:
            peak_device_gpu = max(peak_device_gpu or 0, device["used_mib"])
        peak_rss = max(peak_rss, rss)
        stream.write(json.dumps({"elapsed_s": time.monotonic() - started,
                                 "pids": sorted(current), "tree_rss_kib": rss,
                                 "gpu_process_memory": gpu, "whole_device_gpu": device}) + "\n")
        stream.flush()
        sample_count += 1
        if child.poll() is not None:
            break
        time.sleep(args.interval)
summary = {"command": command, "returncode": child.returncode,
           "elapsed_s": time.monotonic() - started,
           "sample_interval_s": args.interval, "sample_count": sample_count,
           "sampled_peak_tree_rss_kib": peak_rss, "sampled_peak_gpu_memory_mib": peak_gpu,
           "whole_device_before": device_before,
           "sampled_peak_whole_device_gpu_memory_mib": peak_device_gpu,
           "gpu_process_attribution_observed": peak_gpu is not None,
           "gpu_query_successes": gpu_query_successes,
           "observed_pids": sorted(tracked), "gpu_query_errors": sorted(set(errors)),
           "limitations": "Sampled lower bounds; RSS sums shared pages; GPU PID namespaces may differ; missing process attribution is null, not zero. Whole-device GPU usage includes any other processes and graphics contexts; no per-tool timing."}
args.output.with_suffix(".summary.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary), flush=True)
raise SystemExit(child.returncode)
