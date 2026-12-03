"""Validate locked source identities and structural reuse, without selecting by quality."""
from inventory import *
def locked(p):
 l=read(p.with_suffix('.lock.json'));assert sha(p)==l['sha256'];return l
def main():
 full=read(B/'FULL_MANIFEST.json');out={}
 for name,ids in [('RoboCasa_KeyProcess_Quant24_20261102',range(1,25)),('RoboCasa_KeyProcess_Q25_Q48_20261104',range(25,49))]:
  k=ROOT/'Reports'/name;source=read(k/'SOURCE_MANIFEST.json')
  for i in ids:
   cid=f'Q{i:02d}';r=next(r for r in full['cases'] if r['case_id']==cid);s=source[cid];assert s['execution_id']==r['execution_id']
   for method,v in s['methods'].items():
    p=ROOT/v['path'];l=read(p/'RESULT_LOCK.json');assert sha(p/'RESULT_LOCK.json')==v['lock_sha256'] and l['status']=='COMPLETE'
    names=['REPORT.md'] if method=='direct' else ['DIAGNOSIS.json'] if method=='reflect' else ['PRE_L4.json','POST_L4.json']
    for n in names:assert sha(p/n)==l['files'][n]
   for n in ['references','scores']:locked(k/n/(cid+'.json'))
   mp=k/'private'/(cid+'_mapping.json');assert set(read(mp)['labels'].values())=={'direct','reflect','fixed_pre','fixed_post','active_pre','active_post'}
   out[cid]={'execution_id':r['execution_id'],'methods':s['methods'],'reference':str((k/'references'/f'{cid}.json').relative_to(ROOT)),'reference_sha256':sha(k/'references'/f'{cid}.json'),'score':str((k/'scores'/f'{cid}.json').relative_to(ROOT)),'score_sha256':sha(k/'scores'/f'{cid}.json'),'mapping':str(mp.relative_to(ROOT)),'mapping_sha256':sha(mp),'stage':'LOCKED_REUSE','historical_exception_notes':('Q37/Q39 exact source-bound offline resolutions preserved in final registration' if i in [37,39] else None)}
 put(B/'REUSE_48.json',out)
 # Older development chain uses a different instruction and transport revision;
 # preserve it and compare independently reusable Direct input after new base preparation.
 older=ROOT/'Reports/RoboCasa_QuantAblation_20261030'
 dev={r['execution_id']:r for r in read(older/'SELECTION.json')['cases']}
 checks=[]
 for r in full['cases']:
  if r['execution_id'] in dev:
   d=dev[r['execution_id']];checks.append({'case_id':r['case_id'],'historical_case_id':d['case_id'],'execution_id':r['execution_id'],'old_base':str((older/'base_inputs'/d['case_id']).relative_to(ROOT)),'direct_source':str((ROOT/'p1/runs/robocasa-quant-ablation-20261030/direct'/d['case_id']/'attempt_01').relative_to(ROOT)),'direct_eligibility':'pending exact normalized bundle + prompt + model receipt comparison','chain_eligibility':'not exact current frozen instruction: technical pilot vs frozen comparison, historical transport revision; no silent substitution','reflect_eligibility':'requires current native-boundary explanation-input equality; no assumption from task identity'})
 put(B/'OLDER_COMPATIBILITY_CANDIDATES.json',checks)
 print('REUSE_VERIFIED 48 executions /192 paths /288 effective outputs; author references untouched')
if __name__=='__main__':main()
