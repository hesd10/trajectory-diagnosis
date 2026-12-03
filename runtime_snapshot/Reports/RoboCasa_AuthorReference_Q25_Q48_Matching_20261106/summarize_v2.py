"""Post-lock deterministic export. No rejudging and no physical-error claims."""
import sys,json,csv,io,collections,statistics,random,hashlib,html,zipfile,pathlib
sys.dont_write_bytecode=True
import matching as m
B=m.B;ROOT=m.ROOT;METHODS=m.w.materials.METHODS
PAIRS=[('active_post','direct'),('active_post','reflect'),('active_pre','fixed_pre'),('active_post','fixed_post'),('fixed_post','fixed_pre'),('active_post','active_pre')]
def save(name,text):
 text=text.replace('\r\n','\n')
 p=B/name
 if p.exists():assert p.read_text(encoding='utf-8')==text,'Export differs: '+name
 else:m.write(p,text)
def jsave(name,x):save(name,json.dumps(x,ensure_ascii=False,indent=2))
def csvsave(name,rows,fields=None):
 s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows);save(name,s.getvalue())
def locate(cid,quote):
 p=B/'inputs/score'/cid/quote['source'];s=p.read_text(encoding='utf-8');excerpt=quote['excerpt']
 forms=[('EXACT',excerpt),('JSON_ESCAPED_REPRESENTATION',json.dumps(excerpt,ensure_ascii=False)[1:-1])]
 for mode,t in forms:
  if t and t in s:
   indexes=[];start=0
   while (i:=s.find(t,start))>=0:
    indexes.append({'char_start':i,'char_end_exclusive':i+len(t),'line_start':s[:i].count('\n')+1});start=i+len(t)
   return {'status':'LOCATED','form':mode,'positions':indexes,'source_sha256':m.sha(p),'original_quote_unchanged':True}
 return {'status':'UNLOCATED','source_sha256':m.sha(p),'note':'Literal quote not located; original model quote preserved for author check, not fabricated or accepted as verified.'}
