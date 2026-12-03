from pathlib import Path
import hashlib,json
H=Path(__file__).resolve().parents[1];ROOT=H.parents[1]
CODE=H/'pipeline';RUN=ROOT/'p1/runs/robocasa-fixedcandidates-unseen-validation-20261118/validation24'
RAW=ROOT/'Evidence/RoboCasa_FixedCandidates_UnseenTask_20261119'
OLD=ROOT/'Reports/RoboCasa_AllFailures_20261110'
EXPECTED_SELECTION='0c2b8fb89e34be2fc74d6a4c7fcd06d069198c74a4db5a4dbd5b03de1c535e2f'
METHODS=['direct','reflect','v21_fixed','v22_fixed']
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(p,x):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def selection():
 assert sha(H/'FINAL_SELECTION.json')==EXPECTED_SELECTION
 d=read(H/'FINAL_SELECTION.json');assert [r['case_id'] for r in d['cases']]==[f'N{i:02d}' for i in range(1,25)]
 assert d['repeat_review_case_ids']==['N02','N08']
 return d
