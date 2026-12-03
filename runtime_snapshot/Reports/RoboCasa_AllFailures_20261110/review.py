"""One fresh official subscription reviewer per paired execution; read-only case tools.
No inherited audit code, token caps, model judges on judges, or diagnostic regeneration.
"""
import base64,collections,contextlib,datetime,hashlib,json,math,msvcrt,pathlib,queue,sys,time
sys.dont_write_bytecode=True
BASE=pathlib.Path(__file__).resolve().parent;ROOT=BASE.parents[1]
sys.path.insert(0,str(ROOT/'p1/code'))
from s1_subscription_transport import OfficialCodex
from common import read,sha,put,write,now
FEATURES={k:False for k in ('multi_agent','multi_agent_v2','multi_agent_v2_dynamic_tools','code_mode','code_mode_host','code_mode_only','shell_tool','unified_exec','view_image','apps','plugins','browser_use','browser_use_external','computer_use','memories','goals','hooks','image_generation','skill_search','skill_mcp_dependency_install','remote_plugin','tool_suggest','unbounded_connection_retries','sleep_tool')}
FORBIDDEN={'subAgentActivity','collabAgentToolCall','commandExecution','mcpToolCall','webSearch','fileChange'}
def append(p,d):
 with p.open('a',encoding='utf-8') as f:f.write(json.dumps(d,ensure_ascii=False)+'\n')
def text(x):return {'type':'inputText','text':x if isinstance(x,str) else json.dumps(x,ensure_ascii=False)}
@contextlib.contextmanager
def exclusive(p):
 with p.open('a+b') as f:
  if not f.tell():f.write(b'0');f.flush()
  f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
  try:yield
  finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

SPEC={'name':'case_evidence','description':'Read-only files and original video for this execution only. list_files returns paths and lengths. read_text returns exact character ranges with line location; continue ranges to read complete files. search_text finds literal text with nearby context. read_records resolves R IDs or historical E IDs from evidence_records.json, including original locator and payload. view_images accepts PNG paths or R/E record IDs and returns original pixels. video_info returns original FPS/length. video_frames accepts original frame indexes and decodes existing video (review-time access, not original method investigation). No other workspace or network access.',
 'inputSchema':{'type':'object','properties':{'operation':{'type':'string','enum':['list_files','read_text','search_text','read_records','view_images','video_info','video_frames']},'path':{'type':'string'},'offset':{'type':'integer','minimum':0,'description':'Required for read_text. Use 0 for first page, then prior end for the next page. Never omit.'},'length':{'type':'integer','minimum':1,'maximum':24000},'query':{'type':'string'},'ids':{'type':'array','items':{'type':'string'}},'frames':{'type':'array','items':{'type':'integer','minimum':0}}},'required':['operation'],'additionalProperties':False}}

