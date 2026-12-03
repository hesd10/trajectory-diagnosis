"""Six anonymous full reports; frozen reference and judgment semantics reused."""
import pathlib,sys,json,random,shutil,hashlib,time,copy
sys.dont_write_bytecode=True
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1];O=ROOT/'Reports/RoboCasa_AllFailures_20261110'
sys.path.insert(0,str(O))
from common import read,put,write,sha,now,lock,verify_lock,module
import materials,review
from evaluate import LoopCheckedEvidence
import baseline_contract
from run_v2 import CASES,RUN,frozen,generation_path,verify_generation_binding
from settings import cohort,members

def js(x):return json.dumps(x,ensure_ascii=False,indent=2)

def clean(s):
    # Exact identifying markers only. Ordinary English "reflect" is untouched.
    s,red=materials.neutralize(s)
    for marker in ['DiagnosticV22','diagnostic-v22','V2.2 contract','DiagnosticV21','DiagnosticV2','diagnostic-v21','diagnostic-v2','V2.1 contract','V2 contract','V2Session','active_post','fixed_post','fixed_pre','active_pre']:
        if marker in s:
            token=f'[identifier {len(red)+1} hidden]';red.append({'old':marker,'new':token});s=s.replace(marker,token)
    return s,red

def verify_mapping(cid):
    p=H/'private'/f'{cid}_mapping.json';l=read(p.with_suffix('.lock.json'));d=read(p)
    assert l['case_id']==cid and l['freeze_sha256']==sha(H/'FREEZE.json')
    assert l['sha256']==sha(p) and l['input_hashes_sha256']==sha(H/'hashes'/f'{cid}.json'),'Anonymous mapping/input binding mismatch'
    assert set(d['labels'])=={'R01','R02','R03','R04','R05','R06'} and set(d['labels'].values())=={'direct','reflect','v21_fixed','old_active','new_fixed','new_active'}
    return d

