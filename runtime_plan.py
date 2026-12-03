"""Resolve publication sources and data without launching any live experiment.
This command is deliberately a dry plan, not a claimed portable model adapter.
"""
from pathlib import Path
import argparse,ast,hashlib,json
from manifest_io import load_manifest
ROOT=Path(__file__).resolve().parent
FORMAL='Reports/RoboCasa_V21_ID_OOD_ThreeStage_20261120/stage3_20261125/pipeline/'
ENTRIES={
 'formal-direct':(FORMAL+'generate.py','baseline','direct','formal_inputs','high'),
 'formal-reflect':(FORMAL+'generate.py','baseline','reflect','formal_inputs','high'),
 'formal-v1':(FORMAL+'generate.py','chain','v1_fixed','formal_inputs','high'),
 'formal-v21':(FORMAL+'generate.py','chain','v21_fixed','formal_inputs','high'),
 'reference':(FORMAL+'assess.py',None,'reference','formal_evidence','xhigh'),
 'score':(FORMAL+'assess.py',None,'score','formal_review_inputs','xhigh'),
 'repeat':(FORMAL+'assess.py',None,'repeat','formal_review_inputs','xhigh'),
 'validation-v22':('Reports/RoboCasa_FixedCandidates_UnseenTask_Validation_20261118/pipeline/generate.py','chain','v22_fixed','validation_inputs','high'),
 'shared-fixed':('Reports/RoboCasa_SharedDraft_Pilot_20261118/run_v2.py',None,'fixed','shared_draft','high'),
 'shared-active':('Reports/RoboCasa_SharedDraft_Pilot_20261118/run_v2.py',None,'active','shared_draft','high')}
def plan(name,case,manifest):
 src,fn,method,group,effort=ENTRIES[name];p=ROOT/'runtime_snapshot'/src
 tree=ast.parse(p.read_text(encoding='utf-8-sig'));functions=[n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
 if fn:assert fn in functions,(src,fn)
 candidates=[r for r in manifest if r['group']==group and case in Path(r['relative_path']).parts]
 assert candidates,(name,case,group)
 return {'entry':name,'case':case,'source':p.relative_to(ROOT).as_posix(),'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'native_function':fn,'method_argument':method,'model':'gpt-6-astra','reasoning_effort':effort,'materials_group':group,'material_files':len(candidates),'data_packages':sorted({r['package'] for r in candidates}),'state':'SOURCE_AND_DATA_PLAN_ONLY','calls_dispatched':0,'live_blockers':['client binary and user-owned credentials','fresh task-local state and disclosed global-instruction policy','portable rebinding of original freeze guards, without bypassing them']}
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--entry',choices=list(ENTRIES)+['all'],required=True);ap.add_argument('--case',default='C001');a=ap.parse_args()
 manifest=load_manifest(ROOT)['files']
 result=[plan(n,('N01' if n=='validation-v22' else 'Q07' if n.startswith('shared-') else a.case),manifest) for n in ENTRIES] if a.entry=='all' else [plan(a.entry,a.case,manifest)]
 (ROOT/'results').mkdir(exist_ok=True)
 (ROOT/'results/runtime_plans.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
