"""Offline data identity, pixel-byte mapping, split checks and manifest validation."""
from pathlib import Path
import json,hashlib,collections,csv
from release_data import DataStore
ROOT=Path(__file__).resolve().parent
def main(packages=None):
 store=DataStore(ROOT,packages);manifest=store.rows
 if isinstance(manifest,dict):manifest=manifest['files']
 mapping={(r['group'],r['relative_path']):r for r in manifest};assert len(mapping)==len(manifest)
 rows=json.loads((ROOT/'data/formal/collection288.json').read_text(encoding='utf-8'));failures=[r for r in rows if not r['success']]
 assert len(rows)==288 and len(failures)==193 and len({r['execution_id'] for r in failures})==193
 videos=0;frames=0;images=0
 for row in failures:
  cid=row['case_id'];bundle=store.json('formal_inputs',f'base_inputs/{cid}/bundle.json');lock=store.json('formal_inputs',f'base_inputs/{cid}/INPUT_LOCK.json')
  assert lock['execution_id']==row['execution_id'] and bundle['case_id']==cid
  video=[r for r in manifest if r['group']=='formal_evidence' and cid in Path(r['relative_path']).parts and r['sha256']==row['video_sha256']]
  assert video,(cid,'no original video');videos+=1
  vf=[r for r in bundle['records'] if r['kind']=='video_frame'];assert len(vf)==96;frames+=len(vf)
  assert all('video_time_s' in r['locator'] and 'frame_index' in r['locator'] for r in vf)
  for r in bundle['records']:
   if 'image' not in r:continue
   path=f"base_inputs/{cid}/"+r['image'];entry=mapping['formal_inputs',path]
   assert entry['sha256']==r['original_payload_sha256']==entry['original_sha256']
   images+=1
 dev=json.loads((ROOT/'data/development/REMOTE_TERMINALS.json').read_text(encoding='utf-8'))
 validation=store.json('validation_inputs','metadata/FINAL_SELECTION.json')['cases']
 formal_ids={r['execution_id'] for r in failures};validation_ids={r['execution_id'] for r in validation}
 assert not formal_ids&validation_ids
 dev_pairs={(r['result']['task_name'],r['result']['seed']) for r in dev};formal_pairs={(r['task'],r['seed']) for r in rows}
 assert not dev_pairs&formal_pairs
 human=list(csv.DictReader((ROOT/'data/qualitative13/paired_cases.csv').open(encoding='utf-8-sig')));assert len(human)==13
 result={'formal_executions':193,'accepted_collection':288,'successes':95,'original_videos_linked':videos,'actual_delivered_video_samples':frames,'all_delivered_images_linked_byte_identically':images,'formal_validation_execution_overlap':0,'formal_development_task_seed_overlap':0,'qualitative_pairs':len(human),'success_execution_id_note':'95 successful slots have no separately minted diagnosis execution_id in the original collection record; stable slot/task/seed/video/terminal hashes identify them. No new ID is invented.','checks_scope':'Manifest linkage and original input receipt verification are distinct from semantic evidence adequacy.'}
 (ROOT/'results/evidence_checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');store.close();print(json.dumps(result,indent=2))
if __name__=='__main__':main()