def prepare(entry):
    cid=entry['case_id'];dest=H/'inputs'/cid
    from gate_v22 import assert_authorized
    assert_authorized(cid)
    group=cohort(cid); required=members(group)
    marker=H/('GENERATION_COMPLETE_'+group+'.json')
    assert marker.exists(),'Entire cohort must lock before review'
    completion=read(marker)['locks'];assert set(completion)=={c+'_'+m for c in required for m in ['fixed']}
    entries={e['case_id']:e for e in read(H/'DEVELOPMENT_MANIFEST.json')['cases']}
    for key,h in completion.items():
        c,mode=key.rsplit('_',1)
        assert sha(generation_path(c,mode)/'RESULT_LOCK.json')==h and verify_lock(generation_path(c,mode))['status']=='COMPLETE'
        verify_generation_binding(entries[c],generation_path(c,mode),mode)
    if dest.exists():
        h=read(H/'hashes'/f'{cid}.json');assert {p.relative_to(dest).as_posix():sha(p) for p in dest.rglob('*') if p.is_file()}==h
        verify_mapping(cid)
        return dest,h
    src=ROOT/entry['sources']['score'];old_input=src.parent.parent/'inputs/score'/cid
    assert old_input.exists();dest.mkdir(parents=True)
    for name in ['TASK.json','evidence_records.json']:shutil.copy2(old_input/name,dest/name)
    shutil.copytree(old_input/'images',dest/'images')
    parts={};provenance={}
    p=ROOT/entry['sources']['methods']['direct']['path'];assert verify_lock(p)['status']=='COMPLETE';parts['direct']=(p/'REPORT.md').read_text(encoding='utf-8');provenance['direct']=[p/'REPORT.md']
    p=ROOT/entry['sources']['methods']['reflect']['path'];assert verify_lock(p)['status']=='COMPLETE';files=sorted(p.glob('call_*/RAW.txt'));chunks=[f.read_text(encoding='utf-8') for f in files]
    d=read(p/'DIAGNOSIS.json');parsed=[baseline_contract.parse(s) for s in chunks]
    assert parsed[0]==d['hierarchy'] and parsed[1:-1]==d['verification'] and parsed[-1]==d['explanation']
    parts['reflect']='\n\n'.join(f'## Original stage {i+1}\n{s}' for i,s in enumerate(chunks));provenance['reflect']=files
    for name,p in [('old_active',ROOT/entry['comparison_active']['path']),('v21_fixed',generation_path(cid,'fixed')),('new_fixed',ROOT/entry['v22_paths']['fixed']['path']),('new_active',ROOT/entry['v22_paths']['active']['path'])]:
        assert verify_lock(p)['status']=='COMPLETE'
        if name=='v21_fixed':verify_generation_binding(entry,p,'fixed')
        pre=read(p/'PRE_L4.json');post=read(p/'POST_L4.json');assert all(pre['stages'][s]==post['stages'][s] for s in ['L1','L2','L3'])
        parts[name]=js(pre['stages'])+'\n\n'+js({'L4':post['stages']['L4']})+'\n\n'+'\n\n'.join('## Original stage '+s+' response\n'+(p/(s+'_RAW.md')).read_text(encoding='utf-8') for s in ['L1','L2','L3','L4'])
        provenance[name]=[p/'PRE_L4.json',p/'POST_L4.json']+[p/(s+'_RAW.md') for s in ['L1','L2','L3','L4']]
    records=read(dest/'evidence_records.json');known={r['id']:r for r in records}
    # Union of all staged reports' actually delivered original evidence, not just
    # the new active path. V2.1 citations must remain independently resolvable.
    for source in [ROOT/entry['comparison_active']['path'],generation_path(cid,'fixed'),ROOT/entry['v22_paths']['fixed']['path'],ROOT/entry['v22_paths']['active']['path']]:
        post=read(source/'POST_L4.json')
        for eid,e in post['delivered_evidence'].items():
            assert e['case_key']==entry['row']['execution_id'],'Supplement execution mismatch'
            if eid in known:
                assert known[eid]['kind']==e['kind'] and known[eid]['locator']==e['locator'],'Conflicting same-ID evidence locator'
                old=known[eid]
                expected=sha(dest/old['image']) if old.get('image') else old.get('original_payload_sha256',old.get('evidence_payload_sha256'))
                if expected is not None:assert expected==e['payload_sha256'],'Conflicting same-ID evidence bytes'
                continue
            r={'id':eid,'kind':e['kind'],'visibility':e['visibility'],'locator':e['locator'],'evidence_payload_sha256':e['payload_sha256']}
            p=source/'journal/delivered_images'/(e['payload_sha256']+'.png')
            if p.exists():
                assert sha(p)==e['payload_sha256'];r['image']='images/'+p.name
                if not (dest/r['image']).exists():shutil.copy2(p,dest/r['image'])
            else:r['payload_note']='Native locator in original records; delivery metadata alone does not prove a physical fact.'
            records.append(r);known[eid]=r
    # These are new unsealed inputs, not historical evidence modifications.
    (dest/'evidence_records.json').write_text(js(records),encoding='utf-8')
    rp=ROOT/entry['sources']['reference'];assert sha(rp)==entry['source_hashes'][str(rp.relative_to(ROOT))]
    put(dest/'REFERENCE.json',read(rp))
    if cid=='Q135':
        policy=read(H/'KNOWN_REFERENCE_DISPOSITION.json')
        put(dest/'REFERENCE_DISPOSITION.json',{k:policy[k] for k in ['case_id','event_id','dimension','status','all_labels','instruction']})
    rng=random.Random(2026111806+int(cid[1:]));names=list(parts);rng.shuffle(names)
    labels={f'R{i+1:02d}':n for i,n in enumerate(names)};rng.shuffle(names)
    fm={n:f'D{rng.randrange(100000,999999)}.txt' for n in names};assert len(set(fm.values()))==6
    redactions={};reconstruction={}
    for n in names:
        s,red=clean(parts[n]);assert materials.restore(s,red)==parts[n];write(dest/fm[n],s)
        redactions[n]=red;reconstruction[n]={'original_text_sha256':hashlib.sha256(parts[n].encode()).hexdigest(),'neutral_sha256':sha(dest/fm[n]),'sources':{str(p.relative_to(ROOT)):sha(p) for p in provenance[n]}}
    ranges={l:{'ordered_sources':[fm[n]],'effective_rule':'All original stages retained in order. Explicitly linked later corrections supersede earlier assertions; generic caution does not. Evaluate final retained content.'} for l,n in labels.items()}
    put(dest/'OUTPUT_RANGES.json',ranges)
    put(H/'private'/f'{cid}_mapping.json',{'labels':labels,'files':fm,'redactions':redactions,'reconstruction':reconstruction})
    order=list(labels);rng.shuffle(order)
    write(dest/'README.md','# Six anonymous effective diagnostic records\nRead the supplied full text once. Reading order: '+', '.join(order)+'. Original evidence is available on demand. No method mapping or historical score is available.\n')
    write(dest/'INITIAL.txt',js(read(dest/'TASK.json'))+'\nLOCKED REFERENCE\n'+js(read(rp))+'\nPREDECLARED REFERENCE DISPOSITION\n'+js(read(dest/'REFERENCE_DISPOSITION.json') if (dest/'REFERENCE_DISPOSITION.json').exists() else [])+'\nOUTPUT_RANGES\n'+js(ranges)+'\n\n'+'\n\n'.join('SOURCE '+fm[n]+'\n'+(dest/fm[n]).read_text(encoding='utf-8') for n in names))
    h={p.relative_to(dest).as_posix():sha(p) for p in dest.rglob('*') if p.is_file()};put(H/'hashes'/f'{cid}.json',h)
    mp=H/'private'/f'{cid}_mapping.json'
    put(mp.with_suffix('.lock.json'),{'case_id':cid,'sha256':sha(mp),'input_hashes_sha256':sha(H/'hashes'/f'{cid}.json'),'freeze_sha256':sha(H/'FREEZE.json')})
    verify_mapping(cid)
    return dest,h

