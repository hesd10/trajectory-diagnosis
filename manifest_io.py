"""Read and verify either the original manifest or its lossless sharded form."""
from pathlib import Path
import hashlib,json

def load_manifest(root):
    root=Path(root).resolve()
    index=json.loads((root/'DATA_MANIFEST.json').read_text(encoding='utf-8'))
    if 'files' in index:
        return index
    if index.get('layout')!='ordered-json-shards':
        raise ValueError('Unknown data manifest layout')
    rows=[]
    for entry in index['shards']:
        path=(root/entry['path']).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Manifest shard escapes repository')
        content=path.read_bytes()
        if len(content)!=entry['bytes'] or hashlib.sha256(content).hexdigest()!=entry['sha256']:
            raise ValueError('Manifest shard hash mismatch: '+entry['path'])
        part=json.loads(content)
        if not isinstance(part,list) or len(part)!=entry['rows']:
            raise ValueError('Manifest shard row count mismatch: '+entry['path'])
        rows.extend(part)
    if len(rows)!=index['file_count']:
        raise ValueError('Total manifest row count mismatch')
    return {**index,'files':rows}
