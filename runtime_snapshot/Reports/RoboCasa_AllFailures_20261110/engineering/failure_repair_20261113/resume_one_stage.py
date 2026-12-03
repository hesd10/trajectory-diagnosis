"""Run one explicitly authorized missing stage with the quota recovery patch."""
from __future__ import annotations
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import phase_disk
import stage_runner
import quota_resume_patch


def main(case_id: str, phase: str) -> None:
    patch_hash = quota_resume_patch.install(stage_runner)
    print({'case': case_id, 'phase': phase, 'quota_resume_patch_sha256': patch_hash}, flush=True)
    with phase_disk.original.live_slots(case_id):
        phase_disk.main(case_id, phase)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: resume_one_stage.py CASE PHASE')
    main(sys.argv[1], sys.argv[2])
