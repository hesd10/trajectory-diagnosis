"""Bounded collection of the authorized stage 1: 96 slots of 288 registered slots. No retry of a claimed slot."""
import concurrent.futures
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

R = Path('<ROBOT_ROOT>')
D = R/'p2_exploration/v21_id_ood_stage1_20261120'
AUTH = R/'state/unseen-validation-20261118-auth-20261119/auth.json'
sys.path.insert(0, str(R/'scripts'))
import run_formal_baseline as base
from robots.robocasa.memory import selection_errors
RUN_ID = 'v21-id-ood-stage1-20261120'

def new(p, value):
    with p.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2); f.flush(); os.fsync(f.fileno())

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def validate_scope(plan):
    assert plan['authorized_stage']==1 and plan['max_authorized_slots']==96
    assert len(plan['slots'])==288 and len(plan['tasks'])==48
    assert len({t['task'] for t in plan['tasks']})==48
    assert len({(j['task'],j['environment_split'],j['seed']) for j in plan['slots']})==288
    assert [j['slot_id'] for j in plan['slots']]==['S%03d'%i for i in range(1,289)]
    for stage in (1,2,3):
        jobs=[j for j in plan['slots'] if j['stage']==stage]
        assert len(jobs)==96
        for task in plan['tasks']:
            rows=[j for j in jobs if j['task']==task['task']]
            assert [j['seed'] for j in rows]==task['seed_groups'][str(stage)]
            assert len(rows)==2 and all(j['group']==task['group'] and j['stratum']==task['stratum'] and j['evaluation_split']==task['evaluation_split'] and j['environment_split']=='target' and j['planner_timeout_s']==(1800 if task['stratum']=='atomic' else 3600) for j in rows)
    assert plan['resource_policy']['workers']==2 and plan['resource_policy']['gpus']==[6,7]
    for group in ('ID','OOD'):
        for stratum in ('atomic','composite_seen','composite_unseen'):
            assert sum(t['group']==group and t['stratum']==stratum for t in plan['tasks'])==8

def authorized_jobs(plan):
    validate_scope(plan)
    return [j for j in plan['slots'] if j['stage']==1]

def check_freeze():
    lock=json.loads((D/'COLLECTION_FREEZE.json').read_text())
    for rel, expected in lock['files'].items():
        assert sha(D/rel)==expected, 'Changed launch file: '+rel
    for rel,expected in lock['remote_sources'].items():
        assert sha(R/rel)==expected, 'Changed runtime dependency: '+rel
    plan=json.loads((D/'DESIGN_FREEZE.json').read_text())
    assert plan['parent_commit']=='d257cb3f20c937c379c1814f5071dbc2a79cc853'
    validate_scope(plan)
    for task in plan['tasks']:
        assert sha(Path(task['source']))==task['source_sha256']
        for rel,expected in task['memory_hashes'].items():
            assert sha(R/'memory/snapshot/robocasa'/rel)==expected
    assert base.git(R/'upstream/RPent','rev-parse','HEAD')==plan['parent_commit']
    assert sha(R/'memory/snapshot/robocasa/global/GLOBAL_MEMORY.md')=='6618788d29078dac9cd5fdff749708a1cdbc338cc6cddbc76fc0e54acc730e56'
    assert AUTH.is_file() and AUTH.stat().st_mode&0o777==0o600
    return plan

def resources(gpu):
    assert gpu in (6,7), 'Protected or unauthorized GPU'
    rows=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.free','--format=csv,noheader,nounits'],text=True)
    info={int(a.strip()):(b.strip(),int(c.strip())) for a,b,c in (row.split(',') for row in rows.splitlines())}
    # Refuse dispatch if this project now sees GPU 6/7 in any protected process.
    for p in Path('/proc').iterdir():
        if not p.name.isdigit():continue
        try:
            cmd=(p/'cmdline').read_bytes()
            if b'two_robot_benchmark' not in cmd:continue
            env=(p/'environ').read_bytes().split(b'\0')
            selection=next((x.split(b'=',1)[1].decode() for x in env if x.startswith(b'CUDA_VISIBLE_DEVICES=')),None)
            if selection is None: continue # CPU-only helpers have no GPU setting.
            ids={x.strip() for x in selection.split(',')}
            assert not ids.intersection({'6','7',info[6][0],info[7][0]}), 'Protected project moved onto candidate GPUs'
        except (FileNotFoundError, ProcessLookupError):continue
    assert info[gpu][1]>35000, 'Insufficient free VRAM before start'
    return {'gpu':gpu,'free_mib':info[gpu][1],'gpu_uuid':info[gpu][0],'time':time.time()}

