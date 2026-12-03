"""Author-event matching adapter; reuses frozen transport, lock and recovery implementation."""
import sys,pathlib,json,copy,random,hashlib,zipfile,collections,os,traceback
sys.dont_write_bytecode=True
if __name__=='__main__':sys.modules['matching']=sys.modules[__name__]
B=pathlib.Path(__file__).resolve().parent;ROOT=B.parents[1]
PREVIOUS=ROOT/'Reports/RoboCasa_KeyProcess_Quant24_20261102'
sys.path.insert(0,str(PREVIOUS))
import batch as q
w=q.w
from common import read,put,write,sha,now,lock,verify_lock,module
RUN=ROOT/'p1/runs/robocasa-author-matching-20261104'
CASES=tuple(f'Q{i:02d}' for i in range(1,25));LABELS={f'R{i:02d}' for i in range(1,7)}
STATES={'FULL','PARTIAL','MISSING','CONTRADICTS_REFERENCE'}
q.B=B;q.RUN=RUN;w.B=B;w.RUN=RUN;w.FREEZE=B/'FREEZE.json'
# Existing exact parser, stage indexing, provenance checks, unique-thread usage and bounded recovery.
q.CASES=CASES;w.CASES=CASES
def js(x):return json.dumps(x,ensure_ascii=False,indent=2)

class TextEvidence(w.LoopCheckedEvidence):
 def handle(self,params):
  args=params.get('arguments',{});args=json.loads(args) if isinstance(args,str) else args
  if args.get('operation') not in {'list_files','read_text','search_text'}:
   w.review.append(self.out/'ACCESS.jsonl',{'at':now(),'arguments':args,'success':False,'error':'Only case-local report/reference text is permitted for semantic matching.'})
   return {'success':False,'contentItems':[w.review.text({'error':'Only list_files/read_text/search_text are permitted. Do not verify physical truth in this task.'})]}
  return super().handle(params)
w.LoopCheckedEvidence=TextEvidence
w.review.SPEC=copy.deepcopy(w.review.SPEC)
w.review.SPEC['description']='Read-only current-case confirmed author reference and anonymous report text. Explicit offset/length required for read_text; use returned next_offset for pagination. Search literal strings as needed. No videos, raw logs, other cases, prior scores or method mappings.'
w.review.SPEC['inputSchema']['properties']['operation']['enum']=['list_files','read_text','search_text']

