from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import copy
from s1_p1_helpers import stable, digest_obj, sha

class BoundaryError(ValueError): pass
class MissingEvidence(BoundaryError): pass

def require(value, message):
    if not value: raise BoundaryError(message)

def hash_bytes(data): return hashlib.sha256(data).hexdigest()

def write_new(path, data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f: f.write(data)

class Journal:
    def __init__(self, workspace, output):
        self.workspace=Path(workspace).resolve();self.output=Path(output).resolve()
        permitted=self.workspace/'p1/runs'
        require(self.output.is_relative_to(permitted) and self.output!=permitted,'output_outside_isolated_p1_runs')
        require(not self.output.exists(),'output_already_exists')
        self.output.mkdir(parents=True,exist_ok=False)
        self.events=[];self.previous='0'*64
    def record(self, kind, **fields):
        event={'sequence':len(self.events)+1,'recorded_at_utc':datetime.now(timezone.utc).isoformat(),
               'kind':kind,'previous_sha256':self.previous,**copy.deepcopy(fields)}
        event['event_sha256']=digest_obj(event)
        with (self.output/'access_and_chain.jsonl').open('ab') as f:
            f.write((stable(event)+'\n').encode('utf-8'))
        self.previous=event['event_sha256'];self.events.append(event)
        return event

class Catalog:
    def __init__(self, catalog_path, expected_sha256, raw_root):
        data=Path(catalog_path).read_bytes()
        require(hash_bytes(data)==expected_sha256,'catalog_hash_mismatch')
        payload=json.loads(data)
        require(payload['schema']=='p1-s1-catalog-v1','catalog_schema')
        self.root=Path(raw_root).resolve()
        self.entries={}
        for c in payload['cases']:
            identity=f"{c['split']}/{c['task']}_s{c['seed']}"
            require(identity==c['identity'] and c['origin'].endswith('/'+identity),'catalog_identity_mismatch')
            key=digest_obj({k:c[k] for k in ['cohort','identity','origin','video_sha256']})
            require(c['case_key']==key and key not in self.entries,'catalog_case_key_mismatch_or_duplicate')
            require(c['cohort'] in ['B0','B0R'],'catalog_cohort')
            self.entries[key]=c
        self.sha256=expected_sha256
    def select(self, cohort, identity):
        matches=[x for x in self.entries.values() if x['cohort']==cohort and x['identity']==identity]
        require(len(matches)==1,'unknown_or_ambiguous_canonical_identity')
        return matches[0]
    def read(self, case, name):
        require(case['case_key'] in self.entries and self.entries[case['case_key']]==case,'unregistered_case')
        if not case['materialized']: raise MissingEvidence('case_not_materialized')
        items=[f for f in case['files'] if f['name']==name]
        if not items: raise MissingEvidence('file_not_in_exact_allowlist')
        require(len(items)==1,'duplicate_file_binding')
        f=items[0];rel=Path(f['relative_path'])
        require(not rel.is_absolute() and '..' not in rel.parts and ':' not in f['relative_path'] and '\\' not in f['relative_path'],'invalid_material_path')
        p=(self.root/rel).resolve()
        require(p.is_relative_to(self.root),'material_path_escape')
        try: data=p.read_bytes()
        except FileNotFoundError as e: raise MissingEvidence('registered_file_missing') from e
        require(len(data)==f['bytes'] and hash_bytes(data)==f['sha256'],'material_hash_or_size_mismatch')
        return data,{'source_name':name,'source_sha256':f['sha256'],'origin':case['origin']+'/'+name}
