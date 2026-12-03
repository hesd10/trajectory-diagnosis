"""One-time offline derivative assembly. No service calls."""
from pathlib import Path
import json,hashlib,shutil,difflib
H=Path(__file__).resolve().parent;ROOT=H.parents[1]
P=ROOT/'Reports/RoboCasa_DiagnosticV21_Development_20261117'
V=ROOT/'Reports/RoboCasa_DiagnosticV22_Dev8_20261118'
S=ROOT/'Reports/RoboCasa_SharedDraft_Pilot_20261118'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def write(n,s):(H/n).write_text(s,encoding='utf-8')
assert not (H/'FREEZE.json').exists()
CASES=['Q62','Q131','Q135','Q94','Q07','Q97','Q28','Q123']
for folder in ['engineering','generation_index','scores','private','hashes','inputs']:(H/folder).mkdir(exist_ok=True)
for n in ['GENERATION_PROMPT.txt','v2_session.py']:shutil.copyfile(P/n,H/n)
notice='Evidence access for this run is fixed. Use the supplied initial evidence package and reread only its delivered record IDs through base_records. Additional frames, crops, views, states and records are unavailable. Apply the same diagnostic stages and reporting contract to the available evidence, preserving specific unresolved gaps where necessary.'
write('CAPABILITY_NOTICE.txt',notice+'\n')
write('settings.py',"from pathlib import Path\nH=Path(__file__).resolve().parent\nROOT=H.parents[1]\nCASES="+repr(CASES)+"\nMODES=['fixed']\ndef cohort(cid):\n assert cid in CASES\n return 'development8'\ndef members(name):\n assert name=='development8'\n return CASES\n")
auth='User authorized exactly eight new original V2.1 fixed-evidence L1-L4 runs and eight fresh six-way reviews, 2026-11-18. Cases in frozen order: '+', '.join(CASES)+'. Reuse other five diagnoses. No new references, SharedDraft branches, robots, expanded trials, paper changes or further tuning. No token admission ceiling. Confirmed infrastructure failures only; unknown in-flight requests block duplicates.'
write('AUTHORIZATION.txt',auth)
put(H/'AUTHORIZATION_SOURCE.json',{'cases':CASES,'new_paths':8,'reviews':8,'sha256':sha(H/'AUTHORIZATION.txt'),'source':'Current explicit user instruction'})
write('gate_v22.py',(V/'gate_v22.py').read_text('utf-8').replace("a['new_paths']==16","a['new_paths']==8"))
manifest=read(V/'DEVELOPMENT_MANIFEST.json');assert manifest['ordered_cases']==CASES
for e in manifest['cases']:
 c=e['case_id'];e['v22_paths']={}
 for m in ['fixed','active']:
  ix=read(V/'generation_index'/f'{c}_{m}.json');e['v22_paths'][m]=ix
  e['source_hashes'][str(Path(ix['path'])/'RESULT_LOCK.json')]=ix['lock_sha256']
 e['previous_five_score']=str((V/'scores'/f'{c}.json').relative_to(ROOT))
 e['previous_five_mapping']=str((V/'private'/f'{c}_mapping.json').relative_to(ROOT))
 for n in ['previous_five_score','previous_five_mapping']:e['source_hashes'][e[n]]=sha(ROOT/e[n])
 e['source_hashes'][str(Path(e['comparison_active']['path'])/'RESULT_LOCK.json')]=sha(ROOT/e['comparison_active']['path']/'RESULT_LOCK.json')
manifest['scope']='Eight new V2.1 fixed complete runs; six-way same-round review. No SharedDraft diagnostic input.'
put(H/'DEVELOPMENT_MANIFEST.json',manifest)
policy={'case_id':'Q135','event_id':'K12','dimension':'BOUNDARY','status':'UNRESOLVED','all_labels':True,
 'instruction':'Before this review, K12 is registered as an unresolved reference boundary. Preserve the original reference text. Score K12 UNRESOLVED for every label. Suspected assertions depending on this same unresolved red-object identity/support issue also remain UNRESOLVED; unrelated evidence-supported errors are judged normally. MAIN/LOCAL denominators are unchanged. This is a new predeclared disposition, not an assertion that the historical protocol always contained it.',
 'source':str((S/'summary_pilot/REFERENCE_ISSUES.json').relative_to(ROOT)),'source_sha256':sha(S/'summary_pilot/REFERENCE_ISSUES.json')}
put(H/'KNOWN_REFERENCE_DISPOSITION.json',policy)