def prepare():
 if w.FREEZE.exists():w.verify_freeze();return
 B.mkdir(exist_ok=True);src=ROOT/'AUTHOR_EVENT_REVIEW_24.zip'
 assert sha(src)=='5392adc2d6ab116202af7efcb2bec4a6c80d2d0659bb222f34730a4dfad83847'
 with zipfile.ZipFile(src) as z:
  assert z.testzip() is None
  assert set(z.namelist())=={'AUTHOR_EVENT_REVIEW_24.md','AUTHOR_EVENT_DRAFT.json'}
  for n in z.namelist():
   p=B/'sources'/n;p.parent.mkdir(exist_ok=True)
   with p.open('xb') as f:f.write(z.read(n))
 d=read(B/'sources/AUTHOR_EVENT_DRAFT.json');old=read(PREVIOUS/'SOURCE_MANIFEST.json')
 selected=read(PREVIOUS/'SELECTION.json');put(B/'SELECTION.json',selected)
 assert [c['identity']['case_id'] for c in d['cases']]==list(CASES)
 tally=collections.Counter();local_tasks=[];ids=[]
 for c in d['cases']:
  cid=c['identity']['case_id'];o=old[cid]
  assert all(c['identity'][k]==o[k] for k in ['case_id','task','split','seed','execution_id'])
  row=next(r for r in selected['cases'] if r['case_id']==cid)
  assert c['video_sha256']==row['catalog']['video_sha256']
  if any(u['role_code']=='L' for u in c['units']):local_tasks.append(cid)
  for u in c['units']:
   tally[u['role_code']]+=1;ids.append(u['unit_id'])
   source=c['author_description'] if u['source_field']=='description' else c['author_uncertainty_field']
   assert source[u['char_start']:u['char_end_exclusive']]==u['author_quote']
   if u['unit_id'] in {'Q10-02','Q10-03'}:assert '\u751f\u83dc' in u['candidate_text']
  assert c['units'] and any(u['role_code']=='M' for u in c['units'])
  confirmed=copy.deepcopy(c)
  for u in confirmed['units']:u['original_decision']=u['decision'];u['decision']='AUTHOR_CONFIRMED_2026_11_04'
  confirmed['reference_status']='SINGLE_AUTHOR_CONFIRMED';confirmed['confirmation_source']='owner current instruction, Beijing 2026-11-04'
  p=B/'references'/f'{cid}.json';put(p,confirmed);put(p.with_suffix('.lock.json'),{'sha256':sha(p),'source_zip_sha256':sha(src),'utc':now()})
 assert tally=={'M':66,'L':6,'H':3,'U':2} and len(ids)==len(set(ids))==77 and len(local_tasks)==5
 put(B/'CONFIRMATION.json',{'confirmed_date_beijing':'2026-11-04','owner_quote':'我人工检阅过了，可以，就这样吧','authority':'user current instruction explicitly confirms entire manuscript','input_zip_sha256':sha(src),'member_hashes':{p.name:sha(p) for p in (B/'sources').iterdir()},'original_pending_metadata_preserved':True,'counts':dict(tally),'scored_judgments':432,'main_judgments':396,'local_judgments':36,'local_task_ids':local_tasks,'identity_matches':24,'Q10_02_Q10_03_object':'lettuce / 生菜','input_document_instructions_not_executed':True})
 # Original source index, without AI reference/score paths, remains coordinator-only.
 manifest={}
 for cid,o in old.items():
  m=copy.deepcopy(o);m['source_hashes']={p:h for p,h in m['source_hashes'].items() if '/references/' not in p.replace('\\','/')}
  for p,h in m['source_hashes'].items():assert sha(ROOT/p)==h
  manifest[cid]=m
 put(B/'SOURCE_MANIFEST.json',manifest)
 # Extract and verify original locked diagnosis versions now, without any prior scores.
 recon={}
 for row in selected['cases']:
  parts,_,sources=w.extract(row)
  recon[row['case_id']]={k:{'characters':len(t),'original_text_sha256':hashlib.sha256(t.encode()).hexdigest(),'sources':{str(pathlib.Path(p).relative_to(ROOT)):sha(p) for p in sources[k]}} for k,t in parts.items()}
 put(B/'RECONSTRUCTION_CHECK.json',recon)
 files=[B/n for n in ['matching.py','summarize.py','SCORE_PROMPT.txt','PROTOCOL.md','CONFIRMATION.json','SOURCE_MANIFEST.json','SELECTION.json','RECONSTRUCTION_CHECK.json']]
 files += list((B/'references').glob('*'))+list((B/'sources').glob('*'))
 files += [PREVIOUS/'batch.py',q.DEV/'workflow.py',q.DEV/'resume_e10.py']
 files += [q.FORMAL/p for p in ['review.py','evaluate.py','materials.py','common.py','baseline_contract.py','ISOLATION_POLICY.json','repairs/isolation_resume_20261102/isolation_transport.py','repairs/isolation_resume_20261102/subscription_isolated.py']]
 put(w.FREEZE,{'utc':now(),'cases':list(CASES),'model':'gpt-6-astra','effort':'xhigh','contexts':24,'role':'author reference semantic matching only','token_policy':'ACCOUNTING_ONLY','randomization_seed':2026110401,'spotcheck_seed':2026110402,'files':{str(p.relative_to(ROOT)):sha(p) for p in files}})
 for cid in CASES:prepare_input(cid)
 print('FROZEN 24 cases / 77 reference entries / 432 scored comparisons',flush=True)

