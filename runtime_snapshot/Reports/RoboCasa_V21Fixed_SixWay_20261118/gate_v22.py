"""Scope/source gate; no score targets or token admission limits."""
from pathlib import Path
import json,hashlib
from settings import CASES
H=Path(__file__).resolve().parent
def assert_authorized(cid):
 assert cid in CASES
 a=json.loads((H/'AUTHORIZATION_SOURCE.json').read_text('utf-8'))
 assert a['cases']==CASES and a['new_paths']==8 and a['reviews']==8
 assert hashlib.sha256((H/'AUTHORIZATION.txt').read_bytes()).hexdigest()==a['sha256']