class Evidence:
 def __init__(self,case,out,video,hashes):
  self.case=case.resolve();self.out=out;self.video=video;self.hashes={pathlib.Path(k).as_posix():v for k,v in hashes.items()}
  self.records=read(case/'evidence_records.json');self.byid={}
  for x in self.records:
   self.byid[x['id']]=x
   if x.get('historical_evidence_id'):self.byid[x['historical_evidence_id']]=x
  (out/'delivered_images').mkdir()
 def path(self,s):
  s=pathlib.Path(s).as_posix()
  if s not in self.hashes:raise ValueError('Not a file in this execution allowlist')
  p=(self.case/s).resolve()
  if not p.is_relative_to(self.case) or p.is_symlink() or sha(p)!=self.hashes[s]:raise ValueError('Source identity/integrity mismatch')
  return p
 def image(self,p,origin):
  data=p.read_bytes();digest=hashlib.sha256(data).hexdigest();dest=self.out/'delivered_images'/f'{digest}.png'
  if not dest.exists():dest.write_bytes(data)
  append(self.out/'IMAGE_ACCESS.jsonl',{'at':now(),'origin':origin,'sha256':digest,'saved':str(dest.relative_to(self.out))})
  return [text({'image_source':origin,'sha256':digest}),{'type':'inputImage','imageUrl':'data:image/png;base64,'+base64.b64encode(data).decode()}]
 def handle(self,params):
  args=params.get('arguments',{});args=json.loads(args) if isinstance(args,str) else args
  stamp={'at':now(),'tool':params.get('tool'),'arguments':args}
  try:
   if params.get('tool')!='case_evidence':raise ValueError('Unregistered tool')
   op=args['operation'];items=[]
   if op=='list_files':
    items=[text([{'path':k,'bytes':(self.case/k).stat().st_size} for k in self.hashes if not args.get('path') or k.startswith(args['path'])])]
   elif op in {'read_text','search_text'}:
    p=self.path(args['path'])
    if p.suffix not in {'.txt','.json','.jsonl','.md'}:raise ValueError('Not a text file')
    if op=='read_text' and ('offset' not in args or 'length' not in args):raise ValueError('read_text requires explicit offset and length. First page: offset=0,length=16000; continue with returned end. No read was performed.')
    s=p.read_text(encoding='utf-8-sig');offset=args.get('offset',0);length=args.get('length',16000)
    if not isinstance(offset,int) or offset<0 or not isinstance(length,int) or not 1<=length<=24000:raise ValueError('Invalid text range')
    if op=='read_text':items=[text({'path':args['path'],'sha256':sha(p),'offset':offset,'end':min(offset+length,len(s)),'total_chars':len(s),'line_start':s[:offset].count('\n')+1,'next_offset':min(offset+length,len(s)),'eof':offset+length>=len(s),'text':s[offset:offset+length]})]
    else:
     query=args['query'];positions=[];start=offset
     if not query:raise ValueError('Empty query')
     for _ in range(30):
      index=s.find(query,start)
      if index<0:break
      positions.append({'offset':index,'line':s[:index].count('\n')+1,'context':s[max(0,index-350):index+len(query)+600]});start=index+len(query)
     items=[text({'path':args['path'],'matches':positions,'next_offset':start,'total_chars':len(s),'more_matches':s.find(query,start)>=0})]
   elif op in {'read_records','view_images'}:
    ids=args['ids']
    if len(ids)>12:raise ValueError('Split evidence delivery into at most 12 IDs per tool call; no total access limit')
    for key in ids:
     rec=self.byid.get(key)
     if op=='read_records':
      if not rec:raise ValueError('Unknown evidence ID')
      items.append(text(rec))
     else:
      path=rec.get('image') if rec else key
      if not path:raise ValueError('Record has no image')
      p=self.path(path)
      if p.suffix.lower()!='.png':raise ValueError('Expected PNG')
      items+=self.image(p,rec if rec else {'path':path})
   elif op in {'video_info','video_frames'}:
    import cv2
    p=pathlib.Path(self.video['source'])
    if sha(p)!=self.video['sha256']:raise ValueError('Video identity changed')
    cap=cv2.VideoCapture(str(p))
    try:
     fps=cap.get(cv2.CAP_PROP_FPS);count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
     if not cap.isOpened() or not fps>0:raise ValueError('Video unavailable')
     if op=='video_info':items=[text({'fps':fps,'frame_count':count,'video_sha256':self.video['sha256'],'time_domain':'video_presentation_seconds','exact_trace_mapping':'UNKNOWN'})]
     else:
      frames=args['frames']
      if len(frames)>12:raise ValueError('At most 12 frames per delivery; no total access limit')
      for index in frames:
       if not isinstance(index,int) or not 0<=index<count:raise ValueError('Frame outside recorded video')
       if not cap.set(cv2.CAP_PROP_POS_FRAMES,index):raise ValueError('Video seek failed; no frame assigned')
       before=cap.get(cv2.CAP_PROP_POS_FRAMES)
       if abs(before-index)>0.01:raise ValueError('Video seek position mismatch')
       ok,frame=cap.read();after=cap.get(cv2.CAP_PROP_POS_FRAMES)
       if not ok:raise ValueError('Cannot decode requested frame')
       if abs(after-(index+1))>0.01:raise ValueError('Decoded frame position mismatch')
       ok,png=cv2.imencode('.png',frame)
       if not ok:raise ValueError('PNG encoding failed')
       data=png.tobytes();digest=hashlib.sha256(data).hexdigest();target=self.out/'delivered_images'/f'{digest}.png'
       if not target.exists():target.write_bytes(data)
       items+=self.image(target,{'video_sha256':self.video['sha256'],'frame_index':index,'decoded_position_after':after,'time_s':index/fps,'purpose':'independent review; not original diagnosis access'})
    finally:cap.release()
   else:raise ValueError('Unknown operation')
   stamp['success']=True;append(self.out/'ACCESS.jsonl',stamp);return {'success':True,'contentItems':items}
  except Exception as e:
   stamp.update(success=False,error=str(e));append(self.out/'ACCESS.jsonl',stamp)
   return {'success':False,'contentItems':[text({'error':str(e)})]}

