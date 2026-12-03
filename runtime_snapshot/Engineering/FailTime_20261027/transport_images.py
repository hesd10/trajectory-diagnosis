"""Lossless image references for local logs only; never modifies provider inputs.

All original PNG bytes already live in the attempt's delivered_images directory.
Every reference and the enclosing logical message have SHA256 provenance.
"""
from common import *
import base64

TAG='__failtime_png_reference_v1__'
PREFIX='data:image/png;base64,'

def logical_sha(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')).hexdigest()

def pack(value,attempt):
    if isinstance(value,dict):
        if TAG in value:raise ValueError('Reserved transport reference key in original message')
        return {k:pack(v,attempt) for k,v in value.items()}
    if isinstance(value,list):return [pack(v,attempt) for v in value]
    if isinstance(value,str) and value.startswith(PREFIX):
        encoded=value[len(PREFIX):]
        raw=base64.b64decode(encoded,validate=True)
        if base64.b64encode(raw).decode('ascii')!=encoded:raise ValueError('Noncanonical input base64')
        digest=hashlib.sha256(raw).hexdigest()
        name='journal/delivered_images/'+digest+'.png';p=attempt/name
        if not p.is_file() or p.is_symlink() or sha(p)!=digest:
            raise ValueError('Input image does not match delivered evidence')
        return {TAG:name,'sha256':digest,'url_prefix':PREFIX,
            'string_sha256':hashlib.sha256(value.encode('utf8')).hexdigest()}
    return value

def unpack(value,attempt):
    if isinstance(value,dict):
        if TAG in value:
            if set(value)!={TAG,'sha256','url_prefix','string_sha256'}:raise ValueError('Invalid image reference')
            digest=value['sha256'];name='journal/delivered_images/'+digest+'.png'
            if value[TAG]!=name or value['url_prefix']!=PREFIX:raise ValueError('Untrusted reference path')
            p=(attempt/name).resolve()
            if not p.is_relative_to(attempt.resolve()) or p.is_symlink() or sha(p)!=digest:raise ValueError('Image payload changed')
            text=PREFIX+base64.b64encode(p.read_bytes()).decode('ascii')
            if hashlib.sha256(text.encode('utf8')).hexdigest()!=value['string_sha256']:raise ValueError('Image string changed')
            return text
        return {k:unpack(v,attempt) for k,v in value.items()}
    if isinstance(value,list):return [unpack(v,attempt) for v in value]
    return value

def compact_unlocked_turn_snapshot(path,attempt):
    """Replace only a new, unlocked duplicate snapshot with exact reconstruction data."""
    if (attempt/'RESULT_LOCK.json').exists():raise ValueError('Never repack locked history')
    if path.parent.resolve()!=(attempt/'transport').resolve() or not path.name.startswith('turn_input_') or path.is_symlink():
        raise ValueError('Snapshot outside active transport')
    raw=path.read_bytes();value=json.loads(raw);packed=pack(value,attempt)
    if packed==value:return
    restored=unpack(packed,attempt)
    text=json.dumps(restored,ensure_ascii=False,indent=2)
    newline='crlf' if b'\r\n' in raw else 'lf'
    recovered=(text.replace('\n','\r\n') if newline=='crlf' else text).encode('utf8')
    if recovered!=raw:raise ValueError('Snapshot byte roundtrip failed')
    target=path.with_suffix('.ref.json')
    put(target,{'schema':'failtime-lossless-turn-input-v1','original_filename':path.name,
        'original_sha256':hashlib.sha256(raw).hexdigest(),'newlines':newline,
        'logical_sha256':logical_sha(value),'payload':packed})
    # Re-read the saved reference and verify before removing this generated duplicate.
    if reconstruct_snapshot(target,attempt)!=raw:raise ValueError('Persisted snapshot reconstruction failed')
    path.unlink()

def reconstruct_snapshot(path,attempt):
    record=read(path);value=unpack(record['payload'],attempt)
    if logical_sha(value)!=record['logical_sha256']:raise ValueError('Logical input changed')
    text=json.dumps(value,ensure_ascii=False,indent=2)
    raw=(text.replace('\n','\r\n') if record['newlines']=='crlf' else text).encode('utf8')
    if hashlib.sha256(raw).hexdigest()!=record['original_sha256']:raise ValueError('Original input hash mismatch')
    return raw
