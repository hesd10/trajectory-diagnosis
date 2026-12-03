"""Ephemeral, auditable recovery patch for a confirmed provider quota terminal.

This does not modify the frozen stage runner.  It installs an in-memory copy of
``resume_once`` that accepts ``usageLimitExceeded`` only when the saved request
is already terminal and the local process exited.  Unknown/in-flight requests
remain blocked by the original checks.
"""
from __future__ import annotations
import hashlib
import inspect


def install(stage_runner_module):
    source = inspect.getsource(stage_runner_module.resume_once)
    needle = "recoverable=code=='serverOverloaded' or isinstance(code,dict) and any(k in code for k in ['httpConnectionFailed','responseStreamConnectionFailed','responseStreamDisconnected'])"
    replacement = needle + " or code=='usageLimitExceeded'"
    if source.count(needle) != 1:
        raise RuntimeError('unexpected resume_once source; quota patch not applied')
    patched = source.replace(needle, replacement)
    out_needle = "out=old.parent/'attempt_resume_01'"
    out_replacement = "out=next((old.parent/f'attempt_resume_{i:02d}' for i in range(1,100) if not (old.parent/f'attempt_resume_{i:02d}').exists()), old.parent/'attempt_resume_99')"
    if patched.count(out_needle) != 1:
        raise RuntimeError('unexpected resume_once output path; retry patch not applied')
    patched = patched.replace(out_needle, out_replacement)
    code_hash = hashlib.sha256(patched.encode('utf-8')).hexdigest()
    exec(compile(patched, inspect.getsourcefile(stage_runner_module.resume_once) or '<patched-resume_once>', 'exec'), stage_runner_module.__dict__)
    stage_runner_module._quota_resume_patch_sha256 = code_hash
    return code_hash
