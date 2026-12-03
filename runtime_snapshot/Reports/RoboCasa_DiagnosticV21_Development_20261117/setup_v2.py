"""Offline source binding and reproducible metadata-only future selection."""
import json,pathlib,sys,hashlib,random,collections,math
sys.dont_write_bytecode=True
B=pathlib.Path(__file__).resolve().parent;ROOT=B.parents[1]
OLD=ROOT/'Reports/RoboCasa_AllFailures_20261110';KEY=ROOT/'Reports/RoboCasa_KeyProcess_AllFailures_20261110'
from settings import CASES
sys.path.insert(0,str(OLD));from common import read,put,write,sha,now

def owner(cid):
    n=int(cid[1:]);return ROOT/'Reports'/('RoboCasa_Quant24_20261031' if n<=24 else 'RoboCasa_Q25_Q48_20261104' if n<=48 else 'RoboCasa_AllFailures_20261110')

def binding(cid):
    if int(cid[1:])<=48:return read(OLD/'REUSE_48.json')[cid]
    methods={}
    for kind in ['direct','reflect','fixed','active']:
        idx=OLD/'stage_index'/f'{cid}_{kind}.json'
        p=ROOT/read(idx)['attempt_path'] if idx.exists() else ROOT/f'p1/runs/robocasa-allfailures-20261110/{kind}/{cid}/attempt_01'
        assert read(p/'RESULT_LOCK.json')['status']=='COMPLETE'
        methods[kind]={'path':str(p.relative_to(ROOT)),'lock_sha256':sha(p/'RESULT_LOCK.json')}
    return {'methods':methods,**{k:str((KEY/folder/f'{cid}{suffix}').relative_to(ROOT)) for k,folder,suffix in [('reference','references','.json'),('score','scores','.json'),('mapping','private','_mapping.json')]}}

def prepare():
    from settings import PILOT,DEVELOPMENT,cohort
    assert not (B/'FREEZE.json').exists(),'Already frozen'
    parent=ROOT/'Reports/RoboCasa_DiagnosticV2_Dev8_20261117'
    selection=read(parent/'FUTURE24_SELECTION.json')
    assert [r['case_id'] for r in selection['selected']]==DEVELOPMENT
    allrows={r['case_id']:r for r in read(OLD/'FULL_MANIFEST.json')['cases']};entries=[]
    for cid in CASES:
        row=next(r for r in read(owner(cid)/'SELECTION.json')['cases'] if r['case_id']==cid)
        assert row['execution_id']==allrows[cid]['execution_id']
        src=binding(cid);base=owner(cid)/'base_inputs'/cid;bl=read(base/'INPUT_LOCK.json')
        assert bl['execution_id']==row['execution_id']
        for f,h in bl['files'].items():assert sha(base/f)==h
        for item in src['methods'].values():
            p=ROOT/item['path'];assert sha(p/'RESULT_LOCK.json')==item['lock_sha256']
            record=read(p/'RESULT_LOCK.json');assert record['status']=='COMPLETE'
            for f,h in record['files'].items():assert sha(p/f)==h,str(p/f)
        comp=src['methods']['active']
        if cid in PILOT:
            idx=read(parent/'generation_index'/f'{cid}.json');comp={'path':idx['path'],'lock_sha256':idx['lock_sha256']}
            p=ROOT/comp['path'];assert sha(p/'RESULT_LOCK.json')==comp['lock_sha256']
            assert read(p/'CLAIM.json')['execution_id']==row['execution_id']
            for f,h in read(p/'RESULT_LOCK.json')['files'].items():assert sha(p/f)==h
        ce=row['entry']['case']['catalog_entry'];assert ce['case_key']==row['execution_id']
        video=next(f for f in ce['files'] if f['name']=='episode.mp4');vp=ROOT/video['relative_path']
        assert sha(vp)==row['catalog']['video_sha256']==allrows[cid]['video_sha256']
        rp=ROOT/src['reference'];assert sha(rp)==read(rp.with_suffix('.lock.json'))['sha256']
        paths=[base/'INPUT_LOCK.json',base/'bundle.json',rp,ROOT/src['score'],ROOT/src['mapping'],owner(cid)/'catalog.json',ROOT/comp['path']/'RESULT_LOCK.json']
        entries.append({'case_id':cid,'cohort':cohort(cid),'identity':allrows[cid],'row':row,
                        'generation_owner':str(owner(cid).relative_to(ROOT)),'sources':src,
                        'comparison_active':comp,'comparison_role':'V2' if cid in PILOT else 'V1',
                        'source_hashes':{str(p.relative_to(ROOT)):sha(p) for p in paths},
                        'video':{'source':str(vp),'sha256':video['sha256']}})
    put(B/'DEVELOPMENT_MANIFEST.json',{'ordered_cases':CASES,'cases':entries,
        'selection_source':str((parent/'FUTURE24_SELECTION.json').relative_to(ROOT)),
        'selection_sha256':sha(parent/'FUTURE24_SELECTION.json'),'groups':selection['groups'],
        'scope':'2 pilot plus conditional fixed24 development; no independent test dispatch'})
    print('BOUND',len(entries),'executions; pilot compares V2, development24 compares V1',flush=True)

if __name__=='__main__':prepare()

