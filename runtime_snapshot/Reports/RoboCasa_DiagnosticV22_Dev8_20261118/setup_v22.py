"""Offline exact source identity binding; no model requests."""
import pathlib,json,sys,hashlib,copy,shutil
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1];P=H.parent/'RoboCasa_DiagnosticV21_Development_20261117'
sys.path.insert(0,str(H));from settings import CASES
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,x):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2)
def main():
 assert not (H/'DEVELOPMENT_MANIFEST.json').exists()
 prior=read(P/'DEVELOPMENT_MANIFEST.json');by={e['case_id']:e for e in prior['cases']};entries=[]
 for c in CASES:
  e=copy.deepcopy(by[c]);i=read(P/'generation_index'/f'{c}.json');g=ROOT/i['path']
  assert sha(g/'RESULT_LOCK.json')==i['lock_sha256']
  assert read(g/'CLAIM.json')['execution_id']==e['row']['execution_id']
  assert read(g/'RESULT_LOCK.json')['status']=='COMPLETE'
  for f,h in read(g/'RESULT_LOCK.json')['files'].items():assert sha(g/f)==h
  assert sha(pathlib.Path(e['video']['source']))==e['video']['sha256']
  e['comparison_active']={'path':i['path'],'lock_sha256':i['lock_sha256']};e['comparison_role']='V2.1';e['cohort']='development8'
  e['historical_v21_score']=str((P/'scores'/f'{c}.json').relative_to(ROOT));e['historical_v21_mapping']=str((P/'private'/f'{c}_mapping.json').relative_to(ROOT))
  for p in [g/'RESULT_LOCK.json',P/'generation_index'/f'{c}.json',P/'scores'/f'{c}.json',P/'private'/f'{c}_mapping.json']:
   e['source_hashes'][str(p.relative_to(ROOT))]=sha(p)
  for p,h in e['source_hashes'].items():assert sha(ROOT/p)==h
  entries.append(e)
 put(H/'DEVELOPMENT_MANIFEST.json',{'ordered_cases':CASES,'cases':entries,'groups':[], 'scope':'Purposeful development regression: 16 new paths, eight five-way reviews; stop afterwards','selection_source':'Explicit author authorization, not outcome-based sampling'})
 auth=pathlib.Path('<USER_HOME>/.codex/attachments/33f1735b-4e5c-4b74-8233-2560c2e29a55/Pasted text.txt')
 shutil.copy2(auth,H/'AUTHORIZATION.txt');put(H/'AUTHORIZATION_SOURCE.json',{'path':str(auth),'sha256':sha(auth),'cases':CASES,'new_paths':16,'reviews':8})
 print('BOUND',len(entries),'V2.1 active reports, matching references and executions')
if __name__=='__main__':main()
