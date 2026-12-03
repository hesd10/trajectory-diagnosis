"""Deterministic raw evidence only; never reads workflow diagnosis/ledger/output."""
import sys,base64
from common import *
from pilot import session_for
def prepare(row):
 cid=row['case_id'];out=B/'base_inputs'/cid
 if out.exists():raise RuntimeError('Input directory already exists; verify and reuse, do not overwrite')
 out.mkdir(parents=True);journal=RUNROOT/'evidence_preparation'/cid;journal.mkdir(parents=True)
 s=session_for(row['entry']['case'],journal);a=s.adapter;records=[];seen=set()
 def add(pairs):
  for block,ref in pairs:
   if ref['evidence_id'] in seen:continue
   seen.add(ref['evidence_id'])
   r={'id':f'R{len(records)+1:04d}','historical_evidence_id':ref['evidence_id'],'kind':ref['kind'],'visibility':ref['visibility'],'locator':ref['locator'],'original_payload_sha256':ref['payload_sha256'],'source_sha256':ref['source_sha256'],'source_name':ref['source_name'],'excluded_fields':[]}
   if block['type']=='image':
    data=base64.b64decode(block['data'],validate=True);p=out/'images'/f"{ref['payload_sha256']}.png";p.parent.mkdir(exist_ok=True)
    if not p.exists():p.write_bytes(data)
    assert sha(p)==ref['payload_sha256'];r['image']=p.relative_to(out).as_posix()
   else:r['payload']=json.loads(block['text'])
   records.append(r)
 add(a.task());add(a.video_info());add(a.joins())
 # A fixed grid spans the entire original video, independent of either diagnosis.
 for k in range(3):
  n=a.case['frame_count'];indices=[round(i*(n-1)/95) for i in range(k*32,(k+1)*32)]
  # One frame at exact grid index; adapter records actual PTS.
  for i in indices:add(a.video_frames(i/a.case['fps'],i/a.case['fps'],1))
 for step in sorted(a.state_map):
  for section in ['robot','tool_feedback','task_progress','success']:add(a.state(step,section))
  for camera in ['agentview','wrist','navview']:
   if any(camera in j['images'] for j in a.joined.get(step,[])):add(a.state_image(step,camera))
 for section,rows in [('tools',a.calls),('robot_messages',a.messages)]:
  for i in range(0,len(rows),50):add(a.trace(i,min(50,len(rows)-i),section))
 put(out/'bundle.json',{'case_id':cid,'task_language':a.task_language,'time_mapping':'Video PTS, tool_step, stream_line/wall-clock are separate; exact mapping UNKNOWN. Offline states are not necessarily Planner-visible.','modalities_missing':['continuous depth','audio','contact force','precise 3D scene graph','original fixed complete subgoal plan'],'records':records})
 put(out/'INPUT_LOCK.json',{'case':cid,'execution_id':row['execution_id'],'selection_sha256':sha(B/'SELECTION.json'),'workflow_outputs_read':False,'video_selection':'96 uniform original frame indexes across full extent; all historically delivered step cameras','success_fields':'retained with original kind/visibility; not inferred physical fact','records':len(records),'images':sum('image'in r for r in records),'files':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.suffix!='.mp4'}})
 print(json.dumps({'case':cid,'records':len(records),'images':sum('image'in r for r in records)}),flush=True)
if __name__=='__main__':
 for row in selected():prepare(row)