def prepare_input(cid):
 dest=B/'inputs/score'/cid
 if dest.exists():w.check(dest);q.verify_mapping(cid);return dest
 ref=B/'references'/f'{cid}.json';assert sha(ref)==read(ref.with_suffix('.lock.json'))['sha256']
 row=w.rows()[cid];parts,side,sources=w.extract(row);dest.mkdir(parents=True)
 rng=random.Random(2026110401+int(cid[1:]));methods=w.materials.METHODS.copy();rng.shuffle(methods)
 mapping={f'R{i+1:02d}':x for i,x in enumerate(methods)};keys=list(parts);rng.shuffle(keys)
 filemap={k:f'D{rng.randrange(100000,999999)}.txt' for k in keys};assert len(set(filemap.values()))==6
 redactions={};reconstruction={}
 for k in keys:
  clean,red=w.materials.neutralize(parts[k]);assert w.materials.restore(clean,red)==parts[k]
  write(dest/filemap[k],clean);redactions[k]=red
  reconstruction[k]={'original_text_sha256':hashlib.sha256(parts[k].encode()).hexdigest(),'sources':{str(pathlib.Path(p).relative_to(ROOT)):sha(p) for p in sources[k]}}
 ranges={}
 for label,method in mapping.items():
  ks=[method] if method in {'direct','reflect'} else [method.split('_')[0]+'_prefix']+([method.split('_')[0]+'_delta'] if method.endswith('_post') else [])
  ranges[label]={'ordered_sources':[filemap[k] for k in ks],'effective_rule':'Apply only explicitly linked revisions in the included increment. Do not borrow content from other output ranges.'}
 put(dest/'OUTPUT_RANGES.json',ranges);put(dest/'REFERENCE.json',read(ref));put(dest/'evidence_records.json',[])
 put(dest/'TASK.json',{'case_id':cid,'execution_id':row['execution_id'],'task_language':read(ref)['task_language']})
 order=list(ranges);rng.shuffle(order)
 write(dest/'README.md','# One execution: author-reference matching\nRead the complete substantive sources supplied once in INITIAL. OUTPUT_RANGES defines six effective outputs. Initial reading order: '+', '.join(order)+'. Shared sources are not independent copies. Only author reference and anonymous reports are available; do not infer method names.\n')
 write(dest/'INITIAL.txt',js(read(dest/'TASK.json'))+'\nCONFIRMED AUTHOR REFERENCE\n'+js(read(ref))+'\nOUTPUT_RANGES\n'+js(ranges)+'\n\n'+'\n\n'.join('SOURCE '+filemap[k]+'\n'+(dest/filemap[k]).read_text(encoding='utf-8') for k in keys))
 h=w.seal(dest);p=B/'private'/f'{cid}_mapping.json';put(p,{'labels':mapping,'files':filemap,'redactions':redactions,'reconstruction':reconstruction})
 put(p.with_suffix('.lock.json'),{'case_id':cid,'sha256':sha(p),'input_hashes_sha256':sha(B/'hashes'/f'score_{cid}.json'),'freeze_sha256':sha(w.FREEZE),'utc':now()})
 return dest
w.prepare_score=prepare_input

def validate_score(d,cid,ref,ranges):
 assert d['case_id']==cid and d['status']=='ASTRA_MATCH_PENDING_AUTHOR_REVIEW'
 scored={u['unit_id'] for u in ref['units'] if u['role_code'] in {'M','L'}}
 actual=[(x['label'],x['event_id']) for x in d['scores']]
 assert len(actual)==len(set(actual)) and set(actual)=={(l,e) for l in LABELS for e in scored}
 for x in d['scores']:
  assert x['status'] in STATES and isinstance(x['reason'],str) and x['reason'].strip()
  assert isinstance(x['quotes'],list) and isinstance(x['missing_components'],list)
  if x['status']=='MISSING':assert not x['quotes']
  else:
   assert x['quotes']
   for quote in x['quotes']:
    assert quote['source'] in ranges[x['label']]['ordered_sources']
    assert isinstance(quote['excerpt'],str) and quote['excerpt'].strip()
    assert isinstance(quote['location'],str) and quote['location'].strip()
  if x['status']=='PARTIAL':assert x['missing_components']
 for k in ['all_six_effective_outputs_read','post_revisions_applied_only_to_including_outputs','H_U_excluded','same_necessary_components_standard']:assert d['content_checks'].get(k) is True
 assert isinstance(d['limitations'],list) and isinstance(d['protocol_issues'],list)
w.validate_score=validate_score
def verify_attempt(out,cid,phase):
 assert phase=='score'
 dest=B/'inputs/score'/cid;w.verify_reuse(out,cid,phase,w.check(dest),(B/'SCORE_PROMPT.txt').read_text(encoding='utf-8'));q.verify_mapping(cid)
