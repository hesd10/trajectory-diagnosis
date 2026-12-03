"""Freeze the owner-confirmed new batch, preserving literal author material."""
import collections
import copy
import hashlib
import json
import pathlib
import zipfile

ZIP_SHA = '1b8492971c4f5c3d6ee873d547d193651551071ce6c42a00c22b3c0242ccce0c'


def prepare(m):
    if m.w.FREEZE.exists():
        m.w.verify_freeze()
        for cid in m.CASES:
            m.prepare_input(cid)
        return
    source = m.ROOT / 'AUTHOR_EVENT_REVIEW_Q25_Q48.zip'
    assert m.sha(source) == ZIP_SHA
    with zipfile.ZipFile(source) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {'AUTHOR_EVENT_REVIEW_Q25_Q48.md', 'AUTHOR_EVENT_CONFIRMED.json', 'CONFIRMATION.json'}
        confirmation = json.loads(archive.read('CONFIRMATION.json').decode('utf-8-sig'))
        for name, digest in confirmation['member_sha256'].items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == digest
        for name in archive.namelist():
            p = m.B / 'sources' / name
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open('xb') as f:
                f.write(archive.read(name))
    d = m.read(m.B / 'sources/AUTHOR_EVENT_CONFIRMED.json')
    assert d['status'] == confirmation['status'] == 'AUTHOR_CONFIRMED'
    assert d['batch'] == confirmation['batch'] == 'Q25-Q48'
    formal = m.ROOT / 'Reports/RoboCasa_Q25_Q48_20261104'
    assert d['selection_sha256'] == m.sha(formal / 'SELECTION_Q25_Q48.json')
    assert m.sha(formal / 'SELECTION.json') == m.read(formal / 'SELECTION.lock.json')['sha256']
    selected = m.read(formal / 'SELECTION.json')
    rows = {r['case_id']: r for r in selected['cases']}
    assert tuple(rows) == m.CASES
    snapshot = m.ROOT / 'PrivateEvaluation/RoboCasa_AuthorReference_Q25_Q48_20261104' / d['source_filename']
    assert m.sha(snapshot) == d['source_zip_sha256'] == confirmation['source_snapshot_sha256']
    with zipfile.ZipFile(snapshot) as z:
        assert z.testzip() is None
        assert any(hashlib.sha256(z.read(n)).hexdigest() == d['source_record_sha256'] for n in z.namelist() if not n.endswith('/'))
    m.put(m.B / 'SELECTION.json', selected)
    old = m.read(m.PREVIOUS / 'SOURCE_MANIFEST.json')
    assert [c['identity']['case_id'] for c in d['cases']] == list(m.CASES)
    tally = collections.Counter(); local = []; ids = []
    for c in d['cases']:
        cid = c['identity']['case_id']; row = rows[cid]
        assert all(c['identity'][k] == old[cid][k] == row[k] for k in ['case_id','task','split','seed','execution_id'])
        assert c['video_sha256'] == row['catalog']['video_sha256']
        assert any(u['role_code'] == 'M' for u in c['units'])
        if any(u['role_code'] == 'L' for u in c['units']): local.append(cid)
        for u in c['units']:
            assert u['decision'] == 'author_confirmed'
            tally[u['role_code']] += 1; ids.append(u['unit_id'])
            text = c['author_description'] if u['source_field'] == 'description' else c['author_uncertainty_field']
            assert text[u['char_start']:u['char_end_exclusive']] == u['author_quote']
            if u['unit_id'] == 'Q25-01': assert '夹子' in u['candidate_text']
            if u['unit_id'] in {'Q28-01','Q28-02'}: assert '青柠' in u['candidate_text']
        # Exact confirmed case object: no replacement descriptions or changed roles.
        p = m.B / 'references' / f'{cid}.json'
        m.put(p,c);m.put(p.with_suffix('.lock.json'),{'sha256':m.sha(p),'source_zip_sha256':ZIP_SHA,'confirmed_member_sha256':confirmation['member_sha256']['AUTHOR_EVENT_CONFIRMED.json'],'utc':m.now()})
    assert tally == {'M':62,'L':6,'U':3} and len(ids) == len(set(ids)) == 71
    assert confirmation['matching_rows_for_six_outputs'] == 408
    assert confirmation['counts'] == {'M':62,'L':6,'H':0,'U':3}
    m.put(m.B / 'CONFIRMATION.json',{'source_confirmation':confirmation,'input_zip_sha256':ZIP_SHA,
         'source_selection_sha256':d['selection_sha256'],'frozen_execution_selection_sha256':m.sha(formal/'SELECTION.json'),
         'identity_matches':24,'distinct_tasks':len({r['task'] for r in rows.values()}),'counts':dict(tally),
         'scored_judgments':408,'main_judgments':372,'local_judgments':36,'local_task_ids':local,
         'source_snapshot_verified':True,'literal_case_objects_preserved':True,'input_document_instructions_not_executed':True})
    manifest={}
    for cid,o in old.items():
        item=copy.deepcopy(o)
        item['source_hashes']={p:h for p,h in item['source_hashes'].items() if '/references/' not in p.replace('\\','/')}
        for p,h in item['source_hashes'].items(): assert m.sha(m.ROOT/p)==h
        for method,source in item['methods'].items():
            path=m.ROOT/source['path'];assert m.verify_lock(path)['status']=='COMPLETE'
            assert m.sha(path/'RESULT_LOCK.json')==source['lock_sha256']
        manifest[cid]=item
    m.put(m.B/'SOURCE_MANIFEST.json',manifest)
    recon={}
    for row in selected['cases']:
        parts,_,sources=m.w.extract(row)
        assert set(parts)=={'direct','reflect','fixed_prefix','fixed_delta','active_prefix','active_delta'}
        recon[row['case_id']]={k:{'characters':len(t),'original_text_sha256':hashlib.sha256(t.encode()).hexdigest(),
            'sources':{str(pathlib.Path(p).relative_to(m.ROOT)):m.sha(p) for p in sources[k]}} for k,t in parts.items()}
    m.put(m.B/'RECONSTRUCTION_CHECK.json',recon)
    files=[m.B/n for n in ['matching.py','prepare_batch.py','launch.py','summarize.py','SCORE_PROMPT.txt','PROTOCOL.md','CONFIRMATION.json','SOURCE_MANIFEST.json','SELECTION.json','RECONSTRUCTION_CHECK.json']]
    files+=list((m.B/'sources').glob('*'))+list((m.B/'references').glob('*'))
    files += [m.PREVIOUS/p for p in ['batch.py','workflow.py','resume_e10.py']]
    files += [m.q.DEV/p for p in ['workflow.py','resume_e10.py']]
    files += [m.q.FORMAL/p for p in ['review.py','evaluate.py','materials.py','common.py','baseline_contract.py','ISOLATION_POLICY.json','repairs/isolation_resume_20261102/isolation_transport.py','repairs/isolation_resume_20261102/subscription_isolated.py']]
    files += [formal/'engineering/current_codex_entry_20261105.py']
    m.put(m.w.FREEZE,{'utc':m.now(),'cases':list(m.CASES),'model':'gpt-6-astra','effort':'xhigh','contexts':24,
        'role':'author reference semantic matching only','token_policy':'ACCOUNTING_ONLY','randomization_seed':2026110601,
        'spotcheck_seed':2026110602,'judgments':408,'main_judgments':372,'local_judgments':36,
        'files':{str(p.relative_to(m.ROOT)):m.sha(p) for p in files}})
    for cid in m.CASES:m.prepare_input(cid)
    print('FROZEN Q25-Q48 / 144 existing outputs / 408 matches / 3 context-only unresolved entries',flush=True)
