"""Slot-bound, continuously replenished outer scheduling; no Agent/control changes.

execute(job, slot) must run one fresh independent episode process tree and return
only after it has exited and cleanup/acceptance has finished. There is no persistent
Agent, env or VLA reuse. This module alone cannot launch any model or baseline.
"""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from dataclasses import dataclass
import time

VALID = {"valid_success", "valid_failure", "valid_planner_timeout"}

@dataclass(frozen=True)
class Slot:
    index: int
    gpu: int

def run_queue(jobs, slots, execute, on_event=None):
    jobs = list(jobs)
    slots = list(slots)
    ids = [job["job_id"] for job in jobs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate job identity")
    if not slots or len({s.index for s in slots}) != len(slots):
        raise ValueError("nonempty unique worker slots required")
    if any(s.gpu not in {4, 5, 6, 7} for s in slots):
        raise ValueError("GPU outside authorized allocation")
    if any(sum(s.gpu == gpu for s in slots) > 2 for gpu in {4, 5, 6, 7}):
        raise ValueError("at most two worker slots per authorized GPU")
    emit = on_event or (lambda event: None)
    events = []
    outcomes = []
    cursor = 0
    halted = False

    def record(event):
        entry = dict(event, monotonic_s=time.monotonic())
        events.append(entry)
        emit(entry)

    with ThreadPoolExecutor(max_workers=len(slots)) as pool:
        active = {}
        def submit(slot):
            nonlocal cursor
            job = jobs[cursor]
            cursor += 1
            record({"event":"dispatch", "job_id":job["job_id"],
                    "slot":slot.index, "gpu":slot.gpu})
            active[pool.submit(execute, job, slot)] = (job, slot)

        for slot in slots:
            if cursor < len(jobs):
                submit(slot)
        while active:
            done, _ = wait(active, return_when=FIRST_COMPLETED)
            freed = []
            # Observe all already-finished errors before replenishing any freed slot.
            for future in done:
                job, slot = active.pop(future)
                try:
                    outcome = future.result()
                    if not isinstance(outcome, dict):
                        raise TypeError("execute must return an outcome mapping")
                    accepted = (outcome.get("classification") in VALID and
                                outcome.get("automatic_retry") is False)
                except Exception as exc:
                    outcome = {"classification":"execution_exception",
                               "error_type":type(exc).__name__, "automatic_retry":False}
                    accepted = False
                outcomes.append({"job_id":job["job_id"], "slot":slot.index,
                                 "gpu":slot.gpu, "outcome":outcome})
                if not accepted:
                    halted = True
                record({"event":"finished", "job_id":job["job_id"],
                        "slot":slot.index, "gpu":slot.gpu,
                        "classification":outcome.get("classification"),
                        "accepted":accepted})
                freed.append(slot)
            if not halted:
                for slot in sorted(freed, key=lambda s:s.index):
                    if cursor < len(jobs):
                        submit(slot)
    return {"outcomes":outcomes, "pending_job_ids":ids[cursor:],
            "halted":halted, "automatic_retries":0, "events":events}
