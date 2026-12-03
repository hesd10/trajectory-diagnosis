"""Queue the existing author matcher without overlapping the live AI controller."""
import contextlib
import pathlib
import sys
import time
import os
import matching as m

ENGINEERING=m.ROOT/'Reports/RoboCasa_Q25_Q48_20261104/engineering'
sys.path.insert(0,str(ENGINEERING))
import current_codex_entry_20261105 as cli
cli.install_cli_binding(sys.modules['common'])
AI_RUN=m.ROOT/'p1/runs/robocasa-keyprocess-q25q48-20261104'


def assert_ai_no_unknown_requests():
    for phase in ('reference','score'):
        for p in (AI_RUN/phase).glob('Q*/attempt*'):
            if not (p/'DISPATCH.json').exists():continue
            assert (p/'TERMINAL.json').exists(), 'Unknown AI in-flight request: '+str(p)
            assert m.read(p/'TERMINAL.json')['turn']['status'] in {'completed','failed','interrupted'},str(p)
            assert (p/'PROCESS_EXIT.json').exists() and m.read(p/'PROCESS_EXIT.json')['exited'] is True,str(p)


def main():
    m.w.verify_freeze();m.RUN.mkdir(parents=True,exist_ok=True)
    with m.w.review.exclusive(m.RUN/'queue.lock'):
        m.w.review.append(m.B/'QUEUE_EVENTS.jsonl',{'utc':m.now(),'status':'WAITING_FOR_AI_CONTROLLER_LOCK','pid':os.getpid(),'concurrency':1})
        print('QUEUED independent author matching; waiting for AI controller lock, no model dispatch yet.',flush=True)
        while True:
            lease=m.w.review.exclusive(AI_RUN/'controller.lock')
            try:lease.__enter__()
            except OSError as e:
                if e.errno not in (13,11,36):raise
                time.sleep(30)
                continue
            break
        try:
            assert_ai_no_unknown_requests()
            m.w.review.append(m.B/'QUEUE_EVENTS.jsonl',{'utc':m.now(),'status':'DISPATCH_ENABLED','pid':os.getpid(),'concurrency':1})
            m.run()
        finally:lease.__exit__(None,None,None)


if __name__=='__main__':main()
