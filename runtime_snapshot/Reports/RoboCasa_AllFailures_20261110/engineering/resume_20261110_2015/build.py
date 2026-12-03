"""Create additive recovery adapters. Never change the frozen runtime or outputs."""
import pathlib, json, hashlib, ast
H=pathlib.Path(__file__).resolve().parent;B=H.parents[1];ROOT=B.parents[1]
sources={}
def source(p):
    sources[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    return p.read_text(encoding='utf-8')
def save(name,text):
    with (H/name).open('x',encoding='utf-8') as f:f.write(text)
header="import sys,pathlib\nsys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))\n"
s=source(B/'controller.py')
s=s.replace("str(B/'phase.py')","str(B/'engineering/resume_20261110_2015/phase_resume.py')")
s=s.replace("str(B/'controller.py')","str(B/'engineering/resume_20261110_2015/controller_resume.py')")
save('controller_resume.py',header+s)
s=source(B/'evaluate.py').replace("out=RUNROOT/phase/cid/'attempt_01'","out=RUNROOT/phase/cid/'attempt_resume_01'")
# Only candidate recovery calls this module; all validation and material code stays exact.
save('evaluate_resume.py',s)
s=source(B/'generate_baseline.py').replace("out=RUNROOT/'reflect'/cid/'attempt_01'","out=RUNROOT/'reflect'/cid/'attempt_resume_01'")
save('reflect_resume.py',s)
p=ROOT/'Reports/RoboCasa_Quant24_20261031/repairs/quota_resume_20261101/resume.py'
s=source(p);tree=ast.parse(s)
parts=[ast.get_source_segment(s,n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in {'check_remote_terminal','ContinuedClient'}]
save('continued_client.py','from common import *\nfrom pathlib import Path\nimport transport\nBASE=B\n\n'+'\n\n'.join(parts)+'\n')
save('SOURCE_HASHES.json',json.dumps(sources,indent=2))
