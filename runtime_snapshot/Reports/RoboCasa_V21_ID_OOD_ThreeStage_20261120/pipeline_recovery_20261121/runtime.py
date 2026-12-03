"""Task-local bindings to frozen implementations. No diagnosis strategy changes."""
from config import *
import sys,ast,inspect,shutil
sys.dont_write_bytecode=True
sys.path.insert(0,str(OLD));sys.path.insert(0,str(ROOT/'p1/code'))
import common
def verify_freeze():
 selection();f=read(CODE/'FREEZE.json');assert sha(CODE/'FREEZE.json')==read(CODE/'FREEZE.lock.json')['sha256']
 for p,h in f['files'].items():assert sha(ROOT/p)==h,'Frozen source changed: '+p
 proof=read(CODE/'RECOVERY_ORIGINS.json');original=ROOT/proof['original_run']
 actual={str(p.relative_to(original)):sha(p) for p in original.rglob('*') if p.is_file() and not (p.parent==original and p.name.endswith('.lock'))}
 assert actual==proof['original_artifacts'],'Original run changed or a new legacy request exists; stop recovery'
 assert {r['case_id'] for r in selection()['cases']}==set(proof['cases'])
from common import now,write,lock,verify_lock,module
import pilot,materials,review,generate_baseline,prepare_baseline
from evaluate import LoopCheckedEvidence
for component in [pilot,materials,generate_baseline,prepare_baseline]:
 component.B=H;component.RUNROOT=RUN;component.verify_freeze=verify_freeze
from catalog_adapter import CollectionCatalog
from s1_diagnostics.core import Journal
from s1_diagnostics.evidence import EvidenceAdapter
from s1_diagnostics.chain import DiagnosticSession
def rows():
 assert sha(H/'SELECTION.json')==read(H/'SELECTION.lock.json')['sha256']
 return {r['case_id']:r for r in read(H/'SELECTION.json')['cases']}
def session_for(c,out):
 cat=CollectionCatalog(H/'catalog.json',sha(H/'catalog.json'),ROOT);case=cat.select(c['cohort'],c['identity'])
 assert case==c['catalog_entry']
 return DiagnosticSession(EvidenceAdapter(cat,case,Journal(ROOT,out/'journal')),mode='codex_subscription_pilot')
pilot.session_for=session_for;prepare_baseline.session_for=session_for
def install_transport():
 # Same existing official binary/isolation and task-local SQLite routing.
 # No credentials copied; no broad workspace or memory tools added.
 module('validation_sqlite',OLD/'engineering/failure_repair_20261113/task_sqlite_env.py').install()
 module('validation_binding',OLD/'engineering/failure_repair_20261113/binding.py').install()
 from startup_repair import install
 install(pilot.Client,review.Reviewer)
def function_from(path,name,ns):
 source=Path(path).read_text(encoding='utf-8');node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name==name)
 exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),ns)
 return ns[name]
def prepare_base(cid):
 row=rows()[cid];out=H/'base_inputs'/cid
 if not out.exists():prepare_baseline.prepare(row)
 l=read(out/'INPUT_LOCK.json');assert l['execution_id']==row['execution_id'] and l['selection_sha256']==sha(H/'SELECTION.json')
 assert {str(p.relative_to(out)) for p in out.rglob('*') if p.is_file() and p.name!='INPUT_LOCK.json'}==set(l['files'])
 for n,h in l['files'].items():assert sha(out/n)==h
 mirror=H/'hashes'/f'{cid}_base.json'
 if not mirror.exists():mirror.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(out/'INPUT_LOCK.json',mirror)
 assert sha(mirror)==sha(out/'INPUT_LOCK.json')
 return row

# Prefer this task module namespace after loading original frozen dependencies.
sys.path.insert(0,str(CODE))
