"""Execute only extracted pure contracts with fake inputs. Never import a runner.
This is not an end-to-end model/robot execution test.
"""
from pathlib import Path
import ast,hashlib,json,sys
ROOT=Path(__file__).resolve().parent
def extract(path,names,env):
 tree=ast.parse(path.read_text(encoding='utf-8-sig'))
 nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name in names]
 assert {n.name for n in nodes}==set(names)
 exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),env)
 return env
def main():
 snap=ROOT/'runtime_snapshot'
 b=snap/'Reports/RoboCasa_AllFailures_20261110/baseline_contract.py'
 env=extract(b,['wire_record','execution_context','parse'],{'json':json})
 assert env['parse']('```json\n{"ok": true}\n```')=={'ok':True}
 records=[{'id':'R1','locator':{'tool_step':1}}, {'id':'R2','locator':{'tool_step':2}}, {'id':'R3','locator':{'tool_step':3}}, {'id':'V','locator':{'video_time_s':1.0}}]
 summary={'events':[{'refs':['R1']},{'refs':['R3']},{'refs':['V']}], 'sensory_input':[{'refs':['R1']},{'refs':['R3']}], 'limitations':[],'final_state':'later state'}
 selected,log=env['execution_context'](summary,{'end_refs':['R2'],'event_indices':[0,1]},records)
 assert log['allowed_record_ids']==['R1','R2'] and len(selected['events'])==1 and 'final_state' not in selected
 empty,_=env['execution_context'](summary,{'end_refs':['R2'],'event_indices':[1]},records)
 assert empty['selected_event_availability']=='NO_FULLY_BOUNDARY_CONTAINED_LINKED_EVENT'
 try:env['execution_context'](summary,{'end_refs':[],'event_indices':[0]},records)
 except ValueError:pass
 else:raise AssertionError('Missing boundary accepted')
 # Validate sources without executing imports or top-level startup.
 parsed=[];issues=[]
 for p in snap.rglob('*.py'):
  try:ast.parse(p.read_text(encoding='utf-8-sig'));parsed.append(p.relative_to(ROOT).as_posix())
  except (SyntaxError,UnicodeError) as ex:issues.append({'file':p.relative_to(ROOT).as_posix(),'error':str(ex).replace(str(ROOT),'<RELEASE_ROOT>')})
 result={'mode':'OFFLINE_PURE_CONTRACT_ONLY','model_calls':0,'robot_calls':0,'pure_tests':['JSON fenced object','same-clock boundary excludes future records','unaligned video excluded','empty selected event preserves limitation','missing boundary rejected'],'parsed_sources':len(parsed),'source_parse_issues':issues,'not_validated':['official-client startup on a new machine','all dynamic import execution','live model response equivalence','robot controller initialization']}
 (ROOT/'results').mkdir(exist_ok=True)
 (ROOT/'results/offline_contract_checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 assert not issues,issues
 print('PASS: pure REFLECT boundary/format contracts; AST parsed',len(parsed),'sources. No live runtime claim.')
if __name__=='__main__':main()
