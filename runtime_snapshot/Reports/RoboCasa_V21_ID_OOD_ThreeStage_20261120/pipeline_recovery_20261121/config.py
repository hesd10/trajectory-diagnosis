from pathlib import Path
import hashlib,json
H=Path(__file__).resolve().parents[1];ROOT=H.parents[1]
CODE=H/'pipeline_recovery_20261121';RUN=ROOT/'p1/runs/robocasa-v21-id-ood-stage1-20261120-recovery-20261121'
LEGACY_RUN=ROOT/'p1/runs/robocasa-v21-id-ood-stage1-20261120'
RAW=ROOT/'Evidence/RoboCasa_V21_ID_OOD_Stage1_20261120'
OLD=ROOT/'Reports/RoboCasa_AllFailures_20261110'
METHODS=['direct','reflect','v1_fixed','v21_fixed']
OUTPUT_METHODS=['direct','reflect','v1_fixed_post','v21_fixed_pre','v21_fixed_post']
EXPECTED_SELECTION=json.loads((H/'FINAL_SELECTION.lock.json').read_text())['sha256'] if (H/'FINAL_SELECTION.lock.json').exists() else None
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(p,x):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def selection():
 assert EXPECTED_SELECTION and sha(H/'FINAL_SELECTION.json')==EXPECTED_SELECTION
 d=read(H/'FINAL_SELECTION.json');assert d['stage']==1
 assert len({r['execution_id'] for r in d['cases']})==len(d['cases'])
 assert all(r['success'] is False and r['stage']==1 for r in d['cases'])
 assert set(d['repeat_review_case_ids'])<=set(r['case_id'] for r in d['cases'])
 return d