# Reuse tested lifecycle/access implementation, but the V2.1 contract and stage messages.
r=(V/'run_v2.py').read_text('utf-8')
r=r.replace('from v2_session import V2Session,PROMPT,CAPABILITY_NOTICE',"from v2_session import V2Session,PROMPT\nCAPABILITY_NOTICE=(H/'CAPABILITY_NOTICE.txt').read_text(encoding='utf-8')")
r=r.replace('robocasa-diagnosticv22-dev8-20261118','robocasa-v21fixed-sixway-20261118')
r=r.replace("assert capability in ['fixed','active']","assert capability=='fixed'")
r=r.replace('V2.2 contract','V2.1 contract')
r=r.replace("            if stage in ['L2','L4']:\n                inputs+=[{'type':'text','text':session.integration_instruction(stage)}]\n",'')
r=r.replace("            for st,d in state['stages'].items():session.submit(st,copy.deepcopy(d))","            for st,d in state['stages'].items():session.submit(st,copy.deepcopy(d))")
r=r.replace('from controller_v22 import main','from parallel_v22 import main')
r=r.replace("        put(out/'INPUT_RECEIPT.json',receipt)","        assert receipt==read(ROOT/entry['comparison_active']['path']/'INPUT_RECEIPT.json'),'Base differs from actual V2.1 active'\n        put(out/'INPUT_RECEIPT.json',receipt)\n        write(out/'CAPABILITY_NOTICE.txt',CAPABILITY_NOTICE)")
write('run_v2.py',r)

# Five -> six mechanical material adaptation. New fixed is distinct from V2.2 fixed.
s=(V/'score_v2.py').read_text('utf-8')
s=s.replace('Five anonymous','Six anonymous').replace("{'R01','R02','R03','R04','R05'}","{'R01','R02','R03','R04','R05','R06'}")
s=s.replace("{'direct','reflect','old_active','new_fixed','new_active'}","{'direct','reflect','v21_fixed','old_active','new_fixed','new_active'}")
s=s.replace("for m in ['fixed','active']","for m in ['fixed']")
s=s.replace("[('old_active',ROOT/entry['comparison_active']['path']),('new_fixed',generation_path(cid,'fixed')),('new_active',generation_path(cid,'active'))]","[('old_active',ROOT/entry['comparison_active']['path']),('v21_fixed',generation_path(cid,'fixed')),('new_fixed',ROOT/entry['v22_paths']['fixed']['path']),('new_active',ROOT/entry['v22_paths']['active']['path'])]")
s=s.replace("if name.startswith('new_'):verify_generation_binding(entry,p,name[4:])","if name=='v21_fixed':verify_generation_binding(entry,p,'fixed')")
s=s.replace("[ROOT/entry['comparison_active']['path'],generation_path(cid,'fixed'),generation_path(cid,'active')]","[ROOT/entry['comparison_active']['path'],generation_path(cid,'fixed'),ROOT/entry['v22_paths']['fixed']['path'],ROOT/entry['v22_paths']['active']['path']]")
s=s.replace('2026111803+','2026111806+').replace('==5','==6').replace('range(1,6)','range(1,7)').replace('all_five_complete_outputs_read','all_six_complete_outputs_read').replace('# Five anonymous','# Six anonymous')
s=s.replace("    rng=random.Random", "    if cid=='Q135':\n        policy=read(H/'KNOWN_REFERENCE_DISPOSITION.json')\n        put(dest/'REFERENCE_DISPOSITION.json',{k:policy[k] for k in ['case_id','event_id','dimension','status','all_labels','instruction']})\n    rng=random.Random")
s=s.replace("+'\\nOUTPUT_RANGES\\n'+js(ranges)","+'\\nPREDECLARED REFERENCE DISPOSITION\\n'+js(read(dest/'REFERENCE_DISPOSITION.json') if (dest/'REFERENCE_DISPOSITION.json').exists() else [])+'\\nOUTPUT_RANGES\\n'+js(ranges)")
s=s.replace("    errors=d['critical_errors'];", "    if cid=='Q135':\n        assert all(r['status']=='UNRESOLVED' for r in d['scores'] if r['event_id']=='K12'),'Predeclared common unresolved disposition not retained'\n    errors=d['critical_errors'];")
s=s.replace("or d['protocol_issues']","or d['protocol_issues'] or (cid=='Q135' and r['event_id']=='K12' and r['status']=='UNRESOLVED')")
write('score_v2.py',s)
prompt=(V/'SCORE_PROMPT.txt').read_text('utf-8').replace('five effective','six effective').replace('R01-R05','R01-R06').replace('all_five_complete_outputs_read','all_six_complete_outputs_read')
write('SCORE_PROMPT.txt',prompt)

