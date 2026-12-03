"""One P1 L1 -> L2 -> L3 -> L4 contract, with a small persistent question ledger.

No network/model backend is implemented. S1-A exercises this same path using
explicit synthetic protocol fixtures. Structural validity is never human acceptance.
"""
import json
from pathlib import Path
from .core import BoundaryError, require, digest_obj, write_new, hash_bytes
from .evidence import finite

STAGES=('L1','L2','L3','L4')
PROMPT=Path(__file__).with_name('diagnostic_contract.md').read_text(encoding='utf-8')

def text(value,name):require(isinstance(value,str) and bool(value.strip()),'missing_text:'+name)
def exact(value,keys,name):require(isinstance(value,dict) and set(value)==set(keys),'invalid_fields:'+name)

class DiagnosticSession:
    def __init__(self,adapter,mode='no_model_engineering'):
        require(mode in ['no_model_engineering','codex_subscription_pilot'],'unknown_session_mode')
        self.mode=mode
        self.contract=PROMPT
        if mode=='codex_subscription_pilot':
            self.contract=PROMPT.replace(
                '本版本处于 S1-A 无模型工程模式；测试 fixture 不构成真实诊断。真实 Astra 模型、effort、预算和传输需 S1-B 单独授权。本轮没有模型 backend。工程结构检查不等于语义正确或人工 Accepted。',
                '本次为已授权的 Codex 订阅探索性 Pilot，模型 gpt-6-astra，effort high。不是严格盲测或独立 Heldout。结构检查不等于语义正确或人工 Accepted。')
        self.adapter=adapter;self.journal=adapter.journal;self.questions={};self.outputs={}
        live=mode=='codex_subscription_pilot'
        self.journal.record('diagnostic_session_started',mode=mode,prompt_sha256=hash_bytes(self.contract.encode('utf-8')),
                            model='gpt-6-astra' if live else None,effort='high' if live else None,
                            memory='none',model_calls=None if live else 0,tokens=None if live else 0,cost=None if live else 0,
                            human_accepted=False,semantic_validation='not_performed')

    @property
    def stage(self):return STAGES[len(self.outputs)] if len(self.outputs)<4 else 'complete'

    def question(self,question,gap,priority=1,alternatives=None):
        text(question,'question');text(gap,'gap');require(type(priority) is int and 1<=priority<=3,'priority_range')
        alternatives=[] if alternatives is None else alternatives
        require(isinstance(alternatives,list) and all(isinstance(x,str) for x in alternatives),'invalid_alternatives')
        qid=f'Q{len(self.questions)+1:03d}'
        q={'id':qid,'stage_created':self.stage,'question':question,'gap':gap,'priority':priority,
           'alternatives':alternatives,'evidence_refs':[],'tools':[],'observed_video_windows':[],
           'belief_before':'','belief_after':'','status':'open','unresolved_reason':''}
        self.questions[qid]=q;self.journal.record('question_created',question=q.copy());return qid

    def call(self,question_id,operation,arguments):
        require(question_id in self.questions,'unknown_question')
        require(self.stage!='complete','session_complete')
        if self.stage=='L1':
            require(operation in ['task','video_info','video_frames','state_image'],'L1_visual_evidence_only')
        wire=self.adapter.deliver(operation,arguments,question_id)
        meta=json.loads(json.loads(wire)['content'][0]['text']);q=self.questions[question_id]
        for r in meta['evidence']:
            if r['evidence_id'] not in q['evidence_refs']:q['evidence_refs'].append(r['evidence_id'])
        q['tools'].append({'operation':operation,'request_id':meta['request_id']})
        if operation=='video_frames':q['observed_video_windows'].append([arguments['start_s'],arguments['end_s']])
        self.journal.record('question_evidence_added',question=q.copy())
        return wire

    def revise(self,question_id,belief_before,belief_after,status,unresolved_reason=''):
        require(question_id in self.questions,'unknown_question')
        require(status in ['open','resolved','unknown'],'invalid_question_status')
        text(belief_after,'belief_after')
        require(isinstance(belief_before,str) and isinstance(unresolved_reason,str),'invalid_belief_or_reason')
        if status!='resolved':text(unresolved_reason,'unresolved_reason')
        if status=='resolved':require(bool(self.questions[question_id]['evidence_refs']),'resolved_without_evidence')
        q=self.questions[question_id];q.update(belief_before=belief_before,belief_after=belief_after,status=status,unresolved_reason=unresolved_reason)
        self.journal.record('question_belief_revised',question=q.copy())

    def prompt(self):
        require(self.stage!='complete','session_complete')
        return {'system_contract':self.contract,'stage':self.stage,'case_key':self.adapter.case['case_key'],
                'task_language':self.adapter.task_language,'prior_stages':self.outputs,'question_ledger':self.questions,
                'limitations':{'video_tool_mapping':'Unknown','model_backend':self.mode,
                'gold_access':'not_available','human_acceptance':'external_to_this_contract'}}

    def _refs(self,refs):
        require(isinstance(refs,list) and all(isinstance(r,str) for r in refs) and len(refs)==len(set(refs)),'invalid_or_duplicate_references')
        out=[]
        for eid in refs:
            require(eid in self.adapter.delivered,'reference_not_actually_delivered')
            ref=self.adapter.delivered[eid]
            require(ref['case_key']==self.adapter.case['case_key'],'cross_case_reference')
            out.append(ref)
        return out

    def _claim(self,c):
        exact(c,['claim_id','statement','status','evidence_refs','counterevidence_refs','alternatives','uncertainty','source_basis'],'claim')
        text(c['claim_id'],'claim_id');text(c['statement'],'statement')
        require(c['status'] in ['Observed','Suspected','Unknown'],'invalid_claim_status')
        require(c['source_basis'] in ['visual','tool_feedback','benchmark_feedback','historical_robot_text','mixed'],'invalid_source_basis')
        refs=self._refs(c['evidence_refs']);self._refs(c['counterevidence_refs'])
        require(isinstance(c['alternatives'],list) and all(isinstance(x,str) for x in c['alternatives']),'invalid_claim_alternatives')
        require(isinstance(c['uncertainty'],str),'invalid_uncertainty')
        if c['status']!='Unknown':require(bool(refs),'unsupported_claim_without_evidence')
        if c['status'] in ['Suspected','Unknown']:text(c['uncertainty'],'uncertainty')
        if c['source_basis']=='visual' and refs:require(all(r['kind'] in ['video_frame','state_image'] for r in refs),'nonvisual_evidence_claimed_as_vision')
        if c['source_basis']=='benchmark_feedback' and refs:require(all(r['visibility']=='benchmark_feedback' for r in refs),'wrong_benchmark_basis')
        if c['source_basis']=='historical_robot_text' and refs:require(all(r['kind']=='robot_model_text' for r in refs),'wrong_robot_text_basis')
        if c['source_basis']=='tool_feedback' and refs:
            require(all(r['kind'] in ['tool_call','state_robot','state_tool_feedback'] for r in refs),'benchmark_or_model_text_as_tool_feedback')

    def submit(self,stage,answer):
        require(stage==self.stage,'stage_order_violation')
        require(isinstance(answer,dict) and answer.get('case_key')==self.adapter.case['case_key'],'answer_case_mismatch')
        require(answer.get('stage')==stage,'answer_stage_mismatch')
        require(answer.get('mode')==self.mode,'s1a_no_model_mode_only' if self.mode=='no_model_engineering' else 'session_mode_mismatch')
        common=['case_key','stage','mode']
        claim_ids=[]
        if stage=='L1':
            exact(answer,common+['task_grounding','segments','coverage_gaps'],'L1')
            text(answer['task_grounding'],'task_grounding')
            require(isinstance(answer['segments'],list) and isinstance(answer['coverage_gaps'],list),'invalid_L1_lists')
            require(any(r['kind']=='video_frame' for r in self.adapter.delivered.values()),'L1_requires_actual_video_payload')
            previous=0
            for segment in answer['segments']:
                exact(segment,['start_s','end_s','description','evidence_refs','uncertainty'],'segment')
                lo,hi=segment['start_s'],segment['end_s']
                require(finite(lo) and finite(hi) and previous<=lo<=hi<=self.adapter.case['duration_s'],'invalid_segment_time')
                text(segment['description'],'segment_description');require(isinstance(segment['uncertainty'],str),'segment_uncertainty')
                refs=self._refs(segment['evidence_refs'])
                require(bool(refs) and all(r['kind']=='video_frame' for r in refs),'L1_video_caption_requires_video_refs')
                require(all(lo<=r['locator']['video_time_s']<=hi for r in refs),'citation_outside_segment')
                previous=hi
            for gap in answer['coverage_gaps']:text(gap,'coverage_gap')
            if not answer['segments']:require(bool(answer['coverage_gaps']),'empty_L1_requires_explicit_gap')
        elif stage=='L2':
            exact(answer,common+['findings','first_observed_deviation','limitations'],'L2')
            require(isinstance(answer['findings'],list),'invalid_findings')
            for c in answer['findings']:self._claim(c);claim_ids.append(c['claim_id'])
            require(answer['first_observed_deviation'] is None or isinstance(answer['first_observed_deviation'],dict),'invalid_first_deviation')
            if answer['first_observed_deviation'] is not None:
                loc=answer['first_observed_deviation'];exact(loc,['evidence_id','interpretation'],'deviation')
                self._refs([loc['evidence_id']]);text(loc['interpretation'],'deviation_interpretation')
            text(answer['limitations'],'limitations')
        elif stage=='L3':
            exact(answer,common+['hypotheses','causal_status','missing_evidence'],'L3')
            require(answer['causal_status'] in ['Unknown','Inconclusive','Hypothesis_only'],'causal_certainty_not_supported_by_observational_contract')
            require(isinstance(answer['hypotheses'],list) and isinstance(answer['missing_evidence'],list),'invalid_L3_lists')
            for h in answer['hypotheses']:
                exact(h,['claim','falsifier','required_validation','intervention_candidate','online_input_requirements'],'hypothesis')
                self._claim(h['claim']);claim_ids.append(h['claim']['claim_id'])
                require(h['claim']['status']!='Observed','mechanism_cannot_be_promoted_to_observation')
                require(bool(h['claim']['alternatives']),'hypothesis_requires_alternative')
                for k in ['falsifier','required_validation','intervention_candidate','online_input_requirements']:text(h[k],k)
            for gap in answer['missing_evidence']:text(gap,'missing_evidence')
        else:
            exact(answer,common+['claim_checks','unresolved_questions','limitations'],'L4')
            require(isinstance(answer['claim_checks'],list) and isinstance(answer['unresolved_questions'],list),'invalid_L4_lists')
            expected={c['claim_id'] for c in self.outputs['L2']['findings']}|{h['claim']['claim_id'] for h in self.outputs['L3']['hypotheses']}
            got=[]
            for check in answer['claim_checks']:
                exact(check,['claim_id','status','evidence_refs','counterevidence_refs','limitations'],'claim_check')
                got.append(check['claim_id']);require(check['status'] in ['traceable','insufficient','contradicted'],'invalid_check_status')
                self._refs(check['evidence_refs']);self._refs(check['counterevidence_refs']);text(check['limitations'],'check_limitations')
            require(len(got)==len(set(got)) and set(got)==expected,'L4_must_cover_all_L2_L3_claims')
            unresolved={qid for qid,q in self.questions.items() if q['status']!='resolved'}
            require(set(answer['unresolved_questions'])==unresolved,'unresolved_question_omission')
            text(answer['limitations'],'limitations')
        existing={c['claim_id'] for c in self.outputs.get('L2',{}).get('findings',[])}
        require(len(claim_ids)==len(set(claim_ids)) and not(existing&set(claim_ids)),'duplicate_claim_id')
        write_new(self.journal.output/f'{stage}.json',(json.dumps(answer,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
        self.outputs[stage]=json.loads(json.dumps(answer))
        self.journal.record('stage_structurally_validated',stage=stage,answer_sha256=digest_obj(answer),
                            human_accepted=False,semantic_validation='not_performed')
        if stage=='L4':self.finish()

    def finish(self):
        require(self.stage=='complete','incomplete_chain')
        report={'schema':'p1-s1-engineering-report-v1','case_key':self.adapter.case['case_key'],
            'identity':self.adapter.case['identity'],'cohort':self.adapter.case['cohort'],
            'video_sha256':self.adapter.case['video_sha256'],'mode':self.mode,
            'stages':self.outputs,'question_ledger':self.questions,'delivered_evidence':self.adapter.delivered,
            'human_accepted':False,'semantic_validation':'not_performed',
            'model_calls':None if self.mode=='codex_subscription_pilot' else 0,
            'tokens':None if self.mode=='codex_subscription_pilot' else 0,
            'cost':None if self.mode=='codex_subscription_pilot' else 0,
            'time_mapping':'video_to_tool_step_unknown','structural_contract_complete':True}
        name='pilot_report.json' if self.mode=='codex_subscription_pilot' else 'engineering_report.json'
        write_new(self.journal.output/name,(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode())
        self.journal.record('session_finished',human_accepted=False,model_calls=report['model_calls'],report_sha256=digest_obj(report))
        return report

    def tool_request(self,request):
        """Strict, bounded tool surface. No paths, URLs, shell, network or model calls."""
        exact(request,['question_id','operation','arguments'],'tool_request')
        return self.call(request['question_id'],request['operation'],request['arguments'])
