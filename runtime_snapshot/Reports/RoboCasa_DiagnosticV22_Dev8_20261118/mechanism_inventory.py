"""Read-only whole-library index; excerpts are candidates, not semantic findings."""
import pathlib,sys,json,csv,hashlib
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1]
P=ROOT/'Reports/RoboCasa_DiagnosticV21_Development_20261117'
sys.path.insert(0,str(P));sys.dont_write_bytecode=True
from setup_v2 import binding
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=H/'analysis';out.mkdir(parents=True,exist_ok=True)
 assert not (out/'LIBRARY_INDEX.json').exists()
 rows=read(ROOT/'Reports/RoboCasa_AllFailures_20261110/FULL_MANIFEST.json')['cases'];index=[];candidates=[]
 for row in rows:
  c=row['case_id'];s=binding(c);r=read(ROOT/s['reference']);d=read(ROOT/s['score']);m=read(ROOT/s['mapping'])['labels']
  by={ (m[x['label']],x['event_id']):x for x in d['scores'] }
  entry={'case_id':c,'execution_id':row['execution_id'],'task':row['task'],'split':row['split'],'source':s,
    'score_sha256':sha(ROOT/s['score']),'reference_sha256':sha(ROOT/s['reference']),
    'events':len(r['events']),'stage_files':{},'errors':d['critical_errors']}
  for method in ['fixed','active']:
   path=ROOT/s['methods'][method]['path']
   entry['stage_files'][method]={n: {'path':str((path/n).relative_to(ROOT)),'sha256':sha(path/n)} for n in ['PRE_L4.json','POST_L4.json','QUESTION_LEDGER.json','INPUT_RECEIPT.json'] if (path/n).exists()}
  for e in r['events']:
   a=by.get(('active_post',e['event_id']),{});b=by.get(('direct',e['event_id']),{})
   if a.get('status') not in ['FULL','UNRESOLVED'] or any(x.get('related_event_ids') and e['event_id'] in x['related_event_ids'] for x in d['critical_errors']):
    candidates.append({'case_id':c,'task':row['task'],'event':e,'active':a,'direct':b,'provisional_candidate_only':True})
  index.append(entry)
 (out/'LIBRARY_INDEX.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf-8')
 (out/'CANDIDATE_INDEX.json').write_text(json.dumps(candidates,ensure_ascii=False,indent=2),encoding='utf-8')
 selected=['Q62','Q131','Q135','Q94','Q07','Q97','Q28','Q123','Q95','Q105','Q157','Q159']
 v21={e['case_id']:e for e in read(P/'DEVELOPMENT_MANIFEST.json')['cases']}
 for c in selected:
  en=next(x for x in index if x['case_id']==c);dest=out/c;dest.mkdir()
  src=ROOT/read(P/'generation_index'/f'{c}.json')['path'] if c in v21 else ROOT/en['source']['methods']['active']['path']
  post=read(src/'POST_L4.json');parts=[]
  for st,v in post['stages'].items():
   parts.append('## '+st+'\n'+json.dumps(v,ensure_ascii=False,indent=2))
  (dest/'STAGES.txt').write_text('\n\n'.join(parts),encoding='utf-8')
  (dest/'SOURCE.json').write_text(json.dumps({'path':str(src.relative_to(ROOT)),'post_sha256':sha(src/'POST_L4.json'),'version':'V2.1' if c in v21 else 'V1','identity':{k:en[k] for k in ['case_id','task','execution_id']},'original_reference':en['source']['reference']},indent=2),encoding='utf-8')
 print(json.dumps({'indexed':len(index),'distinct_tasks':len({x['task'] for x in index}),'candidate_rows':len(candidates),'targeted_read_candidates':selected}))
if __name__=='__main__':main()
