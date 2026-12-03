from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
ENG = Path(__file__).resolve().parent
PRIVATE = ROOT/'PrivateEvaluation/FailTime_20261027'
INPUTS = ROOT/'Evidence/FailTime_20261027'
REPORTS = ROOT/'Reports/FailTime_20261027'
RUNS = ROOT/'p1/runs/failtime_20261027'
sys.path.insert(0,str(ENG/'deps'))
sys.path.insert(0,str(ROOT/'p1/code'))
sys.dont_write_bytecode = True

def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()

def put(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf8') as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)

def verify_files(root,files):
    for name,digest in files.items():
        p=(Path(root)/name).resolve()
        if not p.is_relative_to(Path(root).resolve()) or p.is_symlink() or sha(p)!=digest:
            raise ValueError('File integrity failure: '+name)
