def run_stage(cid,phase):
 assert cid in CASES and phase in {'reference','score'};verify_freeze()
 dest=prepare_reference(cid) if phase=='reference' else prepare_score(cid);h=check(dest)
 out=RUN/phase/cid/'attempt_infra_02'
 if out.exists() and (not (out/'RESULT_LOCK.json').exists() or verify_lock(out)['status']!='COMPLETE'):
  n=3
  while (RUN/phase/cid/f'attempt_repair_{n:02d}').exists():n+=1
  out=RUN/phase/cid/f'attempt_repair_{n:02d}'
 target=B/('references' if phase=='reference' else 'scores')/f'{cid}.json'
 prompt=(B/('REFERENCE_PROMPT.txt' if phase=='reference' else 'SCORE_PROMPT.txt')).read_text(encoding='utf-8')
 if out.exists():verify_reuse(out,cid,phase,h,prompt)
 else:
  out.mkdir(parents=True);put(out/'CLAIM.json',{'case_id':cid,'phase':phase,'utc':now(),'freeze_sha256':sha(FREEZE)});put(out/'INPUT_HASHES.json',h)
  write(out/'PROMPT.txt',prompt)
  adapter=LoopCheckedEvidence(dest,out,video(rows()[cid]),h);client=None;complete=False;error=None
  print('DISPATCH',phase,cid,now(),flush=True)
  try:
   client=review.Reviewer.__new__(review.Reviewer);client.__init__(out,dest,adapter.handle)
   tid=client.new_thread(prompt);complete=client.run_review(tid)
  except Exception as e:error={'type':type(e).__name__,'message':str(e)}
  finally:
   if client:client.close()
   if (out/'RESULT_LOCK.json').exists():(out/'RESULT_LOCK.json').rename(out/'REVIEWER_RESULT_LOCK.json')
   put(out/'EXECUTION.json',{'complete':complete,'error':error});lock(out,'COMPLETE' if complete else 'INCOMPLETE')
  if not complete:raise RuntimeError('Request not complete; original terminal and usage preserved: '+str(error))
 if not target.exists():
  d=parser.parse((out/'RAW_REVIEW.md').read_text(encoding='utf-8'))
  if phase=='reference':validate_reference(d,cid)
  else:validate_score(d,cid,read(dest/'REFERENCE.json'),read(dest/'OUTPUT_RANGES.json'))
  assert (out/'IMAGE_ACCESS.jsonl').exists(),'Visual evidence not actually delivered'
  put(target,d);put(target.with_suffix('.lock.json'),{'sha256':sha(target),'raw_sha256':sha(out/'RAW_REVIEW.md'),'source_lock_sha256':sha(out/'RESULT_LOCK.json'),'utc':now(),'status':d['status'],'schema_check_only_not_semantic_acceptance':True})
 else:verify_target(target,out)
 if read(target)['protocol_issues']:raise RuntimeError('Substantive protocol issues recorded; stop without iterative re-scoring')
 print('LOCKED',phase,cid,now(),flush=True)
 return target
