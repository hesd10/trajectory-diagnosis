"""Case-local anonymous, lossless shared-prefix inputs; mappings remain coordinator-only."""
import copy,random,re,shutil
from common import *
import baseline_contract as V
METHODS=['direct','reflect','fixed_pre','fixed_post','active_pre','active_post']
def dumpstr(x):return json.dumps(x,ensure_ascii=False,indent=2)
def neutralize(s):
 replacements=[]
 markers=['REFLECT-adapted-v2','REFLECT-adapted','P1→P2 Bridge','light-handoff-v1','Video-RSI','Task-Grounded Captioning','Direct process diagnosis','Direct diagnosis']
 for marker in markers:
  if marker in s:
   token=f'[identifier {len(replacements)+1} hidden]';replacements.append({'old':marker,'new':token});s=s.replace(marker,token)
 if re.search(r'\bREFLECT\b',s):
  token=f'[identifier {len(replacements)+1} hidden]';replacements.append({'old':'REFLECT','new':token});s=re.sub(r'\bREFLECT\b',lambda m:token,s)
 # Only filesystem provenance pointing at diagnosis or evaluation implementations.
 pattern=r'(?:[A-Za-z]:[\\/]|/opt/|p1/runs/|Reports/|Engineering/)[^\s"<>]*'
 paths=list(dict.fromkeys(re.findall(pattern,s)))
 for i,p in enumerate(paths):
  token=f'[provenance {i+1}]';replacements.append({'old':p,'new':token});s=s.replace(p,token)
 return s,replacements
def restore(s,replacements):
 for r in reversed(replacements):s=s.replace(r['new'],r['old'])
 return s
def raw_input(row,phase):
 root=B/'base_inputs'/row['case_id'];base_lock=read(root/'INPUT_LOCK.json')
 assert sha(root/'INPUT_LOCK.json')==sha(B/'hashes'/f"{row['case_id']}_base.json"),'Base lock differs from frozen mirror'
 assert base_lock['execution_id']==row['execution_id'] and base_lock['selection_sha256']==sha(B/'SELECTION.json')
 actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='INPUT_LOCK.json'}
 assert actual==set(base_lock['files']),'Unexpected/missing base material before copy'
 assert not any(p.is_symlink() for p in root.rglob('*')),'Base symlink forbidden'
 for rel,h in base_lock['files'].items():assert sha(root/rel)==h,'Base changed before reference/score copy: '+rel
 dest=B/'inputs'/phase/row['case_id'];dest.mkdir(parents=True)
 bundle=read(root/'bundle.json')
 shutil.copytree(root/'images',dest/'images')
 # Remove coordinator-only source paths/hashes from the model-facing index; preserve native evidence IDs.
 records=[{k:v for k,v in r.items() if k in ['id','historical_evidence_id','kind','visibility','locator','payload','image']} for r in bundle['records']]
 put(dest/'evidence_records.json',records);put(dest/'TASK.json',{k:v for k,v in bundle.items() if k!='records'})
 return dest
def seal(dest):
 h={p.relative_to(dest).as_posix():sha(p) for p in dest.rglob('*') if p.is_file()}
 put(B/'hashes'/f'{dest.parent.name}_{dest.name}.json',h);return h
def check(dest):
 h=read(B/'hashes'/f'{dest.parent.name}_{dest.name}.json')
 assert {p.relative_to(dest).as_posix():sha(p) for p in dest.rglob('*') if p.is_file()}==h
 assert not any(p.is_symlink() for p in dest.rglob('*'))
 return h
def outcome(row,kind):
 p=RUNROOT/kind/row['case_id']/'attempt_01'
 assert verify_lock(p)['status']=='COMPLETE'
 return p
