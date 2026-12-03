"""Small, deterministic observation summary over existing S1 access events.

Design reference: Video-RSI Final Harness (MIT), commit
5ad014499a5e009b75e3ef05ac83595b78adda09: agent._observed_windows,
tools' hierarchical observation goals, memory, skill_policy.
Written for S1's evidence refs; no upstream executable code copied.
"""
import json
from .interface import P1ToolBinding


def observation_history(session):
    """Successful serialized image deliveries only; never requested/planned windows.

    The subscription transport sends these same images. The caller must additionally
    reconcile its stdio log after the run; this summary is not a vision receipt.
    """
    windows = []
    seen = set()
    per_question = {}
    for event in session.journal.events:
        if event["kind"] != "tool_transport_return":
            continue
        refs = [r for r in event["evidence"] if r["kind"] in ("video_frame", "state_image")]
        if not refs:
            continue
        # Event evidence must still be the actual refs registered by the adapter.
        assert all(session.adapter.delivered.get(r["evidence_id"]) == r for r in refs)
        qid = event["question_id"]
        novel = []
        for ref in refs:
            eid = ref["evidence_id"]
            # Requested window is metadata, not a distinct visual observation.
            loc = ref["locator"]
            identity = (ref["source_sha256"], loc.get("frame_index"),
                        loc.get("tool_step"), tuple(loc.get("crop") or ()),
                        ref["payload_sha256"])
            if identity not in seen:
                novel.append(eid)
                seen.add(identity)
        loc = refs[0]["locator"]
        pts = [r["locator"]["video_time_s"] for r in refs if r["kind"] == "video_frame"]
        gaps = [b-a for a, b in zip(pts, pts[1:])]
        camera = ("agentview" if pts else refs[0]["source_name"].split(".png/")[0])
        row = {
            "log_sequence": event["sequence"], "request_id": event["request_id"],
            "question_id": qid, "operation": event["operation"], "camera": camera,
            "requested_window_s": event["arguments"].get("start_s") is not None
                and [event["arguments"]["start_s"], event["arguments"]["end_s"]] or None,
            "actual_pts_s": pts, "frame_indices": [r["locator"]["frame_index"] for r in refs if r["kind"] == "video_frame"],
            "effective_sample_fps": round((len(pts)-1)/(pts[-1]-pts[0]), 6) if len(pts)>1 else None,
            "max_gap_s": round(max(gaps), 6) if gaps else None,
            "tool_step": loc.get("tool_step"), "crop": loc.get("crop"),
            "image_blocks": len(refs), "novel_visual_observations": len(novel),
            "evidence_refs": [r["evidence_id"] for r in refs],
            "novel_evidence_refs": novel,
        }
        windows.append(row)
        per_question[qid] = per_question.get(qid, 0) + len(novel)
    questions = [{
        "id": qid, "question": q["question"], "gap": q["gap"],
        "new_visual_observations": per_question.get(qid, 0),
        "status_model_reported": q["status"], "unresolved_reason": q["unresolved_reason"],
        "belief_after_model_reported": q["belief_after"],
    } for qid, q in session.questions.items()]
    return {
        "schema": "s1-observation-history-v1", "case_key": session.adapter.case["case_key"],
        "video_sha256": session.adapter.case["video_sha256"],
        "native_video_fps": session.adapter.case["fps"],
        "windows": windows, "questions": questions,
        "sampling_is_not_continuous_coverage": True,
        "semantic_sufficiency": "Not computed; question status is model-reported, not independent verification.",
        "video_to_tool_step": "Unknown",
        "delivery_scope": "Successful adapter image responses; actual stdio sends reconciled after run.",
    }


def compact_history(history):
    """Keep every observation's sampling details, omit long per-frame hashes in prompt."""
    return {**history, "windows": [
        {k: v for k, v in row.items() if k not in ("evidence_refs", "novel_evidence_refs")}
        for row in history["windows"]]}


class HistoryBinding(P1ToolBinding):
    def call(self, request):
        result = super().call(request)
        history = observation_history(self.session)
        self.session.journal.record(
            "observation_history_snapshot", after_action=request.get("action"),
            history=history, source="successful tool_transport_return events",
        )
        result["content"].append({"type": "text", "text": json.dumps(
            {"observation_history": compact_history(history)}, ensure_ascii=False)})
        return result