parallel=(S/'parallel_v22.py').read_text('utf-8').replace('GENERATION_COMPLETE_pilot','GENERATION_COMPLETE_development8').replace('ANONYMOUS_COMPLETE_pilot','ANONYMOUS_COMPLETE_development8').replace('import finish_shared\n   finish_shared.main()','import finish_sixway\n   finish_sixway.main()')
write('parallel_v22.py',parallel)
for n in ['exit_check.py','report_v22.py']:shutil.copyfile(V/n,H/n)

# Report all comparisons within the same fresh review; old label differences use all five old methods.
t=(H/'report_v22.py').read_text('utf-8')
t=t.replace("e['historical_v21_score']","e['previous_five_score']").replace("e['historical_v21_mapping']","e['previous_five_mapping']")
t=t.replace("convert={'new_active':'old_active','direct':'direct','reflect':'reflect'}","convert={k:k for k in ['direct','reflect','old_active','new_fixed','new_active']}")
t=t.replace("methods=['direct','reflect','old_active','new_fixed','new_active']","methods=['direct','reflect','v21_fixed','old_active','new_fixed','new_active']")
start=t.index('            for m in methods[:-1]:');end=t.index("    csvout(out/'EVENT_SCORES.csv'",start)
t=t[:start]+'''            for after,before in [('old_active','v21_fixed'),('new_active','new_fixed'),('v21_fixed','direct'),('v21_fixed','reflect'),('v21_fixed','new_fixed')]:
                ts=sorted(vals[before].keys()&vals[after].keys());comparison=after+' - '+before
                pairs.append({'subset':subset,'dimension':dim,'comparison':comparison,'tasks':len(ts),'difference_pp':100*statistics.mean(vals[after][t]-vals[before][t] for t in ts) if ts else None})
                if subset=='ALL':diffs.extend({'task':t,'dimension':dim,'comparison':comparison,'difference_pp':100*(vals[after][t]-vals[before][t])} for t in ts)
'''+t[end:]
write('report_v22.py',t)
write('PROTOCOL.md', '''# V2.1固定补测与六方同轮比较

固定8例顺序：Q62、Q131、Q135、Q94、Q07、Q97、Q28、Q123。仅新增8条V2.1固定L1–L4，随后8次六方评审；全部8条生成锁定后才能评分。

V2.1核心prompt/session逐字节复制冻结版，独立CAPABILITY_NOTICE限定base_records。固定适配器来自已验证版本，禁止包外帧、裁剪、视角、日志/状态；无V2.2 integration scope，无SharedDraft初稿或L3起跑。生成gpt-6-astra/high，英文；评审gpt-6-astra/xhigh。新Thread不继承父会话，沿用任务专属SQLite和现有订阅，不复制凭据、不扩大权限。至多四槽。

旧五种诊断保持原文。V2.1主动Q07/Q97为先导，其余为开发结果，源绑定见manifest；SharedDraft诊断不参与。初始材料与各自V2.1主动receipt精确比较，包含状态、原始日志和工具视图，并非仅视频帧。

评分沿原五方必要成分、FULL/PARTIAL/MISSING/ERROR/UNRESOLVED和关键错误语义，仅改为六方。随机种子2026111806+case数，R01–R06及随机中性文件名。只有全部匿名结果锁后揭盲。原参考正文不改；Q135-K12 BOUNDARY另冻共同未决旁表，依赖同一身份/支撑争议的断言也保持未决，不改变MAIN/LOCAL分母。

每execution先算FULL/共同可判，再Task内平均、Task等权；不合成总分，不新增显著性检验。比较V2.1主动−固定、V2.2主动−固定及新V2.1固定对两基线和V2.2固定。旧五种内容未变而新评分变动只算评审波动。本轮固定/主动独立生成，不声称排除生成随机性。

正常阶段停止/验证保持。成功结果复用，确认服务端失败与进程退出后才能有限恢复；未知在途阻止重复派发。无token预算门槛。结束后退出、交付、不扩样、不调优，V2.1候选地位不变。
''')
put(H/'ASSEMBLY_SOURCES.json',{'V21':str(P.relative_to(ROOT)),'V22':str(V.relative_to(ROOT)),
 'core_prompt_sha256':sha(H/'GENERATION_PROMPT.txt'),'source_core_prompt_sha256':sha(P/'GENERATION_PROMPT.txt'),
 'session_sha256':sha(H/'v2_session.py'),'source_session_sha256':sha(P/'v2_session.py'),
 'generation_prompt_byte_identical':(H/'GENERATION_PROMPT.txt').read_bytes()==(P/'GENERATION_PROMPT.txt').read_bytes(),
 'session_byte_identical':(H/'v2_session.py').read_bytes()==(P/'v2_session.py').read_bytes()})
print(H)
if __name__=='__main__':pass