def extract(row):
 parts={};side={};sources={}
 p=outcome(row,'direct');parts['direct']=(p/'REPORT.md').read_text(encoding='utf-8');sources['direct']=[str(p/'REPORT.md')]
 p=outcome(row,'reflect');d=read(p/'DIAGNOSIS.json')
 chunks=[]
 for q in sorted(p.glob('call_*/RAW.txt')):
  chunks.append(q.read_text(encoding='utf-8'));sources.setdefault('reflect',[]).append(str(q))
 # RAW contains every stage verbatim. DIAGNOSIS is an exact parsed copy; verify before avoiding duplication.
 parsed=[V.parse(x) for x in chunks]
 assert parsed[0]==d['hierarchy'] and parsed[1:-1]==d['verification'] and parsed[-1]==d['explanation']
 parts['reflect']='\n\n'.join(f'## Original stage {i+1}\n{s}' for i,s in enumerate(chunks))
 side['reflect']={'source_hashes':[sha(Path) for Path in p.glob('call_*/RAW.txt')],'parsed_final':d}
 for kind in ['fixed','active']:
  p=outcome(row,kind);pre=read(p/'PRE_L4.json');post=read(p/'POST_L4.json')
  assert all(pre['stages'][k]==post['stages'][k] for k in ['L1','L2','L3'])
  parts[kind+'_prefix']=dumpstr(pre['stages'])+'\n\n'+'\n\n'.join(f'## {s} original output\n'+(p/f'{s}_RAW.md').read_text(encoding='utf-8') for s in ['L1','L2','L3'])
  parts[kind+'_delta']=dumpstr({'L4':post['stages']['L4']})+'\n\n'+(p/'L4_RAW.md').read_text(encoding='utf-8')
  side[kind+'_prefix']={k:v for k,v in pre.items() if k!='stages'}
  side[kind+'_delta']={'question_ledger_delta':{k:v for k,v in post['question_ledger'].items() if pre['question_ledger'].get(k)!=v},'delivered_evidence_delta':{k:v for k,v in post['delivered_evidence'].items() if pre['delivered_evidence'].get(k)!=v},'revision_policy':post['revision_policy']}
  sources[kind+'_prefix']=[str(p/'PRE_L4.json')]+[str(p/f'{s}_RAW.md') for s in ['L1','L2','L3']];sources[kind+'_delta']=[str(p/'POST_L4.json'),str(p/'L4_RAW.md')]
 return parts,side,sources
def prepare_reference(row):
 dest=B/'inputs/reference'/row['case_id']
 if dest.exists():check(dest);return dest
 dest=raw_input(row,'reference')
 task=read(dest/'TASK.json');records=read(dest/'evidence_records.json')
 write(dest/'README.md','# Original execution evidence\nTask and raw records are provided below once. Images and neighboring video frames are available by ID; no diagnostic output is present.\n')
 write(dest/'INITIAL.txt',dumpstr(task)+'\n\nOriginal evidence index and raw records:\n'+dumpstr(records))
 seal(dest);return dest
def prepare_score(row):
 cid=row['case_id'];dest=B/'inputs/score'/cid
 if dest.exists():check(dest);return dest
 refpath=B/'references'/f'{cid}.json';assert sha(refpath)==read(refpath.with_suffix('.lock.json'))['sha256']
 parts,side,sources=extract(row);dest=raw_input(row,'score')
 # Resolve actually delivered supplemental evidence IDs without exposing path/method identity.
 records=read(dest/'evidence_records.json');byid={r['id']:r for r in records}
 for kind in ['fixed','active']:
  p=outcome(row,kind)
  for eid,e in read(p/'POST_L4.json')['delivered_evidence'].items():
   if eid in byid:continue
   r={'id':eid,'kind':e['kind'],'visibility':e['visibility'],'locator':e['locator']}
   image=p/'journal/delivered_images'/(e['payload_sha256']+'.png')
   if image.exists():
    assert sha(image)==e['payload_sha256'];rel='images/'+image.name
    if not (dest/rel).exists():shutil.copy2(image,dest/rel)
    r['image']=rel
   else:
    equivalent=next((b for b in read(B/'base_inputs'/cid/'bundle.json')['records'] if b['original_payload_sha256']==e['payload_sha256']),None)
    if equivalent and 'payload' in equivalent:r['payload']=equivalent['payload']
    else:r['payload_note']='Use this native source locator in original raw records; this delivery index is not physical truth.'
   records.append(r);byid[eid]=r
 # This new input is not yet sealed; the raw reference input remains unchanged.
 (dest/'evidence_records.json').write_text(dumpstr(records),encoding='utf-8')
 rng=random.Random(2026103106+int(cid[1:]));names=METHODS.copy();rng.shuffle(names)
 mapping={f'R{i+1:02d}':v for i,v in enumerate(names)}
 keys=list(parts);rng.shuffle(keys);filemap={k:f'D{rng.randrange(100000,999999)}.txt' for k in keys};assert len(set(filemap.values()))==len(keys)
 ranges={};redactions={};reconstruction={}
 for k in keys:
  clean,red=neutralize(parts[k]);assert restore(clean,red)==parts[k];write(dest/filemap[k],clean);redactions[k]=red
  # Restoration evidence uses exact byte offsets via original payload, not semantic paraphrase.
  reconstruction[k]={'original_sha256':hashlib.sha256(parts[k].encode()).hexdigest(),'neutral_sha256':sha(dest/filemap[k]),'sources':sources.get(k,[])}
  if k in side:
   cleanmeta,meta_red=neutralize(dumpstr(side[k]));write(dest/(filemap[k]+'.metadata.json'),cleanmeta);redactions[k+'_metadata']=meta_red
 for label,method in mapping.items():
  if method in ['direct','reflect']:ks=[method]
  else:
   kind,version=method.split('_');ks=[kind+'_prefix']+([kind+'_delta'] if version=='post' else [])
  ranges[label]={'ordered_sources':[filemap[k] for k in ks],'optional_metadata':[filemap[k]+'.metadata.json' for k in ks if k in side],'effective_content_rule':'Only included increments can explicitly revise included earlier statements; otherwise all included content remains effective.'}
 put(dest/'OUTPUT_RANGES.json',ranges);put(dest/'REFERENCE.json',read(refpath))
 put(B/'private'/f'{cid}_mapping.json',{'labels':mapping,'files':filemap,'redactions':redactions,'reconstruction':reconstruction})
 order=list(ranges);rng.shuffle(order)
 write(dest/'README.md','# Anonymous assessment\nUse the supplied complete substantive sources once. OUTPUT_RANGES defines each label; do not treat labels sharing a prefix as independent full-text files. Metadata is optional, source claims and raw evidence are distinct. Reading order: '+', '.join(order)+'.\n')
 initial=dumpstr(read(dest/'TASK.json'))+'\nREFERENCE\n'+dumpstr(read(refpath))+'\nOUTPUT_RANGES\n'+dumpstr(ranges)
 initial+='\n\n'+'\n\n'.join('SOURCE '+filemap[k]+'\n'+(dest/filemap[k]).read_text(encoding='utf-8') for k in keys)
 write(dest/'INITIAL.txt',initial)
 seal(dest);return dest
