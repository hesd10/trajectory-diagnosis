"""Small review archive of completed work, references large unchanged historical data."""
import pathlib,json,hashlib,zipfile
from run_v2 import H,ROOT,RUN,read,put,sha
def main():
    assert (H/'RESULTS.md').is_file() and (H/'PILOT_GATE.lock.json').is_file()
    gate=read(H/'PILOT_GATE.json');assert sha(H/'PILOT_GATE.json')==read(H/'PILOT_GATE.lock.json')['sha256']
    if gate['status']=='PASS':assert (H/'ANONYMOUS_COMPLETE_development24.json').exists(),'Do not package as final before fixed24 complete'
    files={}
    for p in H.iterdir():
        if p.is_file() and p.suffix in ['.py','.txt','.md','.json','.csv'] and p.name not in ['DELIVERY.json','PACKAGE_SHA256.json','PROGRESS.md']:files['review/'+p.name]=p
    for folder in ['scores','private','hashes','summary_pilot','summary_development24','engineering','design_addendum']:
        for p in (H/folder).rglob('*'):
            if p.is_file() and 'fixture' not in str(p.relative_to(H)) and '__pycache__' not in str(p):files['review/'+p.relative_to(H).as_posix()]=p
    for p in (H/'inputs').glob('*/*'):
        if p.is_file() and p.name!='INITIAL.txt':files['anonymous_inputs/'+p.relative_to(H/'inputs').as_posix()]=p
    allowed={'CLAIM.json','SESSION_IDENTITY.json','DRAFT.json','PRE_L4.json','POST_L4.json','FINAL_REPORT.md','QUESTION_LEDGER.json','PARTIAL_STAGES.json','INPUT_RECEIPT.json','MODEL_INSTRUCTIONS.md','USAGE.json','USAGE_EVENTS.jsonl','EXECUTION.json','OUTCOME.json','RESULT_LOCK.json','PROCESS.json','PROCESS_EXIT.json','RAW_REVIEW.md','PROMPT.txt','IMAGE_ACCESS.jsonl','TOOL_ACCESS.jsonl','RECOVERY.json'}
    source_index=[]
    for p in RUN.rglob('*'):
        if not p.is_file():continue
        rel=p.relative_to(RUN);parts=rel.parts
        if len(parts)<4:continue
        # All original response/stage evidence files stay in place; avoid initial base64 packet duplication.
        wanted=p.name in allowed or p.name.startswith(('L1_','L2_','L3_','L4_')) or ('tool_evidence' in parts and p.suffix in ['.png','.json']) or ('journal' in parts and p.suffix in ['.json','.jsonl','.png']) or ('delivered_images' in parts and p.suffix=='.png')
        if wanted:files['run/'+rel.as_posix()]=p
        source_index.append({'source_path':str(p.relative_to(ROOT)),'sha256':sha(p),'bytes':p.stat().st_size,'included':wanted})
    put(H/'RAW_SOURCE_INDEX.json',source_index);files['review/RAW_SOURCE_INDEX.json']=H/'RAW_SOURCE_INDEX.json'
    # Physical images may be persisted at several delivery boundaries. Archive bytes once,
    # preserving every original locator through an explicit alias table.
    aliases={};compact={}
    for name,p in files.items():
        member='evidence_images/'+sha(p)+'.png' if p.suffix.lower()=='.png' else name
        aliases[name]=member;compact[member]=p
    files=compact
    put(H/'PACKAGE_MEMBER_ALIASES.json',aliases);files['review/PACKAGE_MEMBER_ALIASES.json']=H/'PACKAGE_MEMBER_ALIASES.json'
    digest={name:{'sha256':sha(p),'bytes':p.stat().st_size,'source':str(p.relative_to(ROOT))} for name,p in files.items()}
    put(H/'PACKAGE_SHA256.json',digest)
    z=H/'ROBOCASA_V21_DEVELOPMENT_REVIEW.zip'
    with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as out:
        for name,p in sorted(files.items()):out.write(p,name)
        out.write(H/'PACKAGE_SHA256.json','PACKAGE_SHA256.json')
    with zipfile.ZipFile(z) as inp:
        assert inp.testzip() is None and len(inp.namelist())==len(files)+1
        for name,d in digest.items():assert hashlib.sha256(inp.read(name)).hexdigest()==d['sha256']
    put(H/'DELIVERY.json',{'path':str(z),'bytes':z.stat().st_size,'sha256':sha(z),'file_count':len(files)+1,'integrity_verified':True})
    print(json.dumps(read(H/'DELIVERY.json')))
if __name__=='__main__':main()
