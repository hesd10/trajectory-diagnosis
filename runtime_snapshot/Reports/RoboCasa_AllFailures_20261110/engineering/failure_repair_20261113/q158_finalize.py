"""Offline reconciliation for Q158 after deterministic score repair."""
from __future__ import annotations
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
B = ROOT / 'Reports/RoboCasa_AllFailures_20261110'
K = ROOT / 'Reports/RoboCasa_KeyProcess_AllFailures_20261110'
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(B))

from common import read, sha, put, now, verify_lock
import phase


def main():
    cid = 'Q158'
    row = next(r for r in phase.selected() if r['case_id'] == cid)
    assert row['case_id'] == cid
    base = B / 'base_inputs' / cid
    assert (base / 'INPUT_LOCK.json').exists()
    assert read(base / 'INPUT_LOCK.json')['execution_id'] == row['execution_id']
    for kind in ('direct', 'reflect', 'fixed', 'active'):
        p = phase.method_path(cid, kind)
        assert p is not None, f'missing method stage: {kind}'
        assert verify_lock(p)['status'] == 'COMPLETE'
        phase.verify_method_binding(cid, kind, p)
    ref = K / 'references' / f'{cid}.json'
    score = K / 'scores' / f'{cid}.json'
    assert ref.exists() and score.exists()
    assert sha(ref) == read(ref.with_suffix('.lock.json'))['sha256']
    assert sha(score) == read(score.with_suffix('.lock.json'))['sha256']
    assert not read(ref).get('protocol_issues')
    assert not read(score).get('protocol_issues')
    marker = B / 'completed' / f'{cid}.json'
    payload = {
        'case_id': cid,
        'utc': now(),
        'score_sha256': sha(score),
        'reference_sha256': sha(ref),
        'scope': 'four generation paths and six key-process scored outputs',
        'offline_reconciliation': True,
        'source_attempt': 'Reports/RoboCasa_AllFailures_20261110/engineering/failure_repair_20261113/q158_score_schema_repair.py',
    }
    if marker.exists():
        assert read(marker) == payload, 'existing Q158 marker differs; refuse overwrite'
    else:
        put(marker, payload)
    print(payload)


if __name__ == '__main__':
    main()
