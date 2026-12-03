"""One authorized retry of E02's terminal serverOverloaded verifier.

No prompt/protocol change. Reuse its completed summary, preserve failed attempt
and its full conservative reservation. The shared v2 lock and ledger apply.
"""
import sys,time
import run_v2 as R

SOURCE_LOCK='ac96b01b5f61e9fb5d7c472f05e5c402bdcb25529b720e7c307f467cf70f8835'
_attempt_path=R.attempt_path
_call=R.call
_put=R.put

def validate_source():
 old=R.RUNS/'E02/attempt_01'
 if R.sha(old/'RESULT_LOCK.json')!=SOURCE_LOCK:raise ValueError('retry source lock mismatch')
 lock=R.read(old/'RESULT_LOCK.json')
 if lock['status']!='CONFIRMED_SERVICE_FAILURE' or (old/'DIAGNOSIS.json').exists():raise ValueError('not a failed incomplete attempt')
 for rel,h in lock['files'].items():
  p=(old/rel).resolve()
  if not p.is_relative_to(old.resolve()) or p.is_symlink() or R.sha(p)!=h:raise ValueError('retry source changed')
 terminal=R.read(old/'call_01_verify/TERMINAL.json')['turn']
 if terminal['status']!='failed' or terminal.get('error',{}).get('codexErrorInfo')!='serverOverloaded':raise ValueError('no confirmed retryable terminal')
 summary_call=old/'call_00_summary'
 if R.read(summary_call/'TERMINAL.json')['turn']['status']!='completed':raise ValueError('summary not complete')
 threads=R.read(summary_call/'USAGE.json')['threads']
 if not threads or any(t['total'].get('totalTokens',0)<=0 for t in threads.values()):raise ValueError('summary usage absent')
 if sorted(p.name for p in old.glob('call_*'))!=['call_00_summary','call_01_verify']:raise ValueError('unexpected source calls')
 summary=R.read(summary_call/'OUTPUT.json')
 allowed={r['id'] for r in R.read(R.OUT/'inputs/E02/bundle.json')['records']}
 R.validate_summary(summary,allowed)
 return summary

def attempt_path(cid):
 return R.RUNS/'E02/attempt_02' if cid=='E02' else _attempt_path(cid)

def put(p,d):
 if p==attempt_path('E02')/'DELIVERY_INDEX.json':
  d=dict(d,images=[],inherited_source_image_count=len(d['images']),
         note='E02 terminal-overload retry: reuse completed source summary, no image redelivery; actual new calls begin with verifier.')
 return _put(p,d)

def call(a,name,prompt,items,allowed):
 if a==attempt_path('E02') and name=='call_00_summary':
  summary=validate_source()
  _put(a/'INHERITED_INTERMEDIATES.json',{'source':str((R.RUNS/'E02/attempt_01').relative_to(R.ROOT)),
       'lock_sha256':SOURCE_LOCK,'fields':['hierarchy'],
       'source_output':'call_00_summary/OUTPUT.json','retry_number':1,
       'reason':'confirmed terminal serverOverloaded on first verifier; no complete diagnosis',
       'original_attempt_cost_still_in_shared_ledger':True})
  return summary
 return _call(a,name,prompt,items,allowed)

def main():
 # R.main holds the existing exclusive lock during all claims and calls.
 validate_source()
 if not attempt_path('E02').exists():
  b=R.ledger()
  remaining=1+sum(not _attempt_path(c).exists() for c in R.ORDER if c not in ['E01','E02'])
  if b['integrity_errors'] or b['charged_including_reserves']+remaining*R.ENVELOPE>R.LIMIT:
   raise RuntimeError('retry plus remaining conservative envelopes do not fit')
 R.attempt_path=attempt_path;R.call=call;R.put=put
 if '--continue' not in sys.argv:sys.argv.append('--continue')
 R.main()

if __name__=='__main__':main()
