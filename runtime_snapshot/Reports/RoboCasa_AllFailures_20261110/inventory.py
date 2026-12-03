"""Read-only census; original B0 execution identities, never sample by outcomes of diagnoses."""
import pathlib,json,csv,hashlib,subprocess,shlex,collections,datetime
B=pathlib.Path(__file__).resolve().parent; ROOT=B.parents[1]
def read(p):return json.loads(pathlib.Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def put(p,d):
 p=pathlib.Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert read(p)==d,str(p)
 else:p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
 source=ROOT/'p1/configs/s1a/catalog.json';cat=read(source)['cases'];b0=[r for r in cat if r['cohort']=='B0']
 assert len(b0)==340 and len({r['case_key'] for r in b0})==340 and len({r['origin'] for r in b0})==340
 receipt=B/'REMOTE_TERMINALS.json'
 if not receipt.exists():
  code="""import sys,json,hashlib,pathlib
rows=json.load(sys.stdin);out=[]
for r in rows:
 p=pathlib.Path(r['origin']);f=p/'result.json'
 try:
  raw=f.read_bytes();d=json.loads(raw);out.append({'case_key':r['case_key'],'origin':str(p),'result_sha256':hashlib.sha256(raw).hexdigest(),'result':d,'video_exists':(p/'episode.mp4').is_file(),'states_exists':(p/'states.json').is_file(),'stream_files':[x.name for x in p.glob('*.stream.jsonl')]})
 except Exception as e:out.append({'case_key':r['case_key'],'origin':str(p),'error':str(e)})
print(json.dumps(out))"""
  cp=subprocess.run([r'C:\Program Files\OpenSSH\ssh.exe','-o','BatchMode=yes','-o','ConnectTimeout=20','<ROBOT_HOST>','python3 -c '+shlex.quote(code)],input=json.dumps(b0).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
  assert cp.returncode==0,cp.stderr.decode(errors='replace');put(receipt,json.loads(cp.stdout))
 remote={r['case_key']:r for r in read(receipt)}
 inv=ROOT/'Reports/RoboCasa_QuantAblation_20261030/ARCHIVE_INVENTORY_V2.csv'
 hist={r['execution_origin']:r for r in csv.DictReader(inv.open(encoding='utf-8-sig'))}
 old=[]
 for name in ['RoboCasa_Quant24_20261031','RoboCasa_Q25_Q48_20261104']:
  for row in read(ROOT/'Reports'/name/'SELECTION.json')['cases']:
   old.append(dict(row,reuse_generation_root='Reports/'+name))
 oldby={r['execution_id']:r for r in old};assert len(oldby)==48
 cases=[];allrows=[];remaining=[]
 for c in b0:
  rr=remote[c['case_key']];assert 'error' not in rr,rr
  d=rr['result'];assert rr['result_sha256']==c['result_sha256'],c['origin']
  assert (d['task_name'],d['evaluation_split'],d['seed'])==(c['task'],c['split'],c['seed'])
  assert isinstance(d['success'],bool) and str(d['success'])==hist[c['origin']]['success']
  row={'execution_id':c['case_key'],'task':c['task'],'split':c['split'],'seed':c['seed'],'run_group':pathlib.PurePosixPath(c['origin']).parts[-3],'origin':c['origin'],'success':d['success'],'video_sha256':c['video_sha256'],'result_sha256':c['result_sha256'],'historical_development':hist[c['origin']]['development_exclusion']=='True','historical_use_sources':hist[c['origin']]['development_sources'],'source_presence':{k:rr[k] for k in ['video_exists','states_exists','stream_files']}}
  allrows.append(row)
  if not d['success']:
   if c['case_key'] in oldby:
    o=oldby[c['case_key']];row.update(case_id=o['case_id'],reuse_generation_root=o['reuse_generation_root'],action='REUSE_LOCKED_QUANTITATIVE')
    cases.append(row)
   else:remaining.append((c,row))
 # Existing IDs remain unchanged. New order is the original catalog order, fixed before generation.
 for n,(c,row) in enumerate(remaining,49):row.update(case_id=f'Q{n:02d}',action='CURRENT_PROTOCOL_GENERATION');cases.append(row)
 cases.sort(key=lambda r:int(r['case_id'][1:]));assert len([r for r in cases if r['action'].startswith('REUSE')])==48
 put(B/'ARCHIVE_CENSUS.json',{'source_catalog_sha256':sha(source),'terminal_receipt_sha256':sha(receipt),'historical_use_index_sha256':sha(inv),'records':allrows,'excluded_non_B0':[{'execution_id':r['case_key'],'origin':r['origin'],'cohort':r['cohort']} for r in cat if r['cohort']!='B0']})
 put(B/'FULL_MANIFEST.json',{'schema':'all-original-B0-failures-v1','ordering':'Q01-Q48 preserved, remaining failures in frozen catalog order','cases':cases,'total_original':len(b0),'successes':sum(r['success'] for r in allrows),'failures':len(cases),'tasks':len({r['task'] for r in cases}),'new_cases':len(remaining),'by_split':dict(collections.Counter(r['split'] for r in cases)),'history_note':'Conservative indexed historical use; not a claim that unindexed private viewing never occurred.'})
 put(B/'FULL_MANIFEST.lock.json',{'sha256':sha(B/'FULL_MANIFEST.json'),'census_sha256':sha(B/'ARCHIVE_CENSUS.json')})
 print(json.dumps({k:v for k,v in read(B/'FULL_MANIFEST.json').items() if k!='cases'},ensure_ascii=False))
if __name__=='__main__':main()