class Reviewer(OfficialCodex):
 def __init__(self,out,cwd,handler):
  self.terminal=None;self.active=None;self.last_progress=time.monotonic();self.handler=handler;self.chunks=collections.defaultdict(list)
  super().__init__(out,cwd)
  put(out/'PROCESS.json',{'pid':self.proc.pid,'utc':now(),'token_policy':'ACCOUNTING_ONLY'})
 def record(self,direction,obj):
  # Store pixels once, preserve exact bytes and logical message digest without huge base64 logs.
  def packed(x):
   if isinstance(x,dict):return {k:packed(v) for k,v in x.items()}
   if isinstance(x,list):return [packed(v) for v in x]
   if isinstance(x,str) and x.startswith('data:image/png;base64,'):
    data=base64.b64decode(x.split(',',1)[1]);h=hashlib.sha256(data).hexdigest();p=self.output/'delivered_images'/f'{h}.png'
    if not p.exists() or sha(p)!=h:raise ValueError('Delivered pixels not preserved')
    return {'image_file':str(p.relative_to(self.output)),'sha256':h,'original_url_sha256':hashlib.sha256(x.encode()).hexdigest()}
   return x
  self.log.write(json.dumps({'elapsed_s':time.monotonic()-self.started,'direction':direction,'message':packed(obj)},ensure_ascii=False)+'\n');self.log.flush()
  if direction=='receive':
   m=obj.get('method','');p=obj.get('params',{})
   if m.startswith('item/') or m in {'turn/started','turn/completed'}:self.last_progress=time.monotonic()
   if m=='turn/started':
    self.active=p['turn']['id']
    if not (self.output/'TURN.json').exists():put(self.output/'TURN.json',{'threadId':p['threadId'],'turnId':self.active})
   if m=='turn/completed':
    self.terminal=p
    if not (self.output/'TERMINAL.json').exists():put(self.output/'TERMINAL.json',p)
   if m=='item/agentMessage/delta':
    self.chunks[p['itemId']].append(p['delta']);append(self.output/'STREAM.jsonl',p)
   if m=='thread/tokenUsage/updated':append(self.output/'USAGE_EVENTS.jsonl',p)
 def receive(self,timeout=1,private=False):
  obj=super().receive(timeout,private)
  if obj.get('method')=='model/rerouted' or obj.get('params',{}).get('item',{}).get('type') in FORBIDDEN:raise RuntimeError('ISOLATION_VIOLATION')
  return obj
 def new_thread(self,prompt):
  result=self.rpc('thread/start',{'model':'gpt-6-astra','modelProvider':'openai','allowProviderModelFallback':False,'cwd':str(self.cwd),'environments':[],'runtimeWorkspaceRoots':[],'selectedCapabilityRoots':[],'ephemeral':False,'dynamicTools':[SPEC],'baseInstructions':prompt,'developerInstructions':'','approvalPolicy':'never','approvalsReviewer':'user','sandbox':'read-only','config':{'model_reasoning_effort':'xhigh','features':FEATURES,'agents':{'max_depth':0,'max_concurrent_threads_per_session':1},'project_doc_max_bytes':0,'memories':{'use_memories':False,'generate_memories':False}},'experimentalRawEvents':False})
  put(self.output/'thread_start.json',result);thread=result['thread'];policy=read(BASE/'ISOLATION_POLICY.json')
  if result['model']!='gpt-6-astra' or result['reasoningEffort']!='xhigh':raise RuntimeError('Model/effort mismatch')
  if thread.get('forkedFromId') or thread.get('parentThreadId') or thread.get('turns')!=[]:raise RuntimeError('Inherited conversation')
  if result.get('instructionSources')!=[policy['global_agents_path']] or sha(pathlib.Path(policy['global_agents_path']))!=policy['global_agents_sha256']:raise RuntimeError('Instruction sources changed')
  if result.get('runtimeWorkspaceRoots')!=[] or thread.get('environments')!=[] or result.get('approvalPolicy')!='never' or result.get('sandbox')!={'type':'readOnly','networkAccess':False}:raise RuntimeError('Unexpected environment')
  effective=self.rpc('experimentalFeature/list',{'threadId':thread['id'],'limit':500});put(self.output/'EFFECTIVE_FEATURES.json',effective)
  actual={x['name']:x['enabled'] for x in effective['data']}
  if effective.get('nextCursor') or any(actual.get(k) is not False for k in set(FEATURES)-{'unified_exec'}):raise RuntimeError('Unexpected capability')
  put(self.output/'ISOLATION_RECEIPT.json',{'thread':thread['id'],'fresh_nonforked':True,'instructions':result['instructionSources'],'only_dynamic_tool':SPEC['name'],'model':result['model'],'effort':result['reasoningEffort'],'memory_disabled':True,'limitations':'Generic global engineering rules disclosed. Provider hidden system instructions/training not observable; structural method identity may remain inferable.'})
  return thread['id']
 def run_review(self,tid):
  put(self.output/'DISPATCH.json',{'thread':tid,'utc':now(),'token_limits_enabled':False,'limit':None})
  reason=None
  try:
   initial=(self.cwd/'README.md').read_text(encoding='utf-8')+'\n\n'+(self.cwd/'INITIAL.txt').read_text(encoding='utf-8')
   reply=self.rpc('turn/start',{'threadId':tid,'input':[{'type':'text','text':initial}],'model':'gpt-6-astra','effort':'xhigh','environments':[]})
   self.active=reply['turn']['id'];self.last_progress=time.monotonic()
   while not self.terminal:
    if time.monotonic()-self.last_progress>1800:raise TimeoutError('No observable item progress for 1800 seconds')
    try:obj=self.events.pop(0) if self.events else self.receive()
    except queue.Empty:
     if self.proc.poll() is not None:raise RuntimeError('App server exited')
     continue
    if 'id' in obj and 'method' in obj:
     if obj['method']!='item/tool/call':
      self.send({'id':obj['id'],'error':{'code':-32601,'message':'Only case-local read-only evidence permitted'}});raise RuntimeError('Unapproved callback')
     self.send({'id':obj['id'],'result':self.handler(obj['params'])})
  except Exception as e:
   reason=type(e).__name__+': '+str(e)
   if not self.terminal and self.active:
    put(self.output/'INTERRUPT.json',{'reason':reason,'token_trigger':False,'turn':self.active})
    try:self.rpc('turn/interrupt',{'threadId':tid,'turnId':self.active})
    except Exception:pass
    end=time.monotonic()+45
    while not self.terminal and time.monotonic()<end:
     try:self.receive()
     except queue.Empty:continue
     except Exception:break
  try:put(self.output/'READBACK.json',self.rpc('thread/read',{'threadId':tid,'includeTurns':False}))
  except Exception as e:put(self.output/'READBACK_ERROR.json',{'error':str(e)})
  put(self.output/'USAGE.json',{'threads':self.usage,'accounting_only':True,'missing_receipt':not bool(self.usage),'actual_total_tokens':sum(x['total']['totalTokens'] for x in self.usage.values()) if self.usage else None})
  if self.terminal and (self.terminal['threadId']!=tid or self.terminal['turn']['id']!=self.active):raise RuntimeError('Terminal identity mismatch')
  messages=[i for i in (self.terminal or {}).get('turn',{}).get('items',[]) if i.get('type')=='agentMessage']
  finals=[i['text'] for i in messages if i.get('phase')=='final_answer']
  raw='\n\n'.join(finals or [i.get('text','') for i in messages] or [''.join(v) for v in self.chunks.values()])
  write(self.output/'RAW_REVIEW.md',raw)
  status=(self.terminal or {}).get('turn',{}).get('status','UNKNOWN_INFLIGHT')
  put(self.output/'OUTCOME.json',{'status':status,'local_error':reason,'elapsed_s':time.monotonic()-self.started,'quality':'AI_REVIEW_NOT_HUMAN_ACCEPTED'})
  if status=='completed' and finals and any(s.strip() for s in finals) and reason is None:
   put(self.output/'RESULT_LOCK.json',{'utc':now(),'anonymous':True,'files':{str(p.relative_to(self.output)):sha(p) for p in self.output.rglob('*') if p.is_file() and p.name not in {'app_server.jsonl','app_server.stderr.txt'}}})
   return True
  return False
 def close(self):
  if getattr(self,'proc',None) is not None and self.proc.poll() is None:
   self.proc.terminate()
   try:self.proc.wait(timeout=10)
   except Exception:self.proc.kill();self.proc.wait(timeout=10)
  if getattr(self,'proc',None) is not None and not (self.output/'PROCESS_EXIT.json').exists():put(self.output/'PROCESS_EXIT.json',{'pid':self.proc.pid,'exited':self.proc.poll() is not None,'returncode':self.proc.poll(),'utc':now()})
  for name in ['stderr','log']:
   f=getattr(self,name,None)
   if f is not None and not f.closed:f.close()
