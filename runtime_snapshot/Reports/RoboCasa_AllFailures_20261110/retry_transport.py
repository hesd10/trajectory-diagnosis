"""Bounded same-thread recovery of empty, confirmed generation service failures."""
import time
from common import *
import transport
RETRY_CODES={'serverOverloaded','httpConnectionFailed','responseStreamConnectionFailed','responseStreamDisconnected'}
def retryable(done):
 t=done.get('turn',{});code=(t.get('error') or {}).get('codexErrorInfo')
 if isinstance(code,dict):code=next((x for x in RETRY_CODES if x in code),None)
 return t.get('status')=='failed' and code in RETRY_CODES and not t.get('items')

class Client(transport.Client):
 def turn(self,tid,inputs,tool_handler=None,timeout_s=2400):
  for retry in range(3):
   done=super().turn(tid,inputs,tool_handler,timeout_s)
   if retry==2 or not retryable(done):return done
   # This is not an interruption or a quality retry; terminal already received.
   pre=self.rpc('thread/read',{'threadId':tid,'includeTurns':False})
   turns=self.rpc('thread/turns/list',{'threadId':tid,'limit':2,'sortDirection':'desc','itemsView':'notLoaded'})
   assert pre['thread']['id']==tid and pre['thread']['status']['type'] in ['idle','notLoaded'],'Unknown/in-flight Thread; no redispatch'
   assert turns['data'][0]['id']==done['turn']['id'] and turns['data'][0]['status']=='failed','Latest request changed; no redispatch'
   put(self.output/f"RETRY_{done['turn']['id']}.json",{'thread':tid,'terminal_turn':done['turn']['id'],'reason':done['turn']['error'],'policy':'confirmed empty service failure, same unchanged input; max 2 retries per original stage','backoff_s':[60,180][retry],'utc':now()})
   time.sleep([60,180][retry])
  raise AssertionError('unreachable')

def install():
 import pilot,generate_baseline
 pilot.Client=Client;generate_baseline.Client=Client
