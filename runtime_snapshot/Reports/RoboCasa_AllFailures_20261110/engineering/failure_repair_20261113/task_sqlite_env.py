"""Repair-local Codex state routing.

The original account home and credentials remain untouched.  This narrowly
injects CODEX_SQLITE_HOME into the child app-server environment so SQLite
state can live in a writable task-local directory on C:.  It does not alter
the model, account, sandbox, or evidence inputs.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess

_installed = False
_original_popen = subprocess.Popen
_root: Path | None = None


def install() -> Path:
    global _installed, _root
    requested = Path(os.environ.get(
        "ROBOCASA_CODEX_SQLITE_HOME",
        r"<USER_HOME>\AppData\Local\Temp\RoboCasa_AllFailures_CodexSQLite_20261116",
    )).expanduser().resolve()
    allowed = Path(r"<USER_HOME>\AppData\Local\Temp").resolve()
    if not requested.is_relative_to(allowed):
        raise RuntimeError(f"ROBOCASA_CODEX_SQLITE_HOME must stay under {allowed}")
    root = requested
    root.mkdir(parents=True, exist_ok=True)
    if _installed:
        if root != _root:
            raise RuntimeError("task SQLite root changed after installation")
        return root

    def popen(*args, **kwargs):
        command = args[0] if args else kwargs.get("args")
        executable = str(command[0] if isinstance(command, (list, tuple)) else command or "")
        if Path(executable).name.lower() != "codex.exe":
            return _original_popen(*args, **kwargs)
        env = dict(kwargs.get("env") or os.environ)
        # Preserve the existing account home and all credential handling.  The
        # official binary recognizes CODEX_SQLITE_HOME; no credential file is
        # copied or replaced here.
        env["CODEX_SQLITE_HOME"] = str(root)
        kwargs["env"] = env
        return _original_popen(*args, **kwargs)

    subprocess.Popen = popen
    _installed = True
    _root = root
    return root
