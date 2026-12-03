"""Run a deployment/check command remotely and preserve its exact invocation."""
import argparse
import datetime
import json
import os
from pathlib import Path
import resource
import subprocess
import time

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--label", required=True)
parser.add_argument("command", nargs=argparse.REMAINDER)
args = parser.parse_args()
command = args.command[1:] if args.command[:1] == ["--"] else args.command
if not command or not args.label.replace("-", "").replace("_", "").isalnum():
    parser.error("command and simple label required")
defaults = dict(TMPDIR=str(root / "tmp"), PIP_CACHE_DIR=str(root / "cache/pip"),
           UV_CACHE_DIR=str(root / "cache/uv"), XDG_CACHE_HOME=str(root / "cache/xdg"),
           PIP_CONFIG_FILE="/dev/null", PIP_INDEX_URL="https://pypi.org/simple",
           HF_HOME=str(root / "cache/huggingface"), HF_HUB_CACHE=str(root / "cache/huggingface/hub"),
           GIT_CONFIG_GLOBAL=str(root / "config/gitconfig"))
env = dict(os.environ)
for name, value in defaults.items():
    env.setdefault(name, value)
path_keys = ["TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
             "HF_HOME", "HF_HUB_CACHE", "CODEX_HOME", "TORCH_HOME",
             "TORCH_EXTENSIONS_DIR", "NUMBA_CACHE_DIR", "MPLCONFIGDIR",
             "CUDA_CACHE_PATH", "__GL_SHADER_DISK_CACHE_PATH"]
start_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
started = time.perf_counter()
log_path = root / "logs" / (args.label + ".log")
if log_path.exists() or (root / "reports" / (args.label + "-status.json")).exists():
    parser.error("label already used; choose a fresh label to preserve earlier evidence")
with log_path.open("x") as log:
    log.write("COMMAND " + json.dumps(command) + "\n")
    log.flush()
    process = subprocess.run(command, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
record = {"command": command, "start_utc": start_utc,
          "child_environment_paths": {key: env.get(key) for key in path_keys},
          "wall_elapsed_s": time.perf_counter() - started, "returncode": process.returncode,
          "children_user_cpu_s": usage.ru_utime, "children_system_cpu_s": usage.ru_stime,
          "children_maxrss_kib": usage.ru_maxrss,
          "maxrss_definition": "Linux RUSAGE_CHILDREN high-water mark; not simultaneous summed process-tree RSS",
          "log": str(log_path.relative_to(root))}
(root / "reports" / (args.label + "-status.json")).write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record), flush=True)
raise SystemExit(process.returncode)
