"""Bind the pre-dispatch corrected export without overwriting the initial freeze."""
from pathlib import Path
import launch


def assert_ai_no_unknown_requests():
    m=launch.m
    for phase in ('reference','score'):
        for p in (launch.AI_RUN/phase).glob('Q*/attempt*'):
            if not (p/'DISPATCH.json').exists():continue
            for name in ('TURN.json','TERMINAL.json','PROCESS_EXIT.json'):
                assert (p/name).exists(), 'Unresolved AI request receipt: '+str(p/name)
            dispatch=m.read(p/'DISPATCH.json')
            turn=m.read(p/'TURN.json')
            terminal=m.read(p/'TERMINAL.json')
            thread=dispatch.get('thread')
            turn_id=turn.get('turnId')
            assert thread and thread==turn.get('threadId')==terminal.get('threadId'), 'AI thread identity mismatch: '+str(p)
            assert turn_id and turn_id==terminal.get('turn',{}).get('id'), 'AI turn identity mismatch: '+str(p)
            assert terminal['turn']['status'] in {'completed','failed','interrupted'}, 'AI request not terminal: '+str(p)
            assert m.read(p/'PROCESS_EXIT.json').get('exited') is True, 'AI process not confirmed exited: '+str(p)


def main():
    m=launch.m
    receipt=m.read(m.B/'EXPORT_ADAPTATION.json')
    for relative,h in receipt['files'].items():
        assert m.sha(m.B/relative)==h,'Export binding changed: '+relative
    original=m.module
    exporters=[]
    def module(name,path):
        if Path(path)==m.B/'summarize.py':
            result=original(name,m.B/'summarize_v2.py')
            exporters.append(result)
            return result
        return original(name,path)
    m.module=module
    launch.assert_ai_no_unknown_requests=assert_ai_no_unknown_requests
    launch.main()
    if exporters and not (m.B/'PACKAGE_VALIDATION.json').exists():
        exporters[-1].package()


if __name__=='__main__':main()
