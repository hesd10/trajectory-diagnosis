"""Expose actual provider errors to the existing stop-new-dispatch rule."""
from pathlib import Path
import json
def check_service_failure(out):
 out=Path(out)
 read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
 terminals=[]
 if (out/'TERMINAL.json').exists():terminals.append(read(out/'TERMINAL.json'))
 if (out/'EXECUTION.json').exists():terminals+=list(read(out/'EXECUTION.json').get('confirmed_turn_terminals',{}).values())
 for t in terminals:
  turn=t.get('turn',{})
  if turn.get('status')!='failed':continue
  error=turn.get('error') or {};code=error.get('codexErrorInfo');msg=str(error.get('message','')).lower()
  if code=='usageLimitExceeded':raise RuntimeError('usageLimitExceeded: current provider terminal; preserve attempt and pause new dispatch')
  if code=='unauthorized' or '401' in msg or 'invalid_jwt' in msg:raise RuntimeError('401 authentication failure: current provider terminal; preserve attempt')
  if 'model_not_found' in msg or 'model is not supported' in msg:raise RuntimeError('Model/effort mismatch: provider reports unavailable frozen model')
