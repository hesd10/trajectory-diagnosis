"""Deterministic author review materials. Does not score semantics or call a Judge."""
import pathlib,json,csv,hashlib,collections,datetime
from prepare import ROOT,OUT,read,dump,csvwrite
PRIVATE=ROOT/'PrivateEvaluation/RoboCasa_Process_Baseline_20261029'
def usage(path):
 d=read(path);u=d.get('usage',d.get('threads',{}));tot=collections.Counter()
 for t in u.values():tot.update(t.get('total',{}))
 return dict(tot)
def main():
 with (OUT/'CASE_MANIFEST.csv').open(encoding='utf-8-sig',newline='') as f:cases=list(csv.DictReader(f))
 key={r['case_id']:r for r in read(PRIVATE/'BLINDING_KEY.json')['mapping']}
 with (OUT/'CLAIM_AUDIT.csv').open(encoding='utf-8-sig',newline='') as f:refs=list(csv.DictReader(f))
 status=[];claim_rows=[];source_links=[];video_blocks={};all_cost=collections.Counter();calls=0
 for c in cases:
  cid=c['case_id'];hist=ROOT/c['bridge_path'];original=read(hist/'stage_outputs.json');l1path=ROOT/c['A_path']
  packets={};records=[]
  evidence=read(OUT/'inputs'/cid/'bundle.json')['records']
  evidence_by_id={}
  for e in evidence:
   evidence_by_id[e['id']]=e
   if e.get('historical_evidence_id'):evidence_by_id[e['historical_evidence_id']]=e
  packets['historical_four_stage']=original
  # Explicit bounded recovery lineage, not selection by answer or score.
  a=OUT/'runs'/cid/('attempt_02' if cid=='E01' or (cid=='E02' and (OUT/'runs/E02/attempt_02').exists()) else 'attempt_01');lock=a/'RESULT_LOCK.json';new=read(lock) if lock.exists() else None
  costs=collections.Counter();ncalls=0;elapsed_all=0;unreported_calls=0;sent_images=0
  for attempt in (OUT/'runs'/cid).glob('attempt_*'):
   for p in attempt.glob('call_*/USAGE.json'):
    costs.update(usage(p))
   ncalls+=len(list(attempt.glob('call_*/transport/DISPATCH_*.json')))
   if (attempt/'RESULT_LOCK.json').exists():elapsed_all+=read(attempt/'RESULT_LOCK.json').get('elapsed_s',0)
   if (attempt/'DELIVERY_INDEX.json').exists() and list(attempt.glob('call_00_summary/transport/DISPATCH_*.json')):sent_images+=len(read(attempt/'DELIVERY_INDEX.json')['images'])
   for call in attempt.glob('call_*'):
    if list(call.glob('transport/DISPATCH_*.json')) and (not (call/'USAGE.json').exists() or not read(call/'USAGE.json').get('threads')):unreported_calls+=1
  all_cost.update(costs);calls+=ncalls
  if new and new['status']=='COMPLETE':packets['reflect_adapted']=read(a/'DIAGNOSIS.json')
  for method,report in packets.items():
   label=next(k for k,v in key[cid].items() if v==method)
   video_blocks[(cid,label)]=[]
   if method=='historical_four_stage':
    raw=[]
    for stage in ['L1','L2','L3','L4']:
     p=(l1path if stage=='L1' else hist)/(stage+'_ASTRA_RAW_OUTPUT.md')
     raw.append(p.read_text(encoding='utf-8') if p.exists() else json.dumps(original[stage],ensure_ascii=False,indent=2))
    text='\n\n'.join(raw)
    for i,x in enumerate(report['L1']['segments']):records.append((label,'L1/segments',i,x['description'],'visual_description',x.get('evidence_refs',[]),x.get('uncertainty','')))
    for i,x in enumerate(report['L1']['segments']):
     video_blocks[(cid,label)].append({'start_s':x['start_s'],'end_s':x['end_s'],'pointer':f'L1/segments/{i}','quote':x['description'],'uncertainty':x.get('uncertainty',''),'refs':x.get('evidence_refs',[])})
    for i,x in enumerate(report['L2']['findings']):records.append((label,'L2',i,x['statement'],x.get('status','UNKNOWN'),x.get('evidence_refs',[]),x.get('counterevidence_refs',[])))
    for i,x in enumerate(report['L3']['hypotheses']):
     x=x['claim'];records.append((label,'L3',i,x['statement'],x.get('status','UNKNOWN'),x.get('evidence_refs',[]),x.get('counterevidence_refs',[])))
    for i,x in enumerate(report['L4']['claim_checks']):records.append((label,'L4/claim_checks',i,x.get('limitations',''),'self_check_'+x.get('status','UNKNOWN'),x.get('evidence_refs',[]),x.get('counterevidence_refs',[])))
   else:
    text=json.dumps(report,ensure_ascii=False,indent=2)
    for i,x in enumerate(report['hierarchy']['sensory_input']):records.append((label,'hierarchy/sensory_input',i,x['observation'],'sensory_description',x.get('refs',[]),x.get('uncertainty','')))
    for i,x in enumerate(report['hierarchy']['events']):records.append((label,'hierarchy/events',i,x['description'],'event_description',x.get('refs',[]),x.get('uncertainty','')))
    for i,x in enumerate(report['hierarchy']['events']):
     # Native video timestamps only; never infer a trace/video mapping or parse prose times.
     ts=[evidence_by_id[ref]['locator']['video_time_s'] for ref in x.get('refs',[]) if ref in evidence_by_id and isinstance(evidence_by_id[ref].get('locator',{}).get('video_time_s'),(int,float))]
     if ts:video_blocks[(cid,label)].append({'start_s':min(ts),'end_s':max(ts),'pointer':f'hierarchy/events/{i}','quote':x['description'],'uncertainty':x.get('uncertainty',''),'refs':x.get('refs',[])})
    for i,x in enumerate(report['verification']):records.append((label,'verification',i,x['reason'],'verification_'+x['status'],x.get('refs',[]),x.get('uncertainty','')))
    for i,x in enumerate(report['explanation']['claims']):records.append((label,'explanation/claims',i,x['statement'],x['strength'],x.get('refs',[]),x.get('counterevidence','')))
   # Names removed from headings only; original quotations stay verbatim.
   for name in ['REFLECT-adapted','P1→P2 Bridge','GPT-6 Astra','gpt-6-astra']:text=text.replace(name,'[method/model label omitted]')
   p=PRIVATE/'anonymous'/cid/(label+'.md');p.parent.mkdir(parents=True,exist_ok=True)
   p.write_text('# '+cid+' / '+label+'\n\nLabels randomized; formatting may reveal method. No human adjudication implied.\n\n'+text,encoding='utf-8')
  for label,stage,i,quote,strength,support,counter in records:
   qualifier_kind='uncertainty' if stage in ['L1/segments','hierarchy/sensory_input','hierarchy/events','verification'] else 'counterevidence'
   claim_rows.append({'case_id':cid,'anonymous_report':label,'candidate_unit':f'{stage}/{i}','original_statement':quote,'stated_strength':strength,'source_refs':json.dumps(support,ensure_ascii=False),'qualifier_original_field':qualifier_kind,'qualifier_original_value':json.dumps(counter,ensure_ascii=False),'semantic_same_claim_group':'PENDING_HUMAN_DEDUP','reference_fact_ids':'UNREVIEWED','coverage':'UNREVIEWED','process_error':'UNREVIEWED','certainty_evidence':'UNREVIEWED','factual_support':'UNREVIEWED','source_traceability':'UNREVIEWED','review_status':'MODEL_SOURCE_EXTRACT_ONLY_NOT_JUDGE','note':'Original claim blocks, not independent atomic samples. L4 self-check is not a reference answer.'})
   for ref in support:
    e=evidence_by_id.get(ref)
    source_links.append({'case_id':cid,'anonymous_report':label,'candidate_unit':f'{stage}/{i}','reference_id':ref,'lookup':'FOUND_IN_FIXED_PACKAGE' if e else 'NOT_IN_FIXED_PACKAGE_CHECK_ORIGINAL','bundle_record':e['id'] if e else '', 'native_locator':json.dumps(e.get('locator',{}),ensure_ascii=False) if e else '', 'image_relative':f'inputs/{cid}/'+e['image'] if e and 'image' in e else '', 'source_response':e.get('response_source','') if e else '', 'source_sha256':e.get('source_sha256','') if e else '', 'semantic_support':'UNREVIEWED_NOT_INFERRED_FROM_ID'})
  status.append({'case_id':cid,'task':c['task'],'cohort':c['cohort'],'applicability':c['applicability'],'baseline_status':new['status'] if new else 'ACTIVE_OR_UNKNOWN' if a.exists() else 'NOT_STARTED' if c['applicability']=='INCLUDED_FAILURE' else 'NOT_APPLICABLE_SUCCESS','calls':ncalls,'new_total_tokens':costs.get('totalTokens','UNKNOWN' if ncalls else 0),'input_tokens':costs.get('inputTokens',0),'cached_input_tokens':costs.get('cachedInputTokens',0),'output_tokens':costs.get('outputTokens',0),'reasoning_tokens':costs.get('reasoningOutputTokens',0),'unreported_usage_calls':unreported_calls,'new_image_blocks_sent':sent_images,'elapsed_s':new['elapsed_s'] if new else 'NA','all_attempt_elapsed_s':elapsed_all,'selected_attempt':str(a.relative_to(ROOT)),'historical_L1_tokens':usage(l1path/'execution_status.json').get('totalTokens','UNKNOWN'),'historical_L2_L4_tokens':c['historical_L2_L4_total_tokens'],'error':json.dumps(new.get('error') if new else None,ensure_ascii=False),'human_review':'UNREVIEWED'})
 csvwrite(OUT/'CASE_STATUS.csv',status)
 if claim_rows:csvwrite(PRIVATE/'CANDIDATE_CLAIMS.csv',claim_rows)
 if source_links:csvwrite(PRIVATE/'CLAIM_SOURCE_LINKS.csv',source_links)
 dump(OUT/'RESOURCE_SUMMARY.json',{'new_calls':calls,'usage':dict(all_cost),'calls_without_positive_usage_receipt':sum(s['unreported_usage_calls'] for s in status),'aggregation':'input+output=total; cached/reasoning are subsets','unknown_inflight_usage':'See immutable attempt locks and reserved budget ledger; observed total excludes unreported usage, never assume zero','human_review':'UNREVIEWED'})
 # Reference rows unchanged; paired review blanks derive from the pre-output inventory.
 paired=[]
 for ref in refs:
  cid=ref['case_id']
  for label in ['Report_X','Report_Y']:
   row=dict(ref);row['method_label']=label
   row['candidate_pointer']=str((PRIVATE/'anonymous'/cid/(label+'.md')).relative_to(ROOT))
   row['coverage']='UNREVIEWED' if (ROOT/row['candidate_pointer']).exists() else 'NOT_AVAILABLE'
   start=float(ref['start_s']) if ref['start_s'] not in ('','None','null') else None
   end=float(ref['end_s']) if ref['end_s'] not in ('','None','null') else None
   selected=[]
   for block in video_blocks.get((cid,label),[]):
    # Null end is not extended to the video end. Point overlap is a navigation aid only.
    if start is not None and block['start_s'] is not None and block['end_s'] is not None:
     if block['end_s']>=start and block['start_s']<=(end if end is not None else start):selected.append(block)
   row['candidate_quote']=json.dumps(selected,ensure_ascii=False)
   row['alignment_basis']='DETERMINISTIC_NATIVE_VIDEO_WINDOW_OVERLAP_NOT_SEMANTIC_MATCH'
   row['alignment_limit']='Temporal overlap is a reading aid, not coverage or support. Read full report for facts outside this interval and trace-only claims. Null end uses start-point lookup only.'
   paired.append(row)
 csvwrite(PRIVATE/'PAIRED_FACT_AUDIT.csv',paired)
 md=['# 匿名逐事实对照（待人工核验）','',
     '原子化为MODEL_PROPOSED_PENDING_HUMAN；所有语义判定UNREVIEWED。下列候选原文按原生视频时间重叠定位，不是语义匹配结果。不要仅凭这些节选判遗漏：完整报告和Trace-only声明另见anonymous及CANDIDATE_CLAIMS。',
     'E1事件、E2时序、E3对象关系、E4进展在同一事实中核查；E5来源定位与事实成立分开；E6保留推测/未知。E7不适用。无加权总分。','']
 for ref in refs:
  md += ['## '+ref['fact_id'], '', '原始人工文字：'+ref['reference_original'],
         '', '原文来源：'+ref['reference_pointer']+'；SHA256 '+ref['reference_sha256'],
         '', f'原生视频时间：{ref["start_s"]}–{ref["end_s"]}；证据层：{ref["evidence_layer"]}；严格分母候选：{ref["strict_denominator_candidate"]}。',
         '待核验范围建议：'+ref['scope_proposal'],'']
  for row in [x for x in paired if x['fact_id']==ref['fact_id']]:
   md += ['### '+row['method_label'], '完整报告：'+row['candidate_pointer'],'']
   blocks=json.loads(row['candidate_quote'])
   if not blocks:md += ['未自动定位到视频时间重叠节选（不等于MISSING；先检查报告可用性及全文）。','']
   for b in blocks:
    md += [f'原文位置 `{b["pointer"]}`；原生窗口 {b["start_s"]}–{b["end_s"]}：','',b['quote'],'', '原文不确定性：'+b['uncertainty'],'', '原引用：'+', '.join(b['refs']),'']
  md += ['待填写：覆盖 FULL / PARTIAL / MISSING / CONTRADICTORY / UNRESOLVED；过程错误；确定性证据；事实支持；来源可定位性。当前均UNREVIEWED。','']
 (PRIVATE/'PAIRED_REVIEW.md').write_text('\n'.join(md),encoding='utf-8')
 print(json.dumps({'completed':sum(x['baseline_status']=='COMPLETE' for x in status),'calls':calls,'tokens':all_cost.get('totalTokens',0),'candidate_claim_blocks':len(claim_rows)},indent=2))
if __name__=='__main__':main()
