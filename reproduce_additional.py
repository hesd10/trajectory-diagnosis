#!/usr/bin/env python3
"""Offline checks for recovered source judgments, validation and the shared-draft probe."""
from pathlib import Path
from collections import defaultdict
import ast, csv, hashlib, json, math, statistics

ROOT=Path(__file__).resolve().parent
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def coverage(rs,case_key='case_id'):
    cases=defaultdict(list);tasks={}
    for r in rs:
        if r['common_assessable'].lower()=='true':
            cases[r[case_key]].append(r['status']=='FULL');tasks[r[case_key]]=r['task']
    per_task=defaultdict(list)
    for c,v in cases.items():per_task[tasks[c]].append(statistics.mean(v))
    return 100*statistics.mean(statistics.mean(v) for v in per_task.values())

formal=rows(ROOT/'data/formal/all_events.csv')
expected={(r['case_id'],r['method'],r['event_id']):r['status'] for r in formal}
observed={};report_count=0;repeat_count=0
for p in sorted((ROOT/'data/formal/records').iterdir()):
    if not p.is_dir():continue
    mapping=read(p/'method_mapping.json');score=read(p/'score.json');read(p/'reference.json')
    for file in mapping['files'].values():
        assert (p/'reports'/file).is_file();report_count+=1
    for r in score['scores']:
        k=(p.name,mapping['labels'][r['label']],r['event_id'])
        assert k not in observed;observed[k]=r['status']
    repeat_count+=(p/'repeat_score.json').is_file()
assert observed==expected and len(observed)==6200
assert report_count==965 and repeat_count==18

v=ROOT/'data/validation24/final_results'
ve=rows(v/'events.csv');validation=[]
for r in rows(v/'main_table.csv'):
    item={'method':r['method']}
    for dim in ['MAIN','LOCAL']:
        value=coverage([e for e in ve if e['method']==r['method'] and e['dimension']==dim])
        assert math.isclose(value,100*float(r[dim+'_Task_equal']),abs_tol=1e-10)
        item[dim]=value
    validation.append(item)

p=ROOT/'data/shared_draft';pe=rows(p/'EVENT_SCORES.csv');probe=[]
for r in rows(p/'MAIN_TABLE.csv'):
    if r['group']=='mean_of_two':continue
    value=coverage([e for e in pe if e['method']==r['method'] and e['dimension']==r['dimension'] and e['replicate']==r['group'][1:]],'case')
    assert math.isclose(value,float(r['task_equal_FULL_percent']),abs_tol=1e-10)
    probe.append({'repeat':r['group'],'method':r['method'],'dimension':r['dimension'],'percent':value})

tree=ast.parse((ROOT/'archived_source/reflect/prompts.py').read_text(encoding='utf-8'))
const={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)}
for role in ['SUMMARY','VERIFY','EXPLAIN']:
    assert (ROOT/f'prompts/reflect/composed/BASE_PLUS_{role}.txt').read_bytes()==(const['BASE']+const[role]).encode()
for r in rows(ROOT/'provenance/reflect/CALL_INSTRUCTION_CHECKS.csv'):
    assert hashlib.sha256((const['BASE']+const[r['role']]).encode()).hexdigest()==r['template_utf8_sha256']==r['instructions_text_sha256_LF']

result={'formal_labels_verified':len(observed),'scored_reports':report_count,'repeat_scores':repeat_count,'validation24':validation,'shared_draft':probe,'formal_reflect_prompt_ledger_checked':965}
(ROOT/'results').mkdir(exist_ok=True)
(ROOT/'results/additional_checks.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print('PASS: 6200 original labels, 965 formal scored reports, 18 repeat judgments, 24-case validation, shared-draft probe and formal REFLECT prompt ledger.')