def main():
 marker=m.read(B/'ANONYMOUS_COMPLETION.json');assert marker['cases']==list(m.CASES)
 for rel,h in marker['files'].items():assert m.sha(B/rel)==h
 assert all(m.q.accepted(cid,'score') for cid in m.CASES)
 m.w.verify_freeze();rows=[];case_rows=[];citations=[];reference={};maps={};all_scores={}
 for cid in m.CASES:
  ref=m.read(B/'references'/f'{cid}.json');reference[cid]=ref
  labels=m.q.verify_mapping(cid)['labels'];maps[cid]=labels
  result=m.read(B/'scores'/f'{cid}.json');all_scores[cid]=result
  units={u['unit_id']:u for u in ref['units']}
  for s in result['scores']:
   unit=units[s['event_id']];assert unit['role_code'] in {'M','L'}
   located=[{'quote':quote,'lookup':locate(cid,quote)} for quote in s['quotes']]
   citations.append({'case_id':cid,'label':s['label'],'event_id':s['event_id'],'citations':located})
   rows.append({'case_id':cid,'task':ref['identity']['task'],'split':ref['identity']['split'],'execution_id':ref['identity']['execution_id'],'method':labels[s['label']],'label':s['label'],'event_id':s['event_id'],'dimension':unit['role_code'],'status':s['status'],'author_event':unit['candidate_text'],'author_quote':unit['author_quote'],'scope_note':unit['scope_note'],'quotes':json.dumps(s['quotes'],ensure_ascii=False),'missing_components':json.dumps(s['missing_components'],ensure_ascii=False),'reason':s['reason'],'citation_unlocated':sum(x['lookup']['status']=='UNLOCATED' for x in located)})
  for method in METHODS:
   for dim in ['M','L']:
    rr=[r for r in rows if r['case_id']==cid and r['method']==method and r['dimension']==dim];counts=collections.Counter(r['status'] for r in rr)
    case_rows.append({'case_id':cid,'task':ref['identity']['task'],'split':ref['identity']['split'],'method':method,'dimension':dim,'event_denominator':len(rr),**{s:counts[s] for s in ['FULL','PARTIAL','MISSING','CONTRADICTS_REFERENCE']},'full_rate':counts['FULL']/len(rr) if rr else None})
 assert len(rows)==408 and sum(r['dimension']=='M' for r in rows)==372 and sum(r['dimension']=='L' for r in rows)==36
 csvsave('EVENT_MATCHES.csv',rows);csvsave('TASK_RESULTS.csv',case_rows);jsave('CITATION_LOCATIONS.json',citations)
 table=[]
 for method in METHODS:
  r={'method':method}
  for dim in ['M','L']:
   rr=[x for x in case_rows if x['method']==method and x['dimension']==dim];valid=[x for x in rr if x['full_rate'] is not None]
   r.update({dim+'_task_denominator':len(valid),dim+'_event_denominator':sum(x['event_denominator'] for x in rr),dim+'_task_equal_FULL':statistics.mean(x['full_rate'] for x in valid),**{dim+'_'+s:sum(x[s] for x in rr) for s in ['FULL','PARTIAL','MISSING','CONTRADICTS_REFERENCE']}})
  table.append(r)
 csvsave('SIX_METHOD_TABLE.csv',table)
 paired=[];changes=[]
 for a,b in PAIRS:
  for cid in m.CASES:
   for dim in ['M','L']:
    aa=next(r for r in case_rows if (r['case_id'],r['method'],r['dimension'])==(cid,a,dim));bb=next(r for r in case_rows if (r['case_id'],r['method'],r['dimension'])==(cid,b,dim))
    paired.append({'case_id':cid,'task':aa['task'],'dimension':dim,'a':a,'b':b,'a_full_rate':aa['full_rate'],'b_full_rate':bb['full_rate'],'a_minus_b':aa['full_rate']-bb['full_rate'] if aa['full_rate'] is not None else None,'event_denominator':aa['event_denominator']})
   byevent={}
   for r in rows:
    if r['case_id']==cid and r['method'] in [a,b]:byevent.setdefault(r['event_id'],{})[r['method']]=r
   for eid,rr in byevent.items():
    if rr[a]['status']!=rr[b]['status']:changes.append({'case_id':cid,'event_id':eid,'dimension':rr[a]['dimension'],'a':a,'b':b,'a_label':rr[a]['label'],'b_label':rr[b]['label'],'a_status':rr[a]['status'],'b_status':rr[b]['status'],'a_quotes':rr[a]['quotes'],'b_quotes':rr[b]['quotes'],'a_reason':rr[a]['reason'],'b_reason':rr[b]['reason']})
 csvsave('TASK_PAIRED_DIFFERENCES.csv',paired)
 csvsave('CHANGED_ITEMS.csv',changes,['case_id','event_id','dimension','a','b','a_label','b_label','a_status','b_status','a_quotes','b_quotes','a_reason','b_reason'])
 # Priority set is all anonymous disagreements; agreement subsample independent of winning method.
 groups={}
 for r in rows:groups.setdefault((r['case_id'],r['event_id']),[]).append(r)
 disagreement=sorted(k for k,v in groups.items() if len({x['status'] for x in v})>1)
 agreement=sorted(set(groups)-set(disagreement));rng=random.Random(2026110602);sample=sorted(rng.sample(agreement,min(12,len(agreement))))
 selection={'rule':'All six-label status disagreements plus seed-fixed sample of up to12 unanimous events. No outcome-direction selection.','seed':2026110602,'disagreement_events':[list(k) for k in disagreement],'random_unanimous_events':[list(k) for k in sample]};jsave('AUTHOR_SPOTCHECK_SELECTION.json',selection)
 audit=[]
 for key in disagreement+sample:
  for r in sorted(groups[key],key=lambda x:x['label']):audit.append({k:r[k] for k in ['case_id','event_id','label','dimension','author_event','author_quote','scope_note','status','quotes','missing_components','reason']}|{'selection':'disagreement' if key in disagreement else 'random_unanimous','author_decision':'','author_comment':''})
 csvsave('AUTHOR_SPOTCHECK.csv',audit);make_html(audit,citations)
 # AI-reference tables are exported separately after both sides lock; never read AI scores here.
 jsave('AI_REFERENCE_SEPARATION.json',{'AI_scores_read_by_matcher_or_this_export':False,'combined_export_pending_separate_postlock_step':True})
 cost=m.q.costs();jsave('COSTS.json',cost)
 unresolved=[c for c in citations if any(x['lookup']['status']=='UNLOCATED' for x in c['citations'])]
 jsave('CITATION_REVIEW_NEEDED.json',unresolved)
 lines=['# Q25–Q48 作者人工参考：24例六输出匹配','', '状态：**单一作者人工参考，Astra语义匹配，待作者抽查**。24/24例匹配完成，复用144份诊断，未生成新诊断或机器人轨迹。71项确认内容中，62项主要过程和6项补充细节计分，3项未决只供上下文。','', '| 输出 | 主要FULL / PARTIAL / MISSING / 冲突 | 主要Task等权FULL | 补充FULL / PARTIAL / MISSING / 冲突 | 补充Task等权FULL |','|---|---|---:|---|---:|']
 for r in table:lines.append(f"| {r['method']} | "+' / '.join(str(r['M_'+s]) for s in ['FULL','PARTIAL','MISSING','CONTRADICTS_REFERENCE'])+f" | {r['M_task_equal_FULL']:.2%} | "+' / '.join(str(r['L_'+s]) for s in ['FULL','PARTIAL','MISSING','CONTRADICTS_REFERENCE'])+f" | {r['L_task_equal_FULL']:.2%} |")
 lines+=['','每个方法主要事件分母62，覆盖24个独立Task；补充事件分母6，覆盖6个独立Task。先算每Task FULL率再等权平均，未按事件数量加权。总计408条判定（372主要、36补充）。冲突只是与作者参考不一致，没有据此认定物理事实错误。','', '## 预定配对','', '| A−B | 主要平均差值 / Task数 | 补充平均差值 / Task数 |','|---|---:|---:|']
 for a,b in PAIRS:
  pp={dim:[x['a_minus_b'] for x in paired if x['a']==a and x['b']==b and x['dimension']==dim and x['a_minus_b'] is not None] for dim in ['M','L']}
  lines.append(f"| {a} − {b} | {100*statistics.mean(pp['M']):+.2f}百分点 / {len(pp['M'])} | {100*statistics.mean(pp['L']):+.2f}百分点 / {len(pp['L'])} |")
 lines+=['','逐任务差值见TASK_PAIRED_DIFFERENCES.csv。所有状态改变条目与双方引文见CHANGED_ITEMS.csv，包括固定/主动和L4前后；未将先错后改本身作为额外加分。','', '## 作者抽查与限制','',f'抽查包含{len(disagreement)}个分歧事件，另固定随机抽取{len(sample)}个一致事件，均展示六个匿名输出。打开AUTHOR_SPOTCHECK.html，可填写裁决并下载批注JSON；也提供空白裁决栏CSV。该页不加载方法映射或旧分数。',f'有{len(unresolved)}条匹配的引文未能通过精确文字搜索定位，详见CITATION_REVIEW_NEEDED.json；不得将其当作已核实引文。其他引文附实际字符/行定位及原始评委位置说明。','', '旧AI参考结果单独保留在OLD_AI_REFERENCE_RESULTS.csv，参考来源与事件清单不同，分数变化不表示诊断能力提高。本轮未新增AI投票或作者验收；人工参考不是独立盲标Gold，资料结构仍可能透露方法。不能将局部6项或432项判定视为432个独立实验。','', '## 资源与恢复','',f"已知累计 {cost['known_total_tokens']:,} tokens；缺回执尝试{len(cost['missing_receipts'])}，失败Turn最终用量不完整记录{len(cost['failed_turn_final_usage_unknown'])}。按唯一Thread累计回执去重，不额外叠加cached或reasoning。缺失量不记零。",f"尝试活跃耗时合计 {sum(a['elapsed_s'] or 0 for a in cost['attempts'])/3600:.2f}小时。原始回答、工具访问、终态、配置和用量均保留。工程协调开销未单独计量。",'', '输入ZIP哈希与作者确认见CONFIRMATION.json；原pending元数据在sources中保留，新的确认记录源于作者本轮明确指令。Q10-02/Q10-03按生菜匹配；Q08压到底及Q18条件设想不进入确定事实分母。']
 lines=[line.replace('旧AI参考结果单独保留在OLD_AI_REFERENCE_RESULTS.csv，参考来源与事件清单不同，分数变化不表示诊断能力提高。','AI参考结果在独立后处理阶段汇总，本匹配导出不读取AI成绩，两侧分母不混合。').replace('432项判定视为432个独立实验','408项判定视为408个独立实验') for line in lines]
 lines[-1]='确认文件和输入Hash见CONFIRMATION.json，完整原件在sources中。Q25按夹子、Q28按青柠及作者范围注记匹配；3项U不进入确定事实分母。'
 save('RESULTS.md','\n'.join(lines)+'\n')
 save('INDEX.md','# 阅读说明\n\n先读RESULTS.md和SIX_METHOD_TABLE.csv。AUTHOR_SPOTCHECK.html是匿名作者抽查页，批注需下载JSON交回。EVENT_MATCHES.csv含408项；CITATION_LOCATIONS.json列实际引文定位。references为确认副本，sources保留原上传文件。private仅供锁定后追溯，评委不可访问。AI侧独立后处理，不能把两侧分母混合。原视频不重复打包，本匹配无图像工具。实际导出入口summarize_v2.py替代未运行的旧文案模板，见EXPORT_ADAPTATION.json。\n')

