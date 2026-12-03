# Runtime repair and resume handoff — 2026-11-16

## State

- Frozen completion remains 155/172; the 17 pending cases are Q105, Q135, Q136, Q146, Q147, Q160, Q161, Q163, Q164, Q165, Q166, Q167, Q168, Q169, Q170, Q171 and Q172.
- No controller or AllFailures worker is running. `PAUSE_NEW_DISPATCH` remains present. No new model result was claimed.
- Q158 is finalized offline and its completion marker is retained.

## Findings

1. D: initially had 225,280 bytes free. This accounts for the Q160 attempt-04 SQLite `code 13`/disk-full error and is independent of provider quota.
2. A no-model probe using `CODEX_SQLITE_HOME` on C: removed the SQLite-open error. The official process still terminated before initialization because it could not create a PATH alias under `<USER_HOME>\.codex\tmp\arg0-windows` (`os error 5`).
3. A task-only `CODEX_HOME` initialized but had no account because no credentials were copied or linked. The original account home and credentials were not changed.
4. Only task-copy caches/transient sandbox files under `.codex_task_home_20261116` were removed or compressed; frozen p1/Reports outputs and all failed Attempts were retained. D: now has approximately 565 MB free.

## Repair

- `task_sqlite_env.py` injects `CODEX_SQLITE_HOME` only for `codex.exe` children, validates the root under the task user's C: Temp directory, and rejects root changes after installation.
- `phase_disk.py` installs this routing before both repair-local and delegated frozen stage paths. The dormant Q95 retry helper uses the same routing.
- Pre-change freezes are retained as `FREEZE_PRE_SQLITE_20261116.json` and `REPAIR_FREEZE_PRE_SQLITE_20261116.json`. New freeze and repair locks verify successfully.
- Scope, idempotency, path-validation and fake-Popen tests pass. The wrapper probe reports `sqlite_error=false` and `path_alias_error=true`.

## External handoff

The current outer Codex host cannot pass the PATH-alias initialization. Run `RUN_Q160_NORMAL_TERMINAL.ps1` from a normal Windows PowerShell/Codex host using the already logged-in account. It runs only Q160's missing reference stage, keeps the pause on failure, and writes a no-follow-on marker on success. It does not copy credentials or widen permissions. After a successful single-stage validation, resume the existing controller from the same normal host; do not dispatch from this blocked outer host.
