"""Verified local access to separately distributed evidence; no network access."""
from pathlib import Path
import hashlib,json,zipfile
from manifest_io import load_manifest
class DataStore:
 def __init__(self,root=None,packages=None):
  self.root=Path(root or Path(__file__).resolve().parent)
  self.packages=Path(packages or self.root.parent/'data_packages')
  self.rows=load_manifest(self.root)['files'];self.manifest=self.rows
  self.index={(r['group'],r['relative_path']):r for r in self.rows};self.zips={}
 def bytes(self,group,path):
  r=self.index[group,path]
  if 'package' in r:
   n=r['package']
   if n not in self.zips:self.zips[n]=zipfile.ZipFile(self.packages/n)
   b=self.zips[n].read(r['blob'])
  else:b=(self.root/r['location']).read_bytes()
  assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256'],(group,path)
  return b
 def json(self,group,path):return json.loads(self.bytes(group,path).decode('utf-8-sig'))
 def materialize(self,group,destination,case=None):
  dest=Path(destination).resolve();dest.mkdir(parents=True,exist_ok=True)
  for r in self.rows:
   if r['group']!=group:continue
   if case and case not in Path(r['relative_path']).parts:continue
   p=(dest/r['relative_path']).resolve()
   if not p.is_relative_to(dest):raise ValueError('Unsafe relative path')
   p.parent.mkdir(parents=True,exist_ok=True);b=self.bytes(group,r['relative_path'])
   if p.exists():assert p.read_bytes()==b,'Refusing to replace existing different content'
   else:p.write_bytes(b)
 def close(self):
  for z in self.zips.values():z.close()
if __name__=='__main__':
 import argparse,collections
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--packages',type=Path);p.add_argument('--group');p.add_argument('--case');p.add_argument('--destination',type=Path);a=p.parse_args()
 store=DataStore(packages=a.packages)
 try:
  if a.group:
   if not a.destination:p.error('--destination is required when extracting a group')
   if a.group not in {r['group'] for r in store.rows}:p.error('Unknown group')
   store.materialize(a.group,a.destination,a.case);print('Verified extraction complete; existing different files were not overwritten.')
  else:print(json.dumps(dict(collections.Counter(r['group'] for r in store.rows)),indent=2))
 finally:store.close()