def select_audit(row):
 cid=row['case_id'];p=B/'audit_selection'/f'{cid}.json'
 if p.exists():return read(p)
 if cid not in read(B/'SELECTION.json')['audit_cases']:return None
 ref=read(B/'references'/f'{cid}.json');rng=random.Random(2026103104+int(cid[1:]));chosen={}
 for dim in ['LOCAL_EVENT','EVIDENCE_BOUNDARY']:
  ids=sorted(f['id'] for f in ref['supplement_facts'] if f['dimension']==dim and f['status']=='CONFIRMED')
  chosen[dim]=rng.choice(ids) if ids else None
 put(p,{'case_id':cid,'reference_sha256':sha(B/'references'/f'{cid}.json'),'chosen':chosen,'utc':now(),'before_main_scoring':not (RUNROOT/'score'/cid).exists()});assert read(p)['before_main_scoring']
 return read(p)
def prepare_audit(row):
 cid=row['case_id'];selection=select_audit(row);dest=B/'inputs/audit'/cid
 if not selection:return None
 if dest.exists():check(dest);return dest
 src=prepare_score(row);dest=raw_input(row,'audit');ref=read(src/'REFERENCE.json');ids=set(selection['chosen'].values())-{None}
 # Same full raw-evidence allowlist as the primary assessment, no primary conclusions.
 (dest/'evidence_records.json').write_bytes((src/'evidence_records.json').read_bytes())
 for p in (src/'images').glob('*.png'):
  if not (dest/'images'/p.name).exists():shutil.copy2(p,dest/'images'/p.name)
 ref['facts']=[];ref['supplement_facts']=[f for f in ref['supplement_facts'] if f['id'] in ids]
 put(dest/'REFERENCE.json',ref);ranges=read(src/'OUTPUT_RANGES.json');put(dest/'OUTPUT_RANGES.json',ranges)
 files=set()
 for r in ranges.values():files.update(r['ordered_sources']);files.update(r['optional_metadata'])
 for f in files:shutil.copy2(src/f,dest/f)
 # Deterministic lexical/ID excerpt retrieval; no primary-score or model summary is consulted.
 terms=set(re.findall(r'\b[A-Za-z]{5,}\b',dumpstr(ref))).difference({'evidence','statement','components','CONFIRMED','LOCAL_EVENT','EVIDENCE_BOUNDARY','required','observation','reference'})
 excerpts=[]
 for f in sorted(files):
  if f.endswith('.json'):continue
  s=(dest/f).read_text(encoding='utf-8');paras=s.split('\n\n');ranked=sorted(range(len(paras)),key=lambda i:(-sum(t.lower() in paras[i].lower() for t in terms),i))[:4]
  # Later increments are always supplied in full so an excerpt cannot hide an explicit revision.
  is_delta=any(len(r['ordered_sources'])==2 and r['ordered_sources'][1]==f for r in ranges.values())
  indexes=list(range(len(paras))) if is_delta else sorted({j for i in ranked for j in [max(0,i-1),i,min(len(paras)-1,i+1)]})
  excerpts.append('SOURCE '+f+' (search/read full file if needed; unshown text is not absent)\n'+'\n\n'.join(paras[i] for i in indexes))
 write(dest/'README.md','# Independent scoped audit\nOnly selected reference IDs, all six labels. No primary scores. Start with supplied relevant excerpts and full increments; full files remain searchable for unshown context.\n')
 write(dest/'INITIAL.txt',dumpstr(read(dest/'TASK.json'))+'\nREFERENCE\n'+dumpstr(ref)+'\nOUTPUT_RANGES\n'+dumpstr(ranges)+'\n'+'\n\n'.join(excerpts))
 seal(dest);return dest
