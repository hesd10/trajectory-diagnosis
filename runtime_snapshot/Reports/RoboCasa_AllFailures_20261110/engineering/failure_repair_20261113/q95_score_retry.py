"""One isolated retry for Q95's confirmed incomplete score JSON.

This helper never edits the original attempt or target. It is intentionally
case-specific and only runs after the prior process has exited.
"""
import pathlib, sys, copy

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(HERE))
import phase_disk

def main():
    phase_disk.verify_repair()
    if (phase_disk.B / 'PAUSE_NEW_DISPATCH').exists():
        raise RuntimeError('shared pause is active; refuse new Q95 dispatch')
    import binding; binding.install()
    import task_sqlite_env; task_sqlite_env.install()
    import retry_transport; retry_transport.install()
    key = phase_disk.original.key_setup('Q95')
    import baseline_contract; baseline_contract.parse = key.parse
    cid = 'Q95'; phase = 'score'
    run = key.RUN; out = run / phase / cid / 'attempt_repair_03'
    old = run / phase / cid / 'attempt_01'
    old_exit_path = old / 'PROCESS_EXIT.json'
    old_lock_path = old / 'RESULT_LOCK.json'
    if not old_exit_path.exists() or not old_lock_path.exists():
        raise RuntimeError('original attempt is not a confirmed exited locked attempt')
    old_exit = key.read(old_exit_path)
    if old_exit.get('exited') is not True:
        raise RuntimeError('original process exit is not confirmed')
    old_lock = key.verify_lock(old)
    if old_lock.get('status') != 'COMPLETE':
        raise RuntimeError('original result lock is not COMPLETE')
    old_exec = key.read(old / 'EXECUTION.json')
    if old_exec.get('complete') is not True:
        raise RuntimeError('original reviewer execution is not complete')
    old_terminal = key.read(old / 'TERMINAL.json')
    if old_terminal.get('turn', {}).get('status') != 'completed':
        raise RuntimeError('original reviewer turn is not terminal-completed')
    target = key.B / 'scores' / f'{cid}.json'
    target_lock = target.with_suffix('.lock.json')
    if target.exists() or target_lock.exists():
        if not target.exists() or not target_lock.exists():
            raise RuntimeError('score target has a partial lock; refuse dispatch')
        if not key.accepted(cid, phase):
            raise RuntimeError('existing score target failed schema/source-lock acceptance; refuse dispatch')
        return target
    if out.exists():
        if (out / 'RESULT_LOCK.json').exists() and key.verify_lock(out).get('status') == 'COMPLETE':
            return key.register(cid, phase, out)
        raise RuntimeError(f'retry directory already exists without a complete locked result: {out}')
    dest = key.w.prepare_score(cid); h = key.w.check(dest)
    prompt = (key.B / 'SCORE_PROMPT.txt').read_text(encoding='utf-8')
    out.mkdir(parents=True)
    key.put(out / 'CLAIM.json', {'case_id': cid, 'phase': phase, 'utc': key.now(),
                                 'freeze_sha256': key.sha(key.w.FREEZE),
                                 'reason': 'confirmed complete JSON omitted R06; isolated retry',
                                 'original_attempt': str(old.relative_to(ROOT)),
                                 'original_lock_sha256': key.sha(old_lock_path)})
    key.put(out / 'INPUT_HASHES.json', h)
    key.write(out / 'PROMPT.txt', prompt)
    adapter = key.w.LoopCheckedEvidence(dest, out, key.w.video(key.w.rows()[cid]), h)
    import review
    client = None; complete = False; error = None
    try:
        client = review.Reviewer.__new__(review.Reviewer)
        client.__init__(out, dest, adapter.handle)
        tid = client.new_thread(prompt)
        complete = client.run_review(tid)
    except Exception as exc:
        error = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        if client is not None:
            client.close()
        if (out / 'RESULT_LOCK.json').exists():
            (out / 'RESULT_LOCK.json').rename(out / 'REVIEWER_RESULT_LOCK.json')
        key.put(out / 'EXECUTION.json', {'complete': complete, 'error': error,
                                         'original_attempt': str(old.relative_to(ROOT))})
        key.lock(out, 'COMPLETE' if complete else 'INCOMPLETE')
    if not complete:
        raise RuntimeError(f'isolated retry did not complete: {error}')
    return key.register(cid, phase, out)

if __name__ == '__main__':
    with phase_disk.original.live_slots('Q95'):
        main()
