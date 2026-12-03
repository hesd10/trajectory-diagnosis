"""Original RPent CLI plus input receipts and the previously used env startup wait."""
import functools
import hashlib
import json
import os
from pathlib import Path
import sys
sys.dont_write_bytecode = True

def new(path, value):
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)

def main():
    job = json.loads(Path(os.environ['UNSEEN_JOB']).read_text())
    audit = Path(job['audit']); audit.mkdir(exist_ok=False)
    from rpent.planner.codex import CodexPlanner
    import rpent.robots.runtime as runtime
    original_wait = runtime.wait_for_ready
    def wait(client, *, timeout_s=300.0, poll_interval_s=.5, daemon=None):
        if daemon is not None and daemon.name == 'env_server':
            assert timeout_s == 120.0
            timeout_s = 300.0
        return original_wait(client, timeout_s=timeout_s, poll_interval_s=poll_interval_s, daemon=daemon)
    runtime.wait_for_ready = wait
    original = CodexPlanner.solve
    @functools.wraps(original)
    def solve(self, *, system_prompt, user_message, toolkit, max_turns, **kw):
        assert self._model == 'gpt-6-astra'
        assert str(getattr(self._turn_options['effort'], 'value', self._turn_options['effort'])) == 'low'
        assert max_turns == 100 and self._timeout_s == job['planner_timeout_s']
        assert not self._base_url and not self._api_key
        assert str(Path(self._output_dir).resolve()) == job['episode']
        assert kw.get('input_queue') is None and kw.get('dashboard_interaction') is None
        hashes = {}
        for name, text in [('system.txt', system_prompt), ('user.txt', user_message)]:
            data = text.encode('utf-8')
            with (audit/name).open('xb') as f: f.write(data)
            hashes[name] = hashlib.sha256(data).hexdigest()
        new(audit/'tools.json', toolkit.get_tools_spec())
        new(audit/'INPUT_RECEIPT.json', {'model': self._model, 'effort':'low', 'max_turns':max_turns, 'timeout_s':self._timeout_s, 'hashes':hashes, 'prompt_transformations':[]})
        ep = Path(job['episode'])
        initial = json.loads((ep/'states.json').read_text())['steps'][0]
        assert initial['step_idx'] == 0
        new(audit/'INITIAL_STATE.json', {'task':job['task'], 'seed':job['seed'], 'original_step':initial, 'images': {c:hashlib.sha256((ep/c/'00.png').read_bytes()).hexdigest() for c in ['agentview.png','navview.png','wrist.png']}})
        p = toolkit._primitives
        new(audit/'READY.json', {'pid':os.getpid(), 'gpu':os.environ['CUDA_VISIBLE_DEVICES'], 'env_endpoint':p.env._client._base_url, 'vla_endpoint':p._rldx._vla_client._client._base_url, 'vla_session':p._rldx._vla_client._client._session_id})
        return original(self, system_prompt=system_prompt, user_message=user_message, toolkit=toolkit, max_turns=max_turns, **kw)
    CodexPlanner.solve = solve
    from rpent.cli.main import main as cli
    try: return cli()
    finally:
        CodexPlanner.solve = original
        runtime.wait_for_ready = original_wait

if __name__ == '__main__': raise SystemExit(main())
