"""Offline actual-material check; no Client initialization or model requests."""
import json,hashlib,base64,uuid,ast,shutil
from run_v2 import H,ROOT,O,pilot,read,put,sha,session_for,base_access

def main():
    result=[]
    for entry in read(H/'DEVELOPMENT_MANIFEST.json')['cases']:
        cid=entry['case_id'];pilot.B=ROOT/entry['generation_owner'];items=pilot.base_items(entry['row'])
        receipt={'base_input_lock':sha(pilot.B/'base_inputs'/cid/'INPUT_LOCK.json'),'image_blocks':sum(x['type']=='image' for x in items),'image_sha256':[hashlib.sha256(base64.b64decode(x['url'].split(',',1)[1])).hexdigest() for x in items if x['type']=='image'],'text_sha256':[hashlib.sha256(x['text'].encode()).hexdigest() for x in items if x['type']=='text']}
        old=read(ROOT/entry['sources']['methods']['active']['path']/'INPUT_RECEIPT.json');assert receipt==old
        out=ROOT/'p1/runs/robocasa-diagnosticv2-offline-fixtures'/('preflight_'+cid+'_'+uuid.uuid4().hex)
        s=session_for(entry,out);base_access(s,entry['row'])
        assert s.adapter.case['case_key']==entry['row']['execution_id']
        bundle=read(pilot.B/'base_inputs'/cid/'bundle.json');raw=next(r for r in bundle['records'] if r['kind']=='state_task_progress')
        q=s.question('Original feedback at this tool boundary?','Check raw record routing',1,[])
        ans=json.loads(s.call(q,'base_records',{'ids':[raw['id']]}));assert json.loads(ans['content'][0]['text'])['evidence'][0]['evidence_id']==raw['id']
        assert json.loads(ans['content'][1]['text'])==raw['payload']
        result.append({'case_id':cid,'execution_id':entry['row']['execution_id'],'initial_packet_equal':True,'image_blocks':receipt['image_blocks'],'raw_L1_reread_equal':True,'case_bound_adapter':True})
    for p in H.glob('*.py'):ast.parse(p.read_text(encoding='utf-8'),str(p))
    put(H/'engineering'/('PREFLIGHT_'+uuid.uuid4().hex[:8]+'.json'),{'model_calls':0,'cases':result,'remaining_disk_bytes':shutil.disk_usage(ROOT).free})
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