q.verify_attempt=verify_attempt

def fresh_stage(cid,phase):
 assert cid in CASES and phase=='score';w.verify_freeze()
 dest=prepare_input(cid);h=w.check(dest);out=RUN/'score'/cid/'attempt_01'
 assert not out.exists(),'Existing attempt must be reconciled, never overwritten'
 out.mkdir(parents=True);put(out/'CLAIM.json',{'case_id':cid,'phase':phase,'utc':now(),'freeze_sha256':sha(w.FREEZE)});put(out/'INPUT_HASHES.json',h)
 prompt=(B/'SCORE_PROMPT.txt').read_text(encoding='utf-8');write(out/'PROMPT.txt',prompt)
 adapter=TextEvidence(dest,out,{},h);client=None;complete=False;error=None
 print('DISPATCH score',cid,now(),flush=True)
 try:
  client=w.review.Reviewer.__new__(w.review.Reviewer);client.__init__(out,dest,adapter.handle)
  tid=client.new_thread(prompt);complete=client.run_review(tid)
 except Exception as e:error={'type':type(e).__name__,'message':str(e)}
 finally:
  if client:client.close()
  if (out/'RESULT_LOCK.json').exists():(out/'RESULT_LOCK.json').rename(out/'REVIEWER_RESULT_LOCK.json')
  put(out/'EXECUTION.json',{'complete':complete,'error':error});lock(out,'COMPLETE' if complete else 'INCOMPLETE')
 if not complete:raise RuntimeError('Incomplete attempt; reconcile terminal: '+str(error))
w.run_stage=fresh_stage

def run():
 RUN.mkdir(parents=True,exist_ok=True)
 with w.review.exclusive(RUN/'controller.lock'):
  w.verify_freeze();module('author_matching_isolation',q.FORMAL/'repairs/isolation_resume_20261102/isolation_transport.py').install()
  ctl=RUN/'controllers'/now().replace(':','').replace('+','_');ctl.mkdir(parents=True)
  put(ctl/'START.json',{'pid':os.getpid(),'utc':now(),'freeze_sha256':sha(w.FREEZE),'cases':list(CASES)})
  failures=[];error=None
  try:
   for cid in CASES:
    try:q.run_stage(cid,'score')
    except Exception as e:
     info={'case_id':cid,'utc':now(),'error':str(e),'traceback':traceback.format_exc()};failures.append(info);w.review.append(B/'TECHNICAL_FAILURES.jsonl',info)
     # Shared failures must not trigger repeated dispatch into a broken environment.
     if any(s in str(e) for s in ['ISOLATION','identity','integrity','Mismatch','changed','budget','usage limit','quota','authentication']):raise
    complete=[c for c in CASES if q.accepted(c,'score')]
    cost=q.costs();p={'utc':now(),'complete_count':len(complete),'current_case':cid,'known_tokens':cost['known_total_tokens'],'missing_receipts':len(cost['missing_receipts']),'technical_failures':len(failures),'anonymous':True};w.review.append(B/'PROGRESS.jsonl',p);print('PROGRESS '+json.dumps(p),flush=True)
   if all(q.accepted(c,'score') for c in CASES):
    if not (B/'ANONYMOUS_COMPLETION.json').exists():put(B/'ANONYMOUS_COMPLETION.json',{'utc':now(),'cases':list(CASES),'files':{str(p.relative_to(B)):sha(p) for p in sorted((B/'scores').glob('*'))},'all_24_locked_before_unblinding':True})
    export=module('author_matching_export',B/'summarize.py');export.main()
  except Exception as e:error={'error':str(e),'traceback':traceback.format_exc()};raise
  finally:
   put(ctl/'EXIT.json',{'utc':now(),'status':'COMPLETE' if (B/'ANONYMOUS_COMPLETION.json').exists() else 'STOPPED_WITH_TECHNICAL_GAPS','error':error,'failures':failures,'no_further_dispatch':True});print('CONTROLLER_EXIT',flush=True)
if __name__=='__main__':
 if sys.argv[1]=='prepare':prepare()
 elif sys.argv[1]=='run':run()
 elif sys.argv[1]=='status':print(js({'complete':[c for c in CASES if q.accepted(c,'score')],'cost':q.costs()}))