def validate(d,cid,ref):
    labels={f'R{i:02d}' for i in range(1,7)};ev={e['event_id']:e for e in ref['events']}
    assert d['case_id']==cid and d['status']=='PROVISIONAL_AI'
    actual=[(r['label'],r['event_id']) for r in d['scores']]
    assert len(actual)==len(set(actual)) and set(actual)=={(l,e) for l in labels for e in ev}
    for r in d['scores']:
        assert r['status'] in {'FULL','PARTIAL','MISSING','ERROR','UNRESOLVED'} and r['reason']
        assert isinstance(r['report_locations'],list) and isinstance(r['report_excerpt'],str) and isinstance(r['evidence'],list)
        assert (r['status']=='UNRESOLVED')==(ev[r['event_id']]['assessability']=='UNRESOLVED') or d['protocol_issues'] or (cid=='Q135' and r['event_id']=='K12' and r['status']=='UNRESOLVED')
        if r['status'] in {'FULL','PARTIAL','ERROR'}:assert r['report_locations'] and r['report_excerpt']
    if cid=='Q135':
        assert all(r['status']=='UNRESOLVED' for r in d['scores'] if r['event_id']=='K12'),'Predeclared common unresolved disposition not retained'
    errors=d['critical_errors'];assert len({e['error_id'] for e in errors})==len(errors)
    for e in errors:
        assert e['label'] in labels and e['kind'] in {'CONTRADICTED','UNSUPPORTED_DEFINITE','UNRESOLVED'}
        assert all(e[k] for k in ['assertion','report_locations','impact','evidence','reason']) and set(e['related_event_ids'])<=set(ev)
    assert len({json.dumps(r,sort_keys=True) for r in d['revisions']})==len(d['revisions']),'Duplicate revision record'
    for r in d['revisions']:
        assert r['before_label']==r['after_label'] and r['before_label'] in labels
        assert r['type'] in {'ERROR_CORRECTED','OMISSION_FILLED','NEW_ERROR','NO_MATERIAL_CHANGE','UNRESOLVED'}
        assert r['trigger'] in {'self_initiated','prescribed_verification','external_feedback','unknown'} and r['reason']
        assert all(isinstance(r[k],str) for k in ['earlier_statement_location','later_evidence','revision_location'])
        assert set(r['related_event_ids'])<=set(ev) and set(r['related_error_ids'])<={e['error_id'] for e in errors}
    assert all(d['content_checks'].get(k) is True for k in ['all_six_complete_outputs_read','auxiliary_only_omissions_not_penalized','same_components_for_all_labels'])
    assert d['viewed_evidence'] and isinstance(d['limitations'],list) and isinstance(d['protocol_issues'],list)

