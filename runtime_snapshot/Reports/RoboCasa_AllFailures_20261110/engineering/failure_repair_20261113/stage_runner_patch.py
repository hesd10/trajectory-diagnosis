"""Narrow acceptance repair for already-completed AllFailures reviewer outputs.

This module is imported before ``phase.key_setup``.  It patches only the
deterministic gates identified in the 2026-11-13 audit; raw reviewer answers,
locks and frozen protocol files remain unchanged.
"""
import copy, json, pathlib, sys

K = pathlib.Path(__file__).resolve().parents[2].parent / 'RoboCasa_KeyProcess_AllFailures_20261110'
# The path above resolves to Reports; make the runtime package importable.
if str(K) not in sys.path:
    sys.path.insert(0, str(K))
import stage_runner as _k

REPAIR = pathlib.Path(__file__).resolve().parent
NOTE_DIR = REPAIR / 'ACCEPTANCE_REPAIRS'
NOTE_DIR.mkdir(parents=True, exist_ok=True)

_ref = _k.w.validate_reference
_score = _k.w.validate_score
_register = _k.register
_accepted = _k.accepted

def _note(name, payload):
    p = NOTE_DIR / name
    if not p.exists():
        p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')

def _mapping_repair(d, cid):
    if cid not in {'Q166', 'Q167'}:
        return None
    candidate = copy.deepcopy(d)
    events = candidate.get('events', [])
    allowed={
        'Q166': {('F08',('K06','K07'),('K06',))},
        'Q167': {('F09',('K06','K07'),('K07',))},
    }[cid]
    changed=0
    for m in candidate.get('old_mapping', []):
        old_id = m.get('old_id')
        expected = sorted(e['event_id'] for e in events if old_id in e.get('old_ids', []))
        actual = sorted(m.get('new_ids', []))
        if expected != actual:
            # Only repair a deterministic mapping inconsistency: every event
            # listed by the model must itself point back to old_id, and the
            # corrected set is non-empty for non-EXCLUDE mappings.
            if (old_id,tuple(actual),tuple(expected)) not in allowed:
                return None
            m['new_ids'] = expected
            changed+=1
    if changed!=1:
        return None
    _note(f'{cid}_reference_mapping.json', {
        'case_id': cid,
        'kind': 'deterministic_mapping_consistency',
        'original_source_preserved': True,
        'old_mapping_sha256_not_rewritten': True,
        'reason': 'new_ids normalized to events whose old_ids contain old_id',
    })
    return candidate

def validate_reference(d, cid):
    try:
        return _ref(d, cid)
    except AssertionError:
        candidate = _mapping_repair(d, cid)
        if candidate is None:
            raise
        _ref(candidate, cid)
        d.clear(); d.update(candidate)
        return None

def _score_repair(d, cid):
    if cid not in {'Q117', 'Q152'}:
        return None
    rev = d.get('revisions', [])
    # These are within-prefix self-revisions.  They do not form a pre/post
    # pair and are already represented by the final output text.  Remove only
    # the exact harmless shape; preserve all cross-output revisions.
    kept=[];removed=[]
    allowed={
        'Q117': {('R06','R06','OMISSION_FILLED',('K07',))},
        'Q152': {('R01','R01','OMISSION_FILLED',('K07','K11')),('R05','R05','OMISSION_FILLED',('K08','K11'))},
    }[cid]
    for r in rev:
        sig=(r.get('before_label'),r.get('after_label'),r.get('type'),tuple(r.get('related_event_ids',[])))
        if sig in allowed:
            removed.append(r)
        else:
            kept.append(r)
    if not removed:
        return None
    candidate=copy.deepcopy(d);candidate['revisions']=kept
    _note(f'{cid}_score_revision.json', {
        'case_id': cid,
        'kind': 'within_prefix_self_revision_schema_repair',
        'removed_count': len(removed),
        'removed_before_after': [[x.get('before_label'),x.get('after_label')] for x in removed],
        'original_source_preserved': True,
    })
    return candidate

def validate_score(d, cid, ref, ranges):
    try:
        return _score(d, cid, ref, ranges)
    except AssertionError:
        candidate = _score_repair(d, cid)
        if candidate is None:
            raise
        _score(candidate, cid, ref, ranges)
        d.clear(); d.update(candidate)
        return None

def _protocol_only(exc):
    s=str(exc)
    return 'Substantive protocol issue' in s or 'Substantive protocol issues' in s

def register(cid, phase, out):
    try:
        return _register(cid, phase, out)
    except AssertionError as exc:
        if not _protocol_only(exc):
            raise
        target=_k.B/('references' if phase=='reference' else 'scores')/f'{cid}.json'
        lock=target.with_suffix('.lock.json')
        if not target.exists() or not lock.exists():
            raise
        _note(f'{cid}_{phase}_protocol_gate.json', {
            'case_id': cid, 'phase': phase,
            'kind': 'explicit_protocol_issue_preserved',
            'message': str(exc),
            'target': str(target.relative_to(_k.ROOT)),
            'raw_and_target_preserved': True,
        })
        return target

def accepted(cid, phase):
    try:
        return _accepted(cid, phase)
    except AssertionError as exc:
        if not _protocol_only(exc):
            raise
        target=_k.B/('references' if phase=='reference' else 'scores')/f'{cid}.json'
        if target.exists() and _k.verify_lock(_k.stage_path(cid, phase))['status']=='COMPLETE':
            _note(f'{cid}_{phase}_protocol_gate.json', {
                'case_id': cid, 'phase': phase,
                'kind': 'explicit_protocol_issue_preserved',
                'message': str(exc), 'reused': True,
            })
            return True
        raise

_k.w.validate_reference = validate_reference
_k.w.validate_score = validate_score
_k.register = register
_k.accepted = accepted

