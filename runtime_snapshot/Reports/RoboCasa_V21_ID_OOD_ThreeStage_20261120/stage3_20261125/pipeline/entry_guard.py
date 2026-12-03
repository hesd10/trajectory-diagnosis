"""Reviewed Stage2 entry/source binding, independent of future result quality."""
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent;S=P.parent;ROOT=S.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify_entry():
 f=json.loads((P/'ENTRY_FREEZE.json').read_text());r=json.loads((P/'ENTRY_REVIEW.json').read_text())
 assert r['status']=='PASS' and r['entry_freeze_sha256']==sha(P/'ENTRY_FREEZE.json')
 assert f['stage']==3 and f['additional_stage_authorized'] is False
 for n,h in f['files'].items():assert sha(ROOT/n)==h,'Frozen source changed: '+n
 auth=json.loads((S/'STAGE3_AUTHORIZATION.json').read_text())
 assert auth['authorized_stage']==3 and auth['max_slots']==96
 return f
