"""Verify final cumulative usage against archived receipts; no service requests."""
from pathlib import Path
import json,hashlib,collections
from release_data import DataStore
ROOT=Path(__file__).resolve().parent
def main(packages=None):
 store=DataStore(ROOT,packages);source=[];missing=[]
 for name in ['RoboCasa_V21_ID_OOD_ThreeStage_20261120','stage2_20261123','stage3_20261125']:
  d=store.json('formal_metadata',f'cost/{name}/DIAGNOSIS_COST.json');source.extend(d['threads']);missing.extend(d['missing_receipt_threads'])
 fields={'total_tokens':'totalTokens','input_tokens':'inputTokens','cached_input_tokens':'cachedInputTokens','output_tokens':'outputTokens','reasoning_output_tokens':'reasoningOutputTokens'}
 by={}
 for r in source:
  t=r['thread']
  if t in by:assert {k:by[t][k] for k in fields}=={k:r[k] for k in fields}
  by[t]=r
 original=list(by.values());ledger=json.loads((ROOT/'data/formal/cost_records.json').read_text(encoding='utf-8'))
 signature=lambda r:(r.get('stage',r.get('method_or_stage')),*(r[k] for k in fields))
 assert collections.Counter(map(signature,original))==collections.Counter(map(signature,ledger['sessions']))
 candidates=collections.defaultdict(list)
 for r in original:candidates[signature(r)].append(r)
 bridge=[]
 for row in ledger['sessions']:
  refs=candidates[signature(row)];indices=[]
  for r in refs:
   path='cost_receipts/'+r['receipt'].replace('\\','/');u=store.json('formal_metadata',path)
   total=u['threads'][r['thread']]['total']
   for key,native in fields.items():assert r[key]==total[native],(path,key)
   assert total['inputTokens']+total['outputTokens']==total['totalTokens']
   assert total['cachedInputTokens']<=total['inputTokens'] and total['reasoningOutputTokens']<=total['outputTokens']
   indices.append({'thread_sha256':hashlib.sha256(r['thread'].encode()).hexdigest(),'receipt_path':path,'receipt_group':'formal_metadata'})
  bridge.append({'session_id':row['session_id'],'matches':indices,'mapping_status':'UNIQUE' if len(indices)==1 else 'IDENTICAL_USAGE_SIGNATURE_MULTIPLE_SOURCES_NOT_ARBITRARILY_ASSIGNED'})
 assert len(original)==1952 and sum(r['total_tokens'] for r in original)==2055018551 and len(set(missing))==88
 out={'known_total_tokens':2055018551,'unique_known_threads':len(original),'unique_missing_receipt_threads':len(set(missing)),'missing_total':None,'unknown_thread_sha256':[hashlib.sha256(t.encode()).hexdigest() for t in sorted(set(missing))],'accounting':'unique thread final cumulative usage; cached/reasoning included, not added','source_links':bridge}
 (ROOT/'results/cost_receipt_checks.json').write_text(json.dumps(out,indent=2),encoding='utf-8');store.close();print('PASS:1952 unique final receipts,2055018551 known tokens;88 unknown preserved')
if __name__=='__main__':main()
