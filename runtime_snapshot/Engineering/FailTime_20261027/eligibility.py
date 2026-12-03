"""Execution completion and protocol eligibility are different, immutable facts.

Read only locked source logs. Never change a result lock or authorize a rerun.
The derived finding is auditable by source hash and line; it is not human acceptance.
"""
from common import *

FORBIDDEN_ITEMS = frozenset({'subAgentActivity', 'collabAgentToolCall',
    'commandExecution', 'mcpToolCall', 'webSearch', 'fileChange'})

def protocol_eligibility(attempt):
    lock = read(attempt/'RESULT_LOCK.json')
    findings = []
    log = attempt/'transport/app_server.jsonl'
    if log.exists():
        with log.open(encoding='utf8') as f:
            for line_no, line in enumerate(f, 1):
                try:
                    message = json.loads(line).get('message', {})
                except json.JSONDecodeError:
                    findings.append({'line':line_no, 'reason':'unparseable_transport_record'})
                    continue
                item = message.get('params', {}).get('item', {})
                if item.get('type') in FORBIDDEN_ITEMS:
                    findings.append({'line':line_no, 'reason':item['type']})
    elif lock['status']=='COMPLETE':
        findings.append({'reason':'missing_transport_log'})
    return {'execution_status':lock['status'],
        'protocol_valid':lock['status']=='COMPLETE' and not findings,
        'protocol_status':'VIOLATION' if findings else ('ELIGIBLE' if lock['status']=='COMPLETE' else 'NOT_COMPLETE'),
        'findings':findings, 'result_lock_sha256':sha(attempt/'RESULT_LOCK.json'),
        'transport_sha256':sha(log) if log.exists() else None,
        'human_accepted':False}

def proven_no_dispatch(attempt):
    """A saved empty Thread is not a model request. Contradictory logs fail closed."""
    if list(attempt.glob('transport/DISPATCH_*.json')):
        return False
    thread = attempt/'transport/thread_start.json'
    if thread.exists() and read(thread).get('thread', {}).get('turns') != []:
        return False
    if list(attempt.glob('*_turn.json')) or list(attempt.glob('transport/turn_completed_*.json')):
        return False
    log = attempt/'transport/app_server.jsonl'
    if log.exists():
        with log.open(encoding='utf8') as f:
            for line in f:
                try:
                    m = json.loads(line).get('message', {})
                except json.JSONDecodeError:
                    return False
                if m.get('method') in {'turn/start','turn/started','turn/completed','thread/tokenUsage/updated'}:
                    return False
    usage = attempt/'USAGE.json'
    if usage.exists():
        u = read(usage)
        if u.get('turns_started',0) or u.get('threads'):
            return False
    return True
