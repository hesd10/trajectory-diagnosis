"""Read-only extraction from locked historical evidence; never imports a model runner."""
import base64,csv,hashlib,json,pathlib,collections
ROOT=pathlib.Path(__file__).resolve().parents[2]
OUT=ROOT/'Reports/RoboCasa_Process_Baseline_20261029'
IDS=['E01','E02','E03','E04','E14','E15','E16','E17','E18','E19']
def read(p): return json.loads(pathlib.Path(p).read_text(encoding='utf-8-sig'))
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def dump(p,d):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def csvwrite(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def clean(d,removed,path=''):
 # Global benchmark labels are excluded; online task_progress remains reported feedback.
 if isinstance(d,dict):
  out={}
  for k,v in d.items():
   if k in {'success','reward','outcome','accepted','human_accepted','Gold_evaluation_started','origin'}:
    removed.append(path+'/'+k);continue
   if k in {'path','artifact_path'}:out[k]='[historical path omitted]';continue
   out[k]=clean(v,removed,path+'/'+k)
  return out
 if isinstance(d,list):return [clean(v,removed,path+f'/{i}') for i,v in enumerate(d)]
 return d
def main():
 manifest=read(ROOT/'Engineering/P1P2_Bridge_20261022/BRIDGE_MANIFEST.json')
 goldroot=ROOT/'PrivateEvaluation/S1E_Gold_v2_Frozen_20261021'
 gold={x['candidate_id']:x for x in read(goldroot/'S1E_GOLD_V2_MANIFEST.json')['cases']}
 rows=[];checks=[];sources={};human=[]
 for cid in IDS:
  item=next(x for x in manifest['cases'] if x['case']['candidate_id']==cid); c=item['case'];g=gold[cid]
  assert all(c[k]==g[k] for k in ['case_key','origin','video_sha256','identity','cohort'])
  a=ROOT/item['A_path'];b=ROOT/'p1/runs/p1p2-bridge-20261022'/cid/'attempt-001'
  status=read(b/'execution_status.json');assert status['status']=='COMPLETED'
  assert [x['stage'] for x in status['stages']]==['L2','L3','L4']
  assert all(x['status']=='completed' for x in status['stages'])
  assert sha(goldroot/g['snapshot_path'])==g['snapshot_sha256']
  records={};omissions=[];num_checked=0
  for hist in [a,b]:
   lock=read(hist/'RESULT_LOCK.json');sources[str((hist/'RESULT_LOCK.json').relative_to(ROOT))]=sha(hist/'RESULT_LOCK.json')
   # Check exactly reused outputs, transport responses, inputs and their paired requests.
   paths=[hist/'stage_outputs.json',hist/'execution_status.json',*sorted((hist/'tool_evidence').glob('*.json'))]
   for p in paths:
    rel=p.relative_to(hist).as_posix();assert sha(p)==lock['files'][rel],str(p);num_checked+=1
   for req in sorted((hist/'tool_evidence').glob('*_request.json')):
    q=read(req)['arguments']
    if q.get('action')!='evidence':continue
    operation=q['parameters'].get('operation');rp=req.with_name(req.name.replace('_request','_response'));resp=read(rp)
    if not resp.get('success'):continue
    blocks=resp['contentItems']
    if not blocks or blocks[0]['type']!='inputText':continue
    try:meta=json.loads(blocks[0]['text'])
    except (ValueError,TypeError):continue
    evs=meta.get('evidence',[])
    if len(evs)!=len(blocks)-1:
     omissions.append({'response':str(rp.relative_to(ROOT)),'reason':'wire format not one payload per evidence','evidence_count':len(evs),'blocks':len(blocks)});continue
    for e,block in zip(evs,blocks[1:]):
     assert e['case_key']==c['case_key']
     if block['type']=='inputImage':
      data=base64.b64decode(block['imageUrl'].split(',',1)[1]);payload=None
     elif block['type']=='inputText':
      data=block['text'].encode('utf-8');payload=json.loads(block['text'])
     else:raise ValueError(block['type'])
     assert hashlib.sha256(data).hexdigest()==e['payload_sha256'],str(rp)
     if e['evidence_id'] in records:continue
     if e['kind']=='state_success':
      omissions.append({'evidence_id':e['evidence_id'],'reason':'benchmark global label excluded'});continue
     removed=[]
     if isinstance(payload,dict) and 'text_results' in payload and any(isinstance(x,dict) and 'content' in x for x in payload['text_results']):
      omissions.append({'evidence_id':e['evidence_id'],'reason':'historical memory contents excluded; tool call retained'});continue
     record={'id':f'R{len(records)+1:04d}','historical_evidence_id':e['evidence_id'],'kind':e['kind'],'visibility':e['visibility'],'locator':e['locator'],'original_payload_sha256':e['payload_sha256'],'source_sha256':e['source_sha256'],'source_name':e['source_name'],'response_source':str(rp.relative_to(ROOT)),'response_sha256':sha(rp),'excluded_fields':removed}
     if payload is None:
      dest=OUT/'inputs'/cid/'images'/(e['payload_sha256']+'.png');dest.parent.mkdir(parents=True,exist_ok=True)
      if dest.exists():assert sha(dest)==e['payload_sha256']
      else:dest.write_bytes(data)
      record['image']=dest.relative_to(OUT/'inputs'/cid).as_posix()
     else:record['payload']=clean(payload,removed)
     records[e['evidence_id']]=record
  # All fixed evidence, sorted only within its native time domain; no invented cross-clock map.
  data=list(records.values()); images=[x for x in data if 'image' in x]
  bundle={'case_id':cid,'task_language':c['task_language'],'time_mapping':'Video PTS, tool_step, stream_line/wall-clock are distinct; exact video/trace mapping UNKNOWN. Offline video is not planner-visible history.','modalities_missing':['continuous depth','audio','force/contact measurements','precise 3D scene graph','original fixed full subgoal plan'], 'records':data}
  dump(OUT/'inputs'/cid/'bundle.json',bundle)
  dump(OUT/'preparation'/f'{cid}_extraction.json',{'omissions':omissions,'checked_files':num_checked,'images':len(images),'records':len(data),'bundle_sha256':sha(OUT/'inputs'/cid/'bundle.json')})
  human.append({'case_id':cid,'source':g['snapshot_path'],'source_sha256':g['snapshot_sha256'],'annotation':read(goldroot/g['snapshot_path'])})
  completed='failure' if not g['environment_outcome']['success'] else 'success'
  rows.append({'case_id':cid,'execution_id':c['case_key'],'identity':c['identity'],'cohort':c['cohort'],'task':c['task'],'seed':c['seed'],'development_group':c['development_group'],'source_origin':c['origin'],'video_sha256':c['video_sha256'],'stages':'L1|L2|L3|L4','historical_mode':'original' if cid in IDS[:4] else 'light-handoff-v1','model':status['model'],'effort':status['effort'],'hosted_revision':'UNKNOWN','gold_overlap':'EXACT_EXECUTION_AND_VIDEO_HASH','gold_path':str((goldroot/g['snapshot_path']).relative_to(ROOT)),'gold_sha256':g['snapshot_sha256'],'human_events':g['event_count'],'historical_outcome':completed,'applicability':'INCLUDED_FAILURE' if completed=='failure' else 'EXCLUDED_SUCCESS_REFLECT_FAILURE_DOMAIN','A_path':item['A_path'],'bridge_path':str(b.relative_to(ROOT)),'input_path':str((OUT/'inputs'/cid/'bundle.json').relative_to(ROOT)),'input_sha256':sha(OUT/'inputs'/cid/'bundle.json'),'records':len(data),'image_blocks':len(images),'historical_L2_L4_total_tokens':sum(u['total']['totalTokens'] for u in status['usage'].values()),'historical_L2_L4_elapsed_s':status['elapsed_s'],'baseline_status':'NOT_STARTED','missing':'audio;continuous depth;contact force;exact video-trace alignment;fixed original subgoal plan'})
  checks.append({'case_id':cid,'exact_identity':True,'locked_reused_files_verified':num_checked,'images':len(images),'record_kinds':dict(collections.Counter(x['kind'] for x in data)),'omissions':len(omissions)})
 csvwrite(OUT/'CASE_MANIFEST.csv',rows)
 dump(OUT/'preparation'/'IDENTITY_AND_EXTRACTION_CHECK.json',checks)
 dump(OUT/'preparation'/'HISTORICAL_LOCK_HASHES.json',sources)
 private=ROOT/'PrivateEvaluation/RoboCasa_Process_Baseline_20261029';dump(private/'HUMAN_SOURCE.json',human)
 print(json.dumps({'cases':len(rows),'exact_gold_overlap':len(rows),'human_events':sum(x['human_events'] for x in rows),'included':[x['case_id'] for x in rows if x['applicability']=='INCLUDED_FAILURE'],'images':[(x['case_id'],x['image_blocks']) for x in rows]},indent=2))
if __name__=='__main__':main()