def worker_env(worker,gpu):
    env=dict(os.environ)
    assert not any(k.startswith(('O5_','P21_','PHYSICS_')) for k in env), 'Inherited intervention environment'
    worker.mkdir(parents=True,exist_ok=False)
    auth_home=worker/'codex';auth_home.mkdir(mode=0o700)
    shutil.copyfile(AUTH,auth_home/'auth.json');(auth_home/'auth.json').chmod(0o600)
    assignments={'TMPDIR':'tmp','XDG_CACHE_HOME':'cache/xdg','XDG_CONFIG_HOME':'config','XDG_DATA_HOME':'data','TORCH_HOME':'cache/torch','TORCH_EXTENSIONS_DIR':'cache/torch-extensions','NUMBA_CACHE_DIR':'cache/numba','MPLCONFIGDIR':'cache/matplotlib','CUDA_CACHE_PATH':'cache/cuda','__GL_SHADER_DISK_CACHE_PATH':'cache/nvidia','HF_HOME':'cache/huggingface','HF_HUB_CACHE':'cache/huggingface/hub'}
    for key,rel in assignments.items():
        p=worker/rel;p.mkdir(parents=True,exist_ok=True);env[key]=str(p)
    import run_worker_smoke
    rel=Path('models--RLWRLD--RLDX-1-VLM/snapshots')/run_worker_smoke.SUPPORT_REVISION
    source=R/'cache/huggingface/hub'/rel
    assert source.is_dir()
    target=Path(env['HF_HUB_CACHE'])/rel;target.parent.mkdir(parents=True);target.symlink_to(source,target_is_directory=True)
    env.update(CODEX_HOME=str(auth_home),CUDA_VISIBLE_DEVICES=str(gpu),MUJOCO_EGL_DEVICE_ID=str(gpu),MUJOCO_GL='egl',PYOPENGL_PLATFORM='egl',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',RLDX_MAX_CHUNKS='40',RLDX_SETTLE_PATIENCE='999',RLDX_ACTION_STEPS_PER_CHUNK='8',PYTHONUNBUFFERED='1',PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(R/'upstream/RPent'))
    env['UNSEEN_JOB']=str(D/'jobs'/worker.name/'JOB.json')
    return env

def layout(plan,job,slot):
    return job['label'],Path(job['worker']),Path(job['episode'])

def command_for(plan,job,slot):
    assert job['stage']==1, 'Stage 2/3 not authorized'
    return [sys.executable,'-B',str(D/'entry_vla_wait900.py'),'--robot','robocasa','--task-name',job['task'],'--split','target','--seed',str(job['seed']),'--vla-model-path',str(R/'checkpoints/rldx-1-ft-rc365'),'--cuda-device',str(slot.gpu),'--planner','codex','--model','gpt-6-astra','--reasoning-effort','low','--max-turns','100','--planner-timeout-s',str(job['planner_timeout_s']),'--memory-profile','local','--memory-dir',str(R/'memory/snapshot/robocasa'),'--output-dir',job['episode']]

def validate_cell(episode,job):
    # The upstream result writer correctly emits null Target50 membership for
    # these tasks. Keep raw result unchanged; validate identical runtime rules.
    result=json.loads((episode/'result.json').read_text())
    expected={'schema_version':'1.1','protocol_id':('robocasa-harness-vla-v2' if job['evaluation_split'] is not None else None),'evaluation_split':job['evaluation_split'],'task_name':job['task'],'environment_split':'target','seed':job['seed'],'success_source':'state.success'}
    for k,v in expected.items():assert result.get(k)==v, 'Result field: '+k
    assert result.get('valid') is True
    assert type(result['success']) is bool
    assert result['termination_reason'] in {'completed','planner_timeout'}
    assert result['planner']=={'backend':'codex','model':'gpt-6-astra','reasoning_effort':'low','max_turns':100}
    assert result['runtime']=={'cell_timeout_seconds':job['planner_timeout_s'],'rldx_max_chunks':40,'rldx_settle_patience':999,'rldx_action_steps_per_chunk':8}
    memory=result.get('memory',{})
    assert memory.get('policy')=='task-global' and memory.get('audit_status')=='ok'
    assert not selection_errors(memory,job['task'],'target')
    task=next(t for t in json.loads((D/'DESIGN_FREEZE.json').read_text())['tasks'] if t['task']==job['task'])
    assert memory.get('selected_files')==task['memory_selection']['selected_files']
    reads=memory.get('read_files');assert isinstance(reads,list) and all(isinstance(x,str) for x in reads)
    assert reads==sorted(set(reads)) and all(x in memory['selected_files'] for x in reads)

def main():
    os.umask(0o077)
    D.mkdir(parents=True,exist_ok=True)
    with (D/'CONTROLLER.lock').open('a+') as owner:
        fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        plan=check_freeze()
        for directory in ['jobs','workers','episodes']:(D/directory).mkdir(exist_ok=True)
        for existing in (D/'jobs').iterdir():
            if (existing/'CLAIM.json').exists() and not (existing/'TERMINAL.json').exists():
                raise RuntimeError('Unresolved prior attempt: '+existing.name)
        base.layout=layout;base.worker_env=worker_env;base.command_for=command_for;base.validate_cell=validate_cell
        seen=set();guard=threading.Lock()
        for p in (D/'jobs').glob('*/TERMINAL.json'):
            t=json.loads(p.read_text());seen.update(t.get('outcome',{}).get('acceptance',{}).get('observed_codex_threads',[]))
        pending=[j for j in authorized_jobs(plan) if not (D/'jobs'/j['slot_id']/'CLAIM.json').exists()]
        journal=D/'EVENTS.jsonl'
        # Same validated two-GPU isolation; stage filtering is enforced below.
        stop=False;active={};available=[6,7]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            while pending or active:
                while pending and available and not stop and not (D/'HOLD_NEW_DISPATCH').exists():
                    j=dict(pending.pop(0));gpu=available.pop(0)
                    resources_receipt=resources(gpu)
                    unit=D/'jobs'/j['slot_id'];unit.mkdir(exist_ok=False)
                    j.update(label=RUN_ID+'-'+j['slot_id'],worker=str(D/'workers'/j['slot_id']),episode=str(D/'episodes'/j['slot_id']),audit=str(unit/'audit'))
                    new(unit/'JOB.json',j)
                    new(unit/'CLAIM.json',{'controller_pid':os.getpid(),'gpu':gpu,'time':time.time(),'resource_check':resources_receipt})
                    f=pool.submit(base.execute_job,{'run_id':RUN_ID},j,SimpleNamespace(index=gpu-6,gpu=gpu),journal,seen,guard)
                    active[f]=(j,gpu)
                if not active:break
                done,_=concurrent.futures.wait(active,timeout=5,return_when=concurrent.futures.FIRST_COMPLETED)
                for f in done:
                    j,gpu=active.pop(f);unit=D/'jobs'/j['slot_id']
                    try:
                        outcome=f.result()
                        remaining=base.live_worker_pids(Path(j['worker']))
                        if remaining:raise RuntimeError('Worker descendants still live')
                        new(unit/'TERMINAL.json',{'time':time.time(),'outcome':outcome,'processes_exited':True})
                        if not outcome.get('acceptance',{}).get('accepted'):stop=True
                    except Exception as e:
                        new(unit/'LOCAL_ERROR.json',{'type':type(e).__name__,'message':str(e)[:300]})
                        stop=True # CLAIM remains unresolved; do not redispatch.
                    available.append(gpu)
        new(D/('CONTROLLER_EXIT_%d.json'%int(time.time())),{'pid':os.getpid(),'time':time.time(),'paused_on_issue':stop,'remaining_unclaimed':sum(not (D/'jobs'/j['slot_id']/'CLAIM.json').exists() for j in authorized_jobs(plan))})

if __name__=='__main__':main()