def make_html(rows,citations):
 lookup={(x['case_id'],x['event_id'],x['label']):x for x in citations};groups={}
 for r in rows:groups.setdefault((r['case_id'],r['event_id']),[]).append(r)
 esc=html.escape;body=[]
 for (cid,eid),items in groups.items():
  r=items[0];body.append(f'<section><h2>{esc(cid)} · {esc(eid)}</h2><p><b>作者原句：</b>{esc(r["author_quote"])}</p><p><b>确认事件：</b>{esc(r["author_event"])}</p><p>{esc(r["scope_note"])}</p><div class="grid">')
  for x in items:
   excerpts=[]
   for z in lookup[cid,eid,x['label']]['citations']:
    quote=z['quote'];loc=z['lookup'];pos='、'.join(str(p['line_start']) for p in loc.get('positions',[]))
    excerpts.append(f'<blockquote>{esc(quote["excerpt"])}</blockquote><small>{esc(quote["source"])} · {esc(quote["location"])} · 定位{esc(loc["status"])} · 行{esc(pos)}</small>')
   key=cid+'_'+eid+'_'+x['label'];body.append(f'<article><h3>{esc(x["label"])} · {esc(x["status"])}</h3>'+''.join(excerpts)+f'<p>{esc(x["reason"])}</p><p>缺失成分：{esc(x["missing_components"])}</p><label>作者裁决（留空待审）<input data-key="{key}_decision"></label><label>批注<textarea data-key="{key}_comment"></textarea></label></article>')
  body.append('</div></section>')
 page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>作者参考匹配 · 匿名抽查</title><style>body{max-width:1450px;margin:30px auto;padding:15px;font:15px/1.7 system-ui;color:#263b38;background:#f5f7f5}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}section{border-top:2px solid #b6cbc3;margin-top:30px}article{background:white;padding:16px;border:1px solid #d9e1dd;border-radius:8px;overflow-wrap:anywhere}blockquote{white-space:pre-wrap;margin:12px 0;padding:10px;border-left:3px solid #648879;background:#eef3ef}small{color:#61766d}label{display:block;margin-top:10px}input,textarea{display:block;width:95%;padding:8px;font:inherit}textarea{height:80px}button{padding:10px;margin-right:12px}header{position:sticky;top:0;background:#f5f7f5;padding:12px;border-bottom:1px solid #ccc}@media(max-width:900px){.grid{grid-template-columns:1fr}}</style><header><b>单一作者人工参考，Astra语义匹配，待作者抽查</b><p>编号逐案例独立，不对应固定方法。冲突并非已核实物理错误。批注保存在本浏览器；完成后请下载JSON交回。</p><button id="export">下载我的裁决JSON</button><span id="status"></span></header>'''+''.join(body)+'''<script>
const key='author-matching-q25q48-20261106-spotcheck-v1';let notes={};try{notes=JSON.parse(localStorage.getItem(key)||'{}')}catch(e){}for(const e of document.querySelectorAll('[data-key]')){e.value=notes[e.dataset.key]||'';e.oninput=()=>{notes[e.dataset.key]=e.value;try{localStorage.setItem(key,JSON.stringify(notes));document.getElementById('status').textContent='批注已保存在此浏览器，请另行下载'}catch(x){document.getElementById('status').textContent='浏览器保存失败，请立即下载批注'}};}document.getElementById('export').onclick=()=>{let a=document.createElement('a'),u=URL.createObjectURL(new Blob([JSON.stringify({source:'author spot-check',saved_at:new Date().toISOString(),notes},null,2)],{type:'application/json'}));a.href=u;a.download='AUTHOR_SPOTCHECK_DECISIONS.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};
</script></html>'''
 save('AUTHOR_SPOTCHECK.html',page)

def package():
 files={}
 for p in B.rglob('*'):
  if p.is_file() and p.suffix!='.zip' and not any(x in {'__pycache__','engineering'} for x in p.relative_to(B).parts) and p.name not in {'INITIAL.txt','PACKAGE_HASHES.json','PACKAGE_VALIDATION.json'}:files['review/'+p.relative_to(B).as_posix()]=p
 for p in m.RUN.rglob('*'):
  if p.is_file() and p.name!='controller.lock' and p.suffix not in {'.stdout','.stderr'}:files['runs/'+p.relative_to(m.RUN).as_posix()]=p
 hashes={name:{'sha256':m.sha(p),'bytes':p.stat().st_size} for name,p in files.items()};jsave('PACKAGE_HASHES.json',hashes)
 target=B/'ROBOCASA_AUTHOR_MATCHING_Q25_Q48_20261106.zip'
 with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name,p in files.items():z.write(p,name)
  z.write(B/'PACKAGE_HASHES.json','PACKAGE_HASHES.json')
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  for name,h in hashes.items():assert hashlib.sha256(z.read(name)).hexdigest()==h['sha256']
 jsave('PACKAGE_VALIDATION.json',{'path':str(target),'sha256':m.sha(target),'bytes':target.stat().st_size,'files':len(files)+1,'crc_and_hashes':'PASS'})
if __name__=='__main__':main()
