"""Offline-only evidence extraction from a completed, original RPent episode."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--episode", type=Path, required=True)
parser.add_argument("--launcher-status", type=Path, required=True)
parser.add_argument("--resources", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
episode = args.episode.resolve()
output = args.output.resolve()
if output == episode or output.is_relative_to(episode):
    parser.error("derived reports must be outside original episode artifacts")
if output.exists():
    parser.error("refusing to overwrite derived evidence")
launcher = json.loads(args.launcher_status.read_text())
result = json.loads((episode / "result.json").read_text())
transcripts = sorted(episode.glob("transcript_*.json"))
if len(transcripts) != 1:
    raise ValueError(f"expected exactly one transcript; found {len(transcripts)}")
transcript = json.loads(transcripts[0].read_text())
states = json.loads((episode / "states.json").read_text())
resources = json.loads(args.resources.read_text())
stats = transcript.get("stats", {})
issues = []
events = []
snapshots = []
tool_counts = {}
raw_files = sorted(episode.glob("*.stream.jsonl"))
if len(raw_files) != 1:
    raise ValueError(f"expected one Codex stream; found {len(raw_files)}")
raw = raw_files[0]
for line_number, line in enumerate(raw.open(), 1):
    data = json.loads(line)
    method = data.get("method", data.get("type"))
    payload = data.get("payload", data.get("params", {}))
    reference = {"file": raw.name, "line": line_number}
    if method == "thread/tokenUsage/updated":
        total = payload.get("token_usage", {}).get("total")
        keys = ("input_tokens", "cached_input_tokens", "output_tokens",
                "reasoning_output_tokens")
        if isinstance(total, dict) and all(
            isinstance(total.get(k), int) and not isinstance(total[k], bool)
            and total[k] >= 0 for k in keys
        ):
            snapshots.append({"total": {k: total[k] for k in keys}, "source": reference})
    elif method == "item/completed":
        item = payload.get("item", {})
        kind = item.get("type")
        if kind not in {"mcpToolCall", "dynamicToolCall", "commandExecution", "fileChange"}:
            continue
        tool = item.get("tool", kind)
        tool_counts[tool] = tool_counts.get(tool, 0) + 1
        text_blocks = [
            block.get("text", "") for block in item.get("result", {}).get("content", [])
            if isinstance(block, dict) and block.get("type") == "text"
        ] if isinstance(item.get("result"), dict) else []
        feedback = any("task_progress" in text or "success_criteria" in text
                       for text in text_blocks)
        returned_step = None
        for text in text_blocks:
            try:
                body = json.loads(text)
            except ValueError:
                continue
            value = body.get("step") if isinstance(body, dict) else None
            if isinstance(value, int) and not isinstance(value, bool):
                returned_step = value
        events.append({
            "event_id": f"tool-{len(events):06d}", "kind": kind,
            "item_id": item.get("id"), "tool": tool,
            "arguments": item.get("arguments"), "status": item.get("status"),
            "sdk_reported_tool_duration_ms": item.get("duration_ms"),
            "timestamp_utc": None, "source": reference, "online_visible": True,
            "source_sequence": line_number, "returned_step": returned_step,
            "visibility": "benchmark_feedback" if feedback else "agent_visible",
        })
    elif method == "turn/completed":
        events.append({"event_id": f"turn-{line_number:06d}", "kind": method,
                       "source": reference, "online_visible": False, "source_sequence": line_number})

mapping = {"input_tokens": "total_input_tokens",
           "cached_input_tokens": "total_cached_input_tokens",
           "output_tokens": "total_output_tokens",
           "reasoning_output_tokens": "total_reasoning_output_tokens"}
producer_total = {k: stats.get(v) for k, v in mapping.items()}
matches = [s for s in snapshots if s["total"] == producer_total]
usage = None
usage_source = None
if matches:
    usage = producer_total
    usage_source = matches[-1]["source"]
elif snapshots:
    usage = snapshots[-1]["total"]
    usage_source = snapshots[-1]["source"]
    issues.append("final transcript usage differs from last observed cumulative stream total")
else:
    issues.append("no valid cumulative token usage notification observed")
if usage and usage["cached_input_tokens"] > usage["input_tokens"]:
    issues.append("cached token count exceeds total input tokens")

artifact_references = []
steps = states.get("steps", [])
for position, step in enumerate(steps):
    index = step["step_idx"]
    related = next((event for event in events
                    if event.get("returned_step") == index), None)
    events.append({
        "event_id": f"state-{index:06d}", "kind": "state_capture",
        "source": {"file": "states.json", "json_pointer": f"/steps/{position}"},
        "step_idx": index, "timestamp_utc": None,
        "source_sequence": 0 if index == 0 else related.get("source_sequence") if related else None,
        "related_tool_event_id": related.get("event_id") if related else None,
        "ordering_basis": "initial capture" if index == 0 else "first SDK tool completion returning this step; capture precedes return",
        "command": step.get("command"), "handler_elapsed_s": step.get("elapsed_s"),
        "handler_timing_excludes_capture": True,
        "environment_success": step.get("extras", {}).get("success"),
        "task_progress_visibility": "benchmark_feedback",
        "additional_derived_data_visibility": "offline_only",
    })
    for name in step.get("artifacts", []):
        relative = Path(name) / f"{index:02d}{Path(name).suffix}"
        path = (episode / relative).resolve()
        if not path.is_relative_to(episode):
            raise ValueError(f"artifact escapes episode: {relative}")
        artifact_references.append({
            "step_idx": index, "artifact": name, "path": str(relative),
            "exists": path.is_file(),
            "missing_reason": None if path.is_file() else "not_present_at_extraction; may be pruned",
        })
for name in states.get("run_artifacts", []):
    path = (episode / name).resolve()
    if not path.is_relative_to(episode):
        raise ValueError(f"artifact escapes episode: {name}")
    artifact_references.append({"step_idx": None, "artifact": name,
                                "path": name, "exists": path.is_file()})
inventory = []
for path in sorted(episode.rglob("*")):
    if not path.is_file():
        continue
    if not path.resolve().is_relative_to(episode):
        raise ValueError(f"file escapes episode: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    inventory.append({"path": str(path.relative_to(episode)), "size": path.stat().st_size,
                      "sha256": digest.hexdigest()})
final_state_success = steps[-1].get("extras", {}).get("success") if steps else None
if final_state_success is not None and final_state_success != result.get("success"):
    issues.append("last recorded environment success differs from result.json")
video = episode / "episode.mp4"
report = {
    "schema_version": 1, "extracted_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "episode_root": str(episode), "source_artifacts_modified": False,
    "result": result, "transcript_error": transcript.get("error"),
    "environment_success_final_state": final_state_success,
    "timing": {
        "outer_process_wall_s": launcher.get("wall_elapsed_s"),
        "rpent_result_elapsed_s": result.get("elapsed_s"),
        "codex_planner_elapsed_s": stats.get("elapsed_s"),
        "simulation_time_s": None,
        "definitions": "Outer wall includes startup/exit; RPent excludes startup but includes capture and cleanup; Codex is its own solve interval. Never add nested timings or subtract estimated network latency.",
    },
    "usage": {"cumulative_tokens": usage, "observed": bool(matches or snapshots),
              "source": usage_source, "snapshot_count": len(snapshots),
              "aggregation": "final transcript cumulative total corroborated by stream; never summed",
              "billing_usd": None, "subscription_remaining": None,
              "reason": "No billing or remaining-subscription data provided by RPent artifacts"},
    "planner_counts": {"model_responses": stats.get("turns_used"),
                       "producer_tool_calls": stats.get("tool_calls"),
                       "observed_tools": tool_counts},
    "resources": resources,
    "artifacts": {"steps": len(steps), "files": len(inventory),
                  "video_present": video.is_file(),
                  "video_bytes": video.stat().st_size if video.is_file() else None,
                  "missing_step_artifacts": sum(not x["exists"] for x in artifact_references
                                                if x["step_idx"] is not None)},
    "issues": issues,
    "limitations": ["One smoke episode is not a success-rate estimate.",
                    "SDK tool durations and handler elapsed values have different boundaries.",
                    "Source stream has no reliable per-event wall timestamp; missing timestamps remain null.",
                    "Whole-device GPU usage may include unrelated work.",
                    "Existing task_progress/success_criteria are benchmark_feedback, not purely visual observations."],
}
output.mkdir(parents=True)
(output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
(output / "artifact-inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")
(output / "artifact-references.json").write_text(json.dumps(artifact_references, indent=2) + "\n")
events.sort(key=lambda event: (
    event.get("source_sequence") if event.get("source_sequence") is not None else float("inf"),
    0 if event.get("kind") == "state_capture" else 1))
with (output / "events.jsonl").open("w") as stream:
    for event in events:
        stream.write(json.dumps(event) + "\n")
print(json.dumps({"success": result.get("success"), "valid": result.get("valid"),
                  "termination_reason": result.get("termination_reason"),
                  "timing": report["timing"], "usage": report["usage"],
                  "artifacts": report["artifacts"], "issues": issues}), flush=True)