def score(entry):
    frozen();cid=entry['case_id'];dest,h=prepare(entry);out=RUN/'score'/cid/'attempt_01';target=H/'scores'/f'{cid}.json'
    if target.exists():
        l=read(target.with_suffix('.lock.json'));assert sha(target)==l['sha256'] and sha(out/'RESULT_LOCK.json')==l['source_lock_sha256']
        assert verify_lock(out)['status']=='COMPLETE' and sha(out/'RAW_REVIEW.md')==l['raw_sha256']
        assert read(out/'CLAIM.json')['freeze_sha256']==sha(H/'FREEZE.json') and read(out/'CLAIM.json')['input_hashes']==h
        verify_mapping(cid);validate(read(target),cid,read(dest/'REFERENCE.json'));return
    if not out.exists():
        out.mkdir(parents=True);put(out/'CLAIM.json',{'case_id':cid,'freeze_sha256':sha(H/'FREEZE.json'),'input_hashes':h,'utc':now()})
        prompt=(H/'SCORE_PROMPT.txt').read_text(encoding='utf-8');write(out/'PROMPT.txt',prompt)
        adapter=LoopCheckedEvidence(dest,out,entry['video'],h);client=None;ok=False;err=None
        print('DISPATCH_SCORE',cid,now(),flush=True)
        try:
            client=review.Reviewer.__new__(review.Reviewer);client.__init__(out,dest,adapter.handle)
            tid=client.new_thread(prompt);ok=client.run_review(tid)
        except Exception as e:err={'type':type(e).__name__,'message':str(e)}
        finally:
            if client:client.close()
            if (out/'RESULT_LOCK.json').exists():(out/'RESULT_LOCK.json').rename(out/'TRANSPORT_RESULT_LOCK.json')
            put(out/'EXECUTION.json',{'complete':ok,'error':err});lock(out,'COMPLETE' if ok else 'INCOMPLETE')
    assert verify_lock(out)['status']=='COMPLETE','Reconcile incomplete reviewer terminal before any retry'
    raw=(out/'RAW_REVIEW.md').read_text(encoding='utf-8')
    parser=module('v2_deterministic_json_parser',ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110/stage_runner.py')
    d=parser.parse(raw);validate(d,cid,read(dest/'REFERENCE.json'))
    put(target,d);put(target.with_suffix('.lock.json'),{'sha256':sha(target),'raw_sha256':sha(out/'RAW_REVIEW.md'),'source_lock_sha256':sha(out/'RESULT_LOCK.json'),'utc':now(),'semantic_status':'AI_REVIEW'})
    print('LOCKED_SCORE',cid,'protocol_issues',len(d['protocol_issues']),now(),flush=True)

def execute(group):
    failures=[]
    for entry in read(H/'DEVELOPMENT_MANIFEST.json')['cases']:
        if entry['case_id'] not in members(group):continue
        try:score(entry)
        except Exception as e:
            failures.append({'case':entry['case_id'],'error':str(e)});print('SCORE_STOP',entry['case_id'],str(e),flush=True)
            out=RUN/'score'/entry['case_id']/'attempt_01'
            outcome=read(out/'OUTCOME.json') if (out/'OUTCOME.json').exists() else {}
            detail=str(e)+json.dumps(outcome)
            if outcome.get('status')=='UNKNOWN_INFLIGHT' or any(s in detail for s in ['usageLimit','ISOLATION','login','401']):break
    if not failures:
        marker=H/('ANONYMOUS_COMPLETE_'+group+'.json')
        if not marker.exists():put(marker,{'utc':now(),'locks':{c:sha(H/'scores'/f'{c}.lock.json') for c in members(group)}})
    else:put(H/('SCORE_FAILURES_'+group+'_'+time.strftime('%Y%m%d_%H%M%S')+'.json'),failures)
    return failures
