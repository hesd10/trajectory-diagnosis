"""V2.2: sourced premise checks; retain V2 event and evidence contracts."""
import copy,json
from pathlib import Path
from s1_diagnostics.chain import DiagnosticSession, exact, text
from s1_diagnostics.core import require,write_new,digest_obj
from s1_diagnostics.evidence import finite

PROMPT=Path(__file__).with_name('GENERATION_PROMPT.txt').read_text(encoding='utf-8')
COMMON=['case_key','stage','mode']
CAPABILITY_NOTICE="Both capabilities use the same stages and reasoning checks. Fixed permits only base_records re-reading of the common initial package, without new frames, crops, views or records. Active additionally permits the original execution-bound evidence operations. If evidence is unavailable, record the specific gap and finish normally; do not repeat blocked operations."
INTEGRATION_SCOPES={'relation_retention','consequential_conflicts','source_strength'}

class V2Session(DiagnosticSession):
    def __init__(self,adapter,mode='codex_subscription_pilot'):
        super().__init__(adapter,mode)
        self.contract=PROMPT
        self.journal.record('v22_contract_selected',contract_sha256=digest_obj(PROMPT))

    def call(self,question_id,operation,arguments):
        require(question_id in self.questions,'unknown_question')
        require(self.stage!='complete','session_complete')
        # V2 L1 may integrate the same raw logs already supplied in the common pack.
        # Adapter itself enforces single execution, original operation allowlist and sources.
        wire=self.adapter.deliver(operation,arguments,question_id)
        meta=json.loads(json.loads(wire)['content'][0]['text']);q=self.questions[question_id]
        for r in meta['evidence']:
            if r['evidence_id'] not in q['evidence_refs']:q['evidence_refs'].append(r['evidence_id'])
        q['tools'].append({'operation':operation,'request_id':meta['request_id']})
        if operation=='video_frames':q['observed_video_windows'].append([arguments['start_s'],arguments['end_s']])
        self.journal.record('question_evidence_added',question=copy.deepcopy(q))
        return wire

    def prompt(self):
        return {'stage':self.stage,'case_key':self.adapter.case['case_key'],
                'task_language':self.adapter.task_language,'prior_stages':self.outputs,
                'question_ledger':self.questions,'system_contract':self.contract,'evidence_capability':getattr(self,'evidence_capability',None)}

    def events(self,events):
        require(isinstance(events,list) and bool(events),'events_required')
        ids=[]
        for e in events:
            exact(e,['event_id','statement','status','source_basis','evidence_refs','counterevidence_refs','uncertainty','time_domains'],'event')
            text(e['event_id'],'event_id');ids.append(e['event_id'])
            c={k:v for k,v in e.items() if k not in ['event_id','time_domains']}
            c.update(claim_id=e['event_id'],alternatives=[]);self._claim(c)
            require(isinstance(e['time_domains'],list),'time_domains_list')
            refs=self._refs(e['evidence_refs'])
            for t in e['time_domains']:
                exact(t,['domain','start','end'],'time_domain')
                require(t['domain'] in ['video_seconds','tool_step','stream_line'],'unknown_time_domain')
                require(finite(t['start']) and finite(t['end']) and 0<=t['start']<=t['end'],'invalid_time_range')
                if t['domain']=='video_seconds':require(t['end']<=self.adapter.case['duration_s'],'time_outside_video')
                if t['domain']!='video_seconds':require(type(t['start']) is int and type(t['end']) is int,'discrete_time_domain')
                key={'video_seconds':'video_time_s','tool_step':'tool_step','stream_line':'stream_lines'}[t['domain']]
                locations=[r['locator'].get(key, r['locator'].get('stream_line')) for r in refs
                           if key in r['locator'] or (key=='stream_lines' and 'stream_line' in r['locator'])]
                require(bool(locations),'time_domain_requires_matching_source')
                values=[n for x in locations for n in (x if isinstance(x,list) else [x])]
                require(any(finite(v) and t['start']<=v<=t['end'] for v in values),'time_range_without_cited_observation')
        require(len(ids)==len(set(ids)),'duplicate_event_id')
        return {e['event_id']:e for e in events}

    def revisions(self,changes,before,after):
        require(isinstance(changes,list),'revisions_list');seen=set()
        for r in changes:
            exact(r,['event_id','action','reason','evidence_refs'],'revision')
            eid=r['event_id'];require(eid not in seen,'duplicate_revision');seen.add(eid)
            require(r['action'] in ['add','revise','retract'],'revision_action');text(r['reason'],'revision_reason')
            require(bool(self._refs(r['evidence_refs'])),'revision_requires_evidence')
            if r['action']=='add':require(eid not in before and eid in after,'invalid_add')
            elif r['action']=='retract':require(eid in before and eid not in after,'invalid_retract')
            else:require(eid in before and eid in after and before[eid]!=after[eid],'invalid_revise')
        changed={k for k in set(before)|set(after) if before.get(k)!=after.get(k)}
        require(seen==changed,'changed_events_require_explicit_revision')

    def checks(self,rows,name):
        require(isinstance(rows,list) and bool(rows),name+'_required')
        for r in rows:
            exact(r,['scope','finding','evidence_refs','remaining_gap'],name)
            text(r['scope'],'scope');text(r['finding'],'finding');self._refs(r['evidence_refs'])
            require(isinstance(r['remaining_gap'],str),'remaining_gap_string')

    def premises(self,rows,event_ids,expected_ids=None):
        require(isinstance(rows,list),'premise_checks_list');ids=[]
        for p in rows:
            exact(p,['premise_id','statement','event_ids','question_ids','evidence_refs',
                     'counterevidence_refs','judgment','retained_observation','implication'],'premise_check')
            text(p['premise_id'],'premise_id');ids.append(p['premise_id'])
            for key in ['statement','retained_observation','implication']:text(p[key],key)
            require(isinstance(p['event_ids'],list) and bool(p['event_ids']) and set(p['event_ids'])<=set(event_ids),'premise_event_binding')
            require(isinstance(p['question_ids'],list) and set(p['question_ids'])<=set(self.questions),'premise_question_binding')
            refs=self._refs(p['evidence_refs']);counter=self._refs(p['counterevidence_refs'])
            require(bool(refs or counter),'premise_requires_original_evidence')
            require(p['judgment'] in ['supported','limited','not_established','contradicted'],'premise_judgment')
        require(len(ids)==len(set(ids)),'duplicate_premise_id')
        if expected_ids is not None:require(set(ids)==set(expected_ids),'recheck_all_prior_premises')
        return set(ids)

    def integration_instruction(self,stage):
        require(stage in ['L2','L4'],'integration_stage')
        prior='L1' if stage=='L2' else 'L2'
        ids=[e['event_id'] for e in self.outputs[prior]['events']]
        return ('Before submission, reconcile the existing '+prior+' events '+', '.join(ids)+
          ' against the integrated account. Use three concise existing '+
          ('phase_checks' if stage=='L2' else 'omission_checks')+
          ' rows with exact scopes relation_retention, consequential_conflicts, source_strength. '+
          'Their findings identify relevant event IDs, retained relations or specific narrowing, '+
          'and material conflicts/source upgrades or explicitly none found. Cite original evidence, '+
          'not prior labels as proof. Do not repeat the event table or invent an issue. '+
          'Write changes into the events and report with existing explicit revisions; '+
          'these checks are process receipts, not proof of semantic correctness.')

    def integration_checks(self,stage,answer):
        rows=answer.get('phase_checks' if stage=='L2' else 'omission_checks',[])
        scopes=[r.get('scope') for r in rows]
        require(all(scopes.count(s)==1 for s in INTEGRATION_SCOPES),'integration_checks_missing_or_duplicate')
        for r in rows:
            if r.get('scope') in INTEGRATION_SCOPES:
                require(bool(self._refs(r.get('evidence_refs',[]))),'integration_check_original_evidence_required')
        # Structural linkage only: never grade semantic preservation using keywords.
        if stage=='L4':
            import re
            report=answer.get('final_report','')
            for e in answer.get('final_events',[]):
                require(re.search(r'(?<![A-Za-z0-9_-])'+re.escape(e['event_id'])+r'(?![A-Za-z0-9_-])',report) is not None,'final_narrative_event_link_missing')

    def submit(self,stage,answer):
        require(stage==self.stage,'stage_order_violation')
        require(isinstance(answer,dict) and answer.get('case_key')==self.adapter.case['case_key'],'answer_case_mismatch')
        require(answer.get('stage')==stage and answer.get('mode')==self.mode,'stage_or_mode_mismatch')
        if stage in ['L2','L4']:self.integration_checks(stage,answer)
        if stage in ['L1','L2']:
            fields=['task_grounding','objects','events','phase_checks','query_updates','process_report','coverage_gaps']
            if stage=='L2':fields+=['revisions']
            exact(answer,COMMON+fields,stage)
            text(answer['task_grounding'],'task_grounding');text(answer['process_report'],'process_report')
            require(isinstance(answer['objects'],list) and isinstance(answer['coverage_gaps'],list),'lists_required')
            after=self.events(answer['events']);self.checks(answer['phase_checks'],'phase_checks')
            require(isinstance(answer['query_updates'],list),'query_updates_list')
            for u in answer['query_updates']:
                exact(u,['question_id','observation','event_ids','evidence_refs','remaining_gap'],'query_update')
                require(u['question_id'] in self.questions,'query_update_unknown_question');text(u['observation'],'observation')
                require(isinstance(u['event_ids'],list) and set(u['event_ids'])<=set(after),'query_update_unknown_event')
                refs=self._refs(u['evidence_refs']);require(bool(refs),'query_update_requires_returned_evidence')
                require(set(u['evidence_refs'])<=set(self.questions[u['question_id']]['evidence_refs']),'query_update_not_from_query')
                require(bool(u['event_ids']) or bool(u['remaining_gap']),'query_update_missing_integration_or_gap')
            if stage=='L2':self.revisions(answer['revisions'],{e['event_id']:e for e in self.outputs['L1']['events']},after)
        elif stage=='L3':
            exact(answer,COMMON+['hypotheses','causal_status','missing_evidence','premise_checks'],'L3')
            premise_ids=self.premises(answer['premise_checks'],{e['event_id'] for e in self.outputs['L2']['events']})
            require(answer['causal_status'] in ['Unknown','Inconclusive','Hypothesis_only'],'observational_causal_limit')
            require(isinstance(answer['hypotheses'],list) and isinstance(answer['missing_evidence'],list),'L3_lists')
            ids=[]
            for h in answer['hypotheses']:
                exact(h,['claim','falsifier','required_validation','intervention_candidate','online_input_requirements','premise_ids'],'hypothesis')
                require(isinstance(h['premise_ids'],list) and bool(h['premise_ids']) and set(h['premise_ids'])<=premise_ids,'hypothesis_premise_binding')
                self._claim(h['claim']);ids.append(h['claim']['claim_id'])
                require(h['claim']['status']!='Observed' and bool(h['claim']['alternatives']),'mechanism_not_observed_requires_alternative')
                for k in ['falsifier','required_validation','intervention_candidate','online_input_requirements']:text(h[k],k)
            require(len(ids)==len(set(ids)) and not(set(ids)&{e['event_id'] for e in self.outputs['L2']['events']}),'duplicate_claim_id')
        else:
            exact(answer,COMMON+['claim_checks','omission_checks','revisions','final_events','final_report','unresolved_questions','limitations','premise_checks'],'L4')
            before={e['event_id']:e for e in self.outputs['L2']['events']};after=self.events(answer['final_events'])
            self.premises(answer['premise_checks'],set(before)|set(after),{p['premise_id'] for p in self.outputs['L3']['premise_checks']})
            require(not(set(after)&{h['claim']['claim_id'] for h in self.outputs['L3']['hypotheses']}),'final_event_hypothesis_id_collision')
            self.revisions(answer['revisions'],before,after);self.checks(answer['omission_checks'],'omission_checks')
            expected=set(before)|{h['claim']['claim_id'] for h in self.outputs['L3']['hypotheses']};got=[]
            for c in answer['claim_checks']:
                exact(c,['claim_id','status','evidence_refs','counterevidence_refs','limitations'],'claim_check')
                got.append(c['claim_id']);require(c['status'] in ['traceable','insufficient','contradicted'],'check_status')
                self._refs(c['evidence_refs']);self._refs(c['counterevidence_refs']);text(c['limitations'],'check_limitations')
            require(len(got)==len(set(got)) and set(got)==expected,'check_all_prior_events_hypotheses')
            require(set(answer['unresolved_questions'])=={k for k,v in self.questions.items() if v['status']!='resolved'},'unresolved_question_omission')
            text(answer['final_report'],'final_report');text(answer['limitations'],'limitations')
        write_new(self.journal.output/f'{stage}.json',(json.dumps(answer,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
        self.outputs[stage]=copy.deepcopy(answer)
        self.journal.record('v22_stage_structurally_validated',stage=stage,answer_sha256=digest_obj(answer),semantic_validation='not_performed')
        if stage=='L4':self.finish()
