"""Exact pure helpers from existing P1 gate_a.py; no dispatcher/runtime imports.
Source SHA256: 5932f92fca2762b25c24108c629c7440b79bcb2e716395c14318a60d60336237
"""
from pathlib import Path
import hashlib,json

def stable(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)

def digest_obj(x):return hashlib.sha256(stable(x).encode()).hexdigest()

def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
