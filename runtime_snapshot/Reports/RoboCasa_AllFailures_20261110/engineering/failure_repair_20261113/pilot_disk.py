"""Frozen four-path generation, Q25-Q48. Reuse existing subscription transport and diagnostic contract."""
import argparse,base64,copy,hashlib,json,pathlib,random,shutil,sys,time,types
from common import *
from transport import Client
import baseline_contract as V
OLD=ROOT/'Reports/RoboCasa_Additional7_20261030'
sys.path.insert(0,str(ROOT/'p1/code'))
review=module('quant_formal_review',B/'review.py')
batch=module('quant_existing_batch',ROOT/'Engineering/S1E_BlindBatch_20261021/batch.py')
from s1_diagnostics.core import require
from s1_diagnostics.subscription_binding import SubscriptionBinding,SPEC
from s1_diagnostics.chain import DiagnosticSession

def base(row):
 root=B/'base_inputs'/row['case_id'];l=read(B/'hashes'/f"{row['case_id']}_base.json")
 for rel,h in l['files'].items():assert sha(root/rel)==h,'Base changed: '+rel
 return root,read(root/'bundle.json')

def base_items(row):
 root,bundle=base(row);records=bundle['records']
 # Exact existing REFLECT initial material, in original order, not re-selected.
 items=[{'type':'text','text':json.dumps({'metadata':{k:v for k,v in bundle.items() if k!='records'},'raw_records':[V.wire_record(r) for r in records if 'payload'in r]},ensure_ascii=False)}]
 for r in records:
  if 'image'in r:
   p=root/r['image'];assert sha(p)==r['original_payload_sha256']
   items.extend([{'type':'text','text':json.dumps(V.wire_record(r),ensure_ascii=False)},{'type':'image','url':'data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()}])
 return items

def ref_for(row,r):
 return {'evidence_id':r['id'],'case_key':row['execution_id'],'kind':r['kind'],'visibility':r['visibility'],'locator':r['locator'],'payload_sha256':r['original_payload_sha256'],'source_sha256':r['source_sha256'],'source_name':r['source_name'],'origin':'common_initial_package'}

def install_base_access(session,row,mode):
 root,bundle=base(row);byid={r['id']:r for r in bundle['records']};original=session.call
 session.adapter.delivered.update({rid:ref_for(row,r) for rid,r in byid.items()})
 def call(self,question_id,operation,arguments):
  if operation!='base_records':
   require(mode=='active','fixed_evidence_no_supplement')
   return original(question_id,operation,arguments)
  require(question_id in self.questions,'unknown_question');require(self.stage!='complete','session_complete')
  require(set(arguments)=={'ids'} and isinstance(arguments['ids'],list) and 0<len(arguments['ids'])<=32,'base_ids_required_max32_per_delivery')
  ids=arguments['ids'];require(len(set(ids))==len(ids) and all(x in byid for x in ids),'unknown_or_duplicate_base_id')
  records=[byid[x] for x in ids]
  require(sum('image'in r for r in records)<=12,'max12_images_per_delivery')
  if self.stage=='L1':require(all(r['kind'] in ['video_frame','state_image','task_instruction','video_metadata'] for r in records),'L1_visual_evidence_only')
  refs=[self.adapter.delivered[r['id']] for r in records];q=self.questions[question_id]
  content=[]
  for r in records:
   if 'image'in r:
    p=root/r['image'];require(sha(p)==r['original_payload_sha256'],'base_image_changed')
    content.append({'type':'image','mimeType':'image/png','data':base64.b64encode(p.read_bytes()).decode()})
   else:content.append({'type':'text','text':json.dumps(r['payload'],ensure_ascii=False)})
   if r['id'] not in q['evidence_refs']:q['evidence_refs'].append(r['id'])
  request_id='base-'+str(len(q['tools'])+1)+'-'+question_id;q['tools'].append({'operation':operation,'request_id':request_id})
  for r in records:
   if r['kind']=='video_frame':q['observed_video_windows'].append([r['locator']['video_time_s']]*2)
  self.journal.record('common_base_reread',question_id=question_id,ids=ids,mode=mode,question=copy.deepcopy(q))
  return json.dumps({'content':[{'type':'text','text':json.dumps({'request_id':request_id,'evidence':refs})}]+content},ensure_ascii=False)
 session.call=types.MethodType(call,session)

def workflow_instructions(session,mode):
 _,instructions,_=batch.prompts(session,'A')
 instructions=instructions.replace('所有自然语言内容写中文','All natural-language values must be in English').replace('中文自然语言结果','English natural-language result')
 bridge=(ROOT/'Engineering/P1P2_Bridge_20261022/BRIDGE_INSTRUCTIONS.md').read_text(encoding='utf-8')
 start=bridge.index('先独立调查本Case');bridge=bridge[start:]
 bridge=bridge.replace('claim.statement使用以下中文行标题','claim.statement使用以下行标题的英文译文')
 instructions+='\n\n'+bridge
 instructions+='\n\nThis authorized frozen comparison generates a new complete L1-L4 chain. All natural language MUST be English, including translations of attribution headings. No existing L1 is inherited. The first request supplies a deterministic common package of actual images and original records, identical to the other paths. R IDs are valid delivered evidence IDs; their metadata already defines kind, visibility and locators. The contract and causal uncertainty rules still apply. L1 descriptions must be grounded in video pixels; do not promote labels or Planner statements into visual facts. Preserve full original judgments and explicitly link later revisions. Never read other diagnoses or evaluation references. In L2, the full tools/messages and joins have ALREADY been delivered as raw R records: inspect those without redundant full re-delivery. Register questions and attach pertinent evidence via base_records when needed. base_records is an evidence operation with arguments={"ids":["R0001",...]}, at most 32 records / 12 images per request; it only re-reads previously delivered evidence. No total evidence-count or token cap.'
 if mode=='fixed':instructions+='\nFIXED EVIDENCE: every stage, including L4, may only use the common initial records. The only evidence operation permitted is base_records. No new video frames, states, trace retrieval, or other supplements. Unknown remains permissible. Stage/Question/L2-L4 schemas and verification requirements are unchanged.'
 else:instructions+='\nACTIVE EVIDENCE: start from the same supplied common package. Supplement only when needed via the original evidence operations within their stage permissions. Do not repeatedly request identical evidence already available. Preserve the original investigation and verification protocol.'
 return instructions

def usage(client):
 u=getattr(client,'usage',{});return {'threads':copy.deepcopy(u),'known_total_tokens':sum(v['total']['totalTokens'] for v in u.values()) if u else None,'missing_receipt':not bool(u),'accounting_only':True}

def claim(out):
 if out.exists():
  l=verify_lock(out);assert l['status']=='COMPLETE','Existing incomplete or unknown attempt requires reconciliation; no redispatch';return False
 out.mkdir(parents=True);put(out/'CLAIM.json',{'utc':now(),'selection_sha256':sha(B/'SELECTION.json'),'token_policy':'ACCOUNTING_ONLY'});return True

def generation(row,method):
 assert method in ['direct','fixed','active'];verify_freeze()
 out=RUNROOT/method/row['case_id']/'attempt_infra_02'
 if not claim(out):return
 client=None;session=None;binding=None;start=time.monotonic();status='INCOMPLETE';error=None
 try:
  cwd=out/'empty_workspace';cwd.mkdir();items=base_items(row)
  put(out/'INPUT_RECEIPT.json',{'base_input_lock':sha(B/'base_inputs'/row['case_id']/'INPUT_LOCK.json'),'image_blocks':sum(i['type']=='image' for i in items),'image_sha256':[hashlib.sha256(base64.b64decode(i['url'].split(',',1)[1])).hexdigest() for i in items if i['type']=='image'],'text_sha256':[hashlib.sha256(i['text'].encode()).hexdigest() for i in items if i['type']=='text']})
  if method=='direct':instructions=(B/'DIRECT_PROMPT.txt').read_text(encoding='utf-8');tools=[]
  else:
   session=session_for(row['entry']['case'],out);install_base_access(session,row,method);binding=SubscriptionBinding(session,out/'tool_evidence');instructions=workflow_instructions(session,method);tools=[SPEC]
  write(out/'MODEL_INSTRUCTIONS.md',instructions)
  client=Client.__new__(Client);client.__init__(out,cwd);tid=client.new_thread(instructions,tools)
  if method=='direct':
   put(out/'DISPATCH.json',{'thread':tid,'utc':now()});done=client.turn(tid,items,timeout_s=2400);put(out/'TERMINAL.json',done)
   raw='\n\n'.join(i['text'] for i in done['turn'].get('items',[]) if i.get('type')=='agentMessage' and i.get('phase')=='final_answer');write(out/'REPORT.md',raw)
   assert done['turn']['status']=='completed' and raw.strip(),'No completed Direct answer'
  else:
   while session.stage!='complete':
    stage=session.stage;binding.turn_stage=stage;inputs=[{'type':'text','text':f'Complete and submit {stage} only, in English. Preserve the established evidence, uncertainty, attribution and question-ledger contract. End this turn after submission. Case key: '+row['execution_id']}]
    if stage=='L1':inputs+=items
    put(out/f'DISPATCH_{stage}.json',{'thread':tid,'stage':stage,'utc':now()});t=time.monotonic();done=client.turn(tid,inputs,binding.call,timeout_s=2400)
    put(out/f'{stage}_TERMINAL.json',done);write(out/f'{stage}_RAW.md','\n\n'.join(i['text'] for i in done['turn'].get('items',[]) if i.get('type')=='agentMessage'))
    put(out/f'{stage}_COST.json',{**usage(client),'stage_elapsed_s':time.monotonic()-t,'prefix_elapsed_s':time.monotonic()-start})
    assert done['turn']['status']=='completed' and stage in session.outputs,'Incomplete workflow stage'
    if stage in ['L3','L4']:
     put(out/('PRE_L4.json' if stage=='L3' else 'POST_L4.json'),{'stages':copy.deepcopy(session.outputs),'question_ledger':copy.deepcopy(session.questions),'delivered_evidence':copy.deepcopy(session.adapter.delivered),'revision_policy':'Earlier text retained. Only explicitly linked later revisions supersede; hypotheses remain conditional.'})
  status='COMPLETE'
 except Exception as e:error={'type':type(e).__name__,'message':str(e)}
 finally:
  if client:client.close()
  put(out/'USAGE.json',usage(client));put(out/'EXECUTION.json',{'status':status,'error':error,'elapsed_s':time.monotonic()-start,'thread':getattr(client,'tid',None),'confirmed_turn_terminals':getattr(client,'terminals',{})})
  if session:put(out/'PARTIAL_STAGES.json',session.outputs);put(out/'QUESTION_LEDGER.json',session.questions)
  lock(out,status);print(json.dumps({'case':row['case_id'],'method':method,'status':status,'error':error}),flush=True)
 if status!='COMPLETE':raise RuntimeError('Preserved unsuccessful attempt; no automatic redispatch')


def session_for(c,out):
 from s1_diagnostics.core import Catalog,Journal
 from s1_diagnostics.evidence import EvidenceAdapter
 cat=Catalog(B/'catalog.json',sha(B/'catalog.json'),ROOT)
 case=cat.select(c['cohort'],c['identity']);assert case==c['catalog_entry']
 return DiagnosticSession(EvidenceAdapter(cat,case,Journal(ROOT,out/'journal')),mode='codex_subscription_pilot')
