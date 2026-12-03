"""Explicit conditional authorization, independent of token usage or score preference."""
import json,hashlib,pathlib
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1]
from settings import PILOT,DEVELOPMENT
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def assert_authorized(cid):
    assert cid in PILOT+DEVELOPMENT,'Outside authorized 26'
    if cid in PILOT:return
    p=H/'PILOT_GATE.json';l=H/'PILOT_GATE.lock.json'
    assert p.is_file() and l.is_file(),'Development24 not authorized before locked pilot gate'
    d=read(p);assert sha(p)==read(l)['sha256'],'Gate changed'
    assert d['freeze_sha256']==sha(H/'FREEZE.json') and d['status']=='PASS','Pilot did not pass'
    assert set(d['conditions'])=={'engineering','coverage','reliability','targeted_process'}
    assert all(x['status']=='PASS' and isinstance(x['evidence'],list) and x['evidence'] for x in d['conditions'].values()),'Incomplete gate evidence'
    for condition in d['conditions'].values():
        for ev in condition['evidence']:
            assert isinstance(ev,dict) and ev.get('path') in d['bindings'] and ev.get('locator'),'Unbound gate evidence'
    required={str((H/'ANONYMOUS_COMPLETE_pilot.json').relative_to(ROOT))}
    for c in PILOT:
        required|={str((H/'generation_index'/f'{c}.json').relative_to(ROOT)),
                   str((H/'scores'/f'{c}.json').relative_to(ROOT)),
                   str((H/'scores'/f'{c}.lock.json').relative_to(ROOT)),
                   str((H/'private'/f'{c}_mapping.json').relative_to(ROOT))}
    assert required<=set(d['bindings']),'Missing pilot provenance'
    for f,h in d['bindings'].items():
        assert not pathlib.Path(f).is_absolute() and (ROOT/f).resolve().is_relative_to(ROOT.resolve()),'Gate source outside project'
        assert sha(ROOT/f)==h,'Pilot gate source changed'
    from run_v2 import verify_lock,verify_generation_binding,RUN
    from score_v2 import validate,verify_mapping
    entries={e['case_id']:e for e in read(H/'DEVELOPMENT_MANIFEST.json')['cases']}
    done=read(H/'ANONYMOUS_COMPLETE_pilot.json')['locks'];assert set(done)==set(PILOT)
    for c in PILOT:
        assert sha(H/'scores'/f'{c}.lock.json')==done[c]
        target=H/'scores'/f'{c}.json';sl=read(target.with_suffix('.lock.json'))
        assert sha(target)==sl['sha256'],'Pilot score changed'
        out=RUN/'score'/c/'attempt_01'
        assert verify_lock(out)['status']=='COMPLETE' and sha(out/'RESULT_LOCK.json')==sl['source_lock_sha256'],'Incomplete score source'
        assert sha(out/'RAW_REVIEW.md')==sl['raw_sha256'],'Pilot raw review changed'
        claim=read(out/'CLAIM.json');assert claim['case_id']==c and claim['freeze_sha256']==sha(H/'FREEZE.json')
        assert claim['input_hashes']==read(H/'hashes'/f'{c}.json'),'Score input mismatch'
        score=read(target);assert not score['protocol_issues'],'Unresolved scoring protocol'
        ref=read(H/'inputs'/c/'REFERENCE.json');validate(score,c,ref)
        for rel,h in claim['input_hashes'].items():assert sha(H/'inputs'/c/rel)==h,'Pilot review material changed'
        mapping=verify_mapping(c)['labels'];old=next(l for l,n in mapping.items() if n=='old_active');new=next(l for l,n in mapping.items() if n=='new_active')
        for dimension in ['MAIN','LOCAL']:
            ids={e['event_id'] for e in ref['events'] if e['dimension']==dimension and e['assessability']=='CONFIRMED'}
            full=lambda label:sum(r['label']==label and r['event_id'] in ids and r['status']=='FULL' for r in score['scores'])
            assert full(new)>=full(old),'Pilot coverage regression'
        idx=read(H/'generation_index'/f'{c}.json');gp=ROOT/idx['path']
        assert gp.resolve().is_relative_to((RUN/'generation'/c).resolve()),'Generation outside case'
        assert sha(gp/'RESULT_LOCK.json')==idx['lock_sha256'] and verify_lock(gp)['status']=='COMPLETE','Incomplete pilot generation'
        verify_generation_binding(entries[c],gp)
