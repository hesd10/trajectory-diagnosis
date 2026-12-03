"""Generate numerical table companions and preserve quoted table fragments.
The qualitative/reference judgments are transcribed, never adjudicated here.
"""
from pathlib import Path
import csv,json,re,hashlib
ROOT=Path(__file__).resolve().parent
def write(name,rows):
 p=ROOT/'results/tables'/name
 with p.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
 r=json.loads((ROOT/'results/reproduced_results.json').read_text(encoding='utf-8'));out=ROOT/'results/tables';out.mkdir(exist_ok=True)
 aggregates=r['formal_aggregates']
 for number,selector in [(2,lambda x:x['group']=='ALL' and x['stratum']=='ALL' and x['method'] in ['direct','reflect','v21_fixed_post']), (3,lambda x:x['group'] in ['ID','OOD'] and x['stratum']=='ALL'),(4,lambda x:x['stratum']!='ALL'),(5,lambda x:x['group']=='ALL' and x['stratum']=='ALL' and x['method'] in ['v1_fixed_post','v21_fixed_pre','v21_fixed_post'])]:
  rows=[]
  for x in filter(selector,aggregates):
   row={k:x[k] for k in ['group','stratum','method']}
   for d in ['MAIN','LOCAL']:
    for k,v in x[d].items():row[d+'_'+k]=v
   row.update({k:x[k] for k in ['CONTRADICTED_executions','UNSUPPORTED_DEFINITE_executions','UNRESOLVED_executions']});rows.append(row)
  write(f'table{number:02d}.csv',rows)
 tasks=list(csv.DictReader((ROOT/'data/formal/all_three_tasks.csv').open(encoding='utf-8-sig')));write('table06_task_values.csv',tasks)
 source=ROOT/'data/paper_outputs/source_tex';checks=[]
 for number,n in [(7,'c273_trace.tex'),(8,'c260_trace.tex'),(9,'c225_trace.tex'),(12,'system_context_table.tex')]:
  p=source/n;s=p.read_text(encoding='utf-8');table=s[s.index('\\captionof{table}'):] if '\\captionof{table}' in s else s
  (out/f'table{number:02d}_archived_excerpt.tex').write_text(table,encoding='utf-8')
  checks.append({'table':number,'source':p.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'status':'ARCHIVED_TEXT_TRANSCRIPTION_NOT_NEW_SEMANTIC_JUDGMENT' if number<12 else 'CITATION_TRANSCRIPTION_EXTERNAL_RESULTS_NOT_RERUN'})
 summary=json.loads((ROOT/'results/intervention_and_scope_checks.json').read_text(encoding='utf-8'))
 table14=[{'experiment':'progress_checks','pairs':summary['progress_checks']['pairs'],'control_completion':summary['progress_checks']['control_success'],'treatment_completion':summary['progress_checks']['treatment_success'],'denominator':summary['progress_checks']['pairs']}, {'experiment':'rg','pairs':4,'control_completion':summary['rg']['completion_by_arm']['full']['successes'],'treatment_completion':summary['rg']['completion_by_arm']['residual']['successes'],'denominator':summary['rg']['completion_by_arm']['full']['episodes']}]
 probe=summary['probe_original_arrays']
 locked=summary['probe_locked_results'];counts=locked['completion_by_arm']
 table14.append({'experiment':'direct_vla_probe','pairs':len(locked['probe_pairs']),'control_completion':counts['full']['successes'],'treatment_completion':counts['subtask']['successes'],'denominator':counts['full']['episodes']})
 write('table14.csv',table14)
 (out/'table14_provenance.json').write_text(json.dumps({'probe_result_source':locked['source_hashes'],'arm_assignment':'exact actual language receipts; not unit parity','original_arrays_reverified_in_this_run':probe['status']=='PASS','array_check_status':probe['status'],'table_rows':len(table14)},indent=2),encoding='utf-8')
 (out/'transcription_checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
 print('PASS: 14 table data/source companions emitted; external/qualitative text distinguished from computed statistics.')
if __name__=='__main__':main()
