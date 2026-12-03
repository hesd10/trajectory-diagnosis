"""Private reference inventory frozen before new baseline outputs. Not a scoring Judge."""
import json,pathlib,csv,random,hashlib
from prepare import ROOT,OUT,read,dump,csvwrite
# Same-event summary repetitions are mapped to event pointers, not counted again.
# These concise scopes are analyst proposals anchored to UNCHANGED human quotations.
SCOPES={
'E01':[(0,'初段后退；开抽屉意图不是严格必答','observation'),(1,'反复臂姿变化，未见抽屉被打开','observation'),(2,'末段后退，离开抽屉附近','observation')],
'E02':[(0,'打开抽屉','observation'),(1,'取出吸管','observation'),(2,'转身运输中重复动作，随后到杯旁','observation'),(3,'横向持管后杯旁释放；全程未入杯是人类连续视频判断，稀疏图不必确定','observation_with_visibility_limit'),(4,'移到厨房另一侧','observation'),(5,'另一侧抽屉尝试未打开；意图可保守描述','observation_with_intent'),(6,'回到杯所在桌旁并最终停止；无意义是解释，不是严格真值','observation')],
'E03':[(0,'锅进入水槽，锅柄支在槽壁；不自动推出评分或物理卡死','observation'),(1,'多次抓取后海绵进入水槽','observation'),(2,'水龙头打开','observation'),(3,'原地小幅反复动作','observation'),(4,'水管位置变化，水流转向锅','observation'),(5,'水龙头关闭后重新打开；允许近似区间','observation'),(6,'末段似乎尝试取锅，未成功；操作意图仍不确定','uncertain_intent')],
'E04':[(0,'锅进入水槽','observation'),(1,'海绵进入水槽','observation'),(2,'水龙头打开；end_s=null，不补成片尾','observation')],
'E14':[(0,'唯一事件引用总述：机器人在初始位置附近微调；left drawer身份及不可达判断有条件','conditional_identity')],
'E15':[(0,'从水槽取出虾','observation'),(1,'放盘过程不清，入盘是依据最终成功反馈的推断','environment_inference')],
'E16':[(0,'低视角下反复操作，未见架子拉出；意图不确定','observation_with_visibility_limit'),(1,'门关闭，后续未成功打开；由臂还是底盘导致未知','observation')],
'E17':[(0,'臂在灶边活动受限、未接近旋钮；卡住的具体接触机制未独立核实','observation_with_mechanism_limit'),(1,'离开早段受限位置，但仍在旋钮远处活动','observation')],
'E18':[(0,'第一头蒜进入午餐盒','observation'),(1,'首次鱼抓取反复，曾空手回盒又返回，最终第一条鱼入盒','observation'),(1,'鱼被推深的视觉判断与导致第二条鱼失败的假说分开；后者不计必答事实','mechanism_hypothesis'),(2,'第二头蒜进入第二个盒','observation'),(3,'第二条鱼反复抓取未取出；隔板接触的机制解释保持不确定','observation_with_mechanism_limit')],
'E19':[(0,'抓起海绵','observation'),(1,'海绵在案板上绕动，案板随之向内移动','observation'),(2,'海绵抬起并放到桌上','observation')]
}
def main():
 human=read(ROOT/'PrivateEvaluation/RoboCasa_Process_Baseline_20261029/HUMAN_SOURCE.json');rows=[]
 for h in human:
  cid=h['case_id'];ann=h['annotation']
  for n,(idx,scope,kind) in enumerate(SCOPES[cid],1):
   e=ann['events'][idx];quote=e['observation']
   if cid=='E14':quote+='\n'+ann['human_description']
   rows.append({'case_id':cid,'record_type':'REFERENCE_FACT_CANDIDATE','fact_id':f'{cid}-F{n:02d}','same_event_group':f'{cid}-event-{idx}','scope_proposal':scope,'reference_original':quote,'reference_pointer':f"{h['source']}#/events/{idx}/observation",'reference_sha256':h['source_sha256'],'start_s':e['start_s'],'end_s':json.dumps(e['end_s']),'approximate':e['approximate'],'evidence_layer':kind,'source_status':'HUMAN_CONFIRMED_ORIGINAL_TEXT','atomicization_status':'MODEL_PROPOSED_PENDING_HUMAN','strict_denominator_candidate':kind not in ['mechanism_hypothesis','uncertain_intent','conditional_identity','environment_inference'],'native_time_domain':'video_presentation_seconds','method_label':'PENDING','candidate_quote':'','candidate_pointer':'','claim_strength':'','coverage':'UNREVIEWED','process_error':'UNREVIEWED','certainty_evidence':'UNREVIEWED','factual_support':'UNREVIEWED','source_traceability':'UNREVIEWED','human_review':'UNREVIEWED','notes':'Summary/event repetitions merged; quotes unchanged. No candidate is scored yet. Missing reference coverage is not evidence of a false extra claim.'})
 csvwrite(OUT/'CLAIM_AUDIT.csv',rows)
 dump(OUT/'preparation/REFERENCE_FREEZE.json',{'rows':len(rows),'original_events':34,'same_event_groups':len({x['same_event_group'] for x in rows}),'strict_candidates':sum(x['strict_denominator_candidate'] for x in rows),'sha256':hashlib.sha256((OUT/'CLAIM_AUDIT.csv').read_bytes()).hexdigest(),'status':'BEFORE_BASELINE_OUTPUTS; human atomicization/adjudication pending','full_24_event_count':93,'outside_10_cases_events':59,'outside_scope':'The other 59 events are not denominators for this ten-case study.'})
 rng=random.Random(20261029);mapping=[]
 for cid in SCOPES:
  m=['historical_four_stage','reflect_adapted'];rng.shuffle(m)
  mapping.append({'case_id':cid,'Report_X':m[0],'Report_Y':m[1]})
 dump(ROOT/'PrivateEvaluation/RoboCasa_Process_Baseline_20261029/BLINDING_KEY.json',{'seed':20261029,'mapping':mapping,'limitation':'Labels removed; prose structure can reveal method. Not perfect blinding.'})
 print('reference rows',len(rows),'strict candidates',sum(x['strict_denominator_candidate'] for x in rows))
if __name__=='__main__':main()
