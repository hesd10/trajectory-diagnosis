"""Verbatim pure functions from frozen run_v2; no legacy transport/budget imports."""
import json

def parse(text):
 t=text.strip()
 if t.startswith('```'):t=t.split('\n',1)[1].rsplit('```',1)[0].strip()
 d=json.loads(t)
 if not isinstance(d,dict):raise ValueError('object required')
 return d

def validate_refs(value,allowed):
 if isinstance(value,dict):
  for k,v in value.items():
   if k in {'refs','plan_refs','end_refs'}:
    if not isinstance(v,list) or any(x not in allowed for x in v):raise ValueError('unknown reference')
   else:validate_refs(v,allowed)
 elif isinstance(value,list):
  for v in value:validate_refs(v,allowed)

def nonempty(d,key):
 if not isinstance(d.get(key),str) or not d[key].strip():raise ValueError('missing text: '+key)

def references(d,key,allowed,required=True):
 v=d.get(key)
 if not isinstance(v,list) or (required and not v) or any(x not in allowed for x in v):raise ValueError('missing/invalid refs: '+key)

def validate_summary(s,allowed):
 for k in ['sensory_input','events','subgoals']:
  if not isinstance(s.get(k),list) or not s[k]:raise ValueError('missing hierarchy: '+k)
 for x in s['sensory_input']:
  nonempty(x,'observation');references(x,'refs',allowed)
  if not isinstance(x.get('objects_relations'),list) or not isinstance(x.get('uncertainty'),str):raise ValueError('sensory fields')
 for x in s['events']:
  nonempty(x,'description');nonempty(x,'native_locator');references(x,'refs',allowed)
  if not isinstance(x.get('uncertainty'),str):raise ValueError('event uncertainty')
 gs=s['subgoals']
 if not 1<=len(gs)<=32 or len({g['id'] for g in gs})!=len(gs):raise ValueError('subgoal count or duplicate')
 for g in gs:
  nonempty(g,'id');nonempty(g,'goal');nonempty(g,'end_observation');references(g,'end_refs',allowed);references(g,'plan_refs',allowed,False)
  if g.get('origin') not in ['explicit_planner','task_derived','inferred_boundary']:raise ValueError('goal origin')
  ix=g.get('event_indices')
  if not isinstance(ix,list) or not ix or any(type(i)!=int or not 0<=i<len(s['events']) for i in ix):raise ValueError('goal event boundary')
  if not isinstance(g.get('uncertainty'),str):raise ValueError('goal uncertainty')
 nonempty(s,'recorded_plan');nonempty(s,'final_state')
 if not isinstance(s.get('limitations'),list):raise ValueError('missing limitations')

def validate_verifier(v,g,allowed):
 if v.get('goal_id')!=g['id'] or v.get('status') not in ['YES','NO','UNKNOWN']:raise ValueError('verifier contract')
 nonempty(v,'reason');references(v,'refs',allowed, v['status']!='UNKNOWN')
 if not isinstance(v.get('uncertainty'),str):raise ValueError('verifier uncertainty')

def validate_final(f,branch,allowed):
 if f.get('branch')!=branch or not isinstance(f.get('claims'),list):raise ValueError('branch/output mismatch')
 nonempty(f,'process_summary');nonempty(f,'diagnosis')
 for c in f['claims']:
  nonempty(c,'statement');references(c,'refs',allowed, c.get('strength')!='hypothesis')
  if c.get('strength') not in ['observation','reported_feedback','hypothesis','asserted_cause']:raise ValueError('claim strength')
  if not all(isinstance(c.get(k),str) for k in ['counterevidence','uncertainty']):raise ValueError('claim qualifiers')
 if not all(isinstance(f.get(k),list) for k in ['relevant_native_times','unresolved']):raise ValueError('final fields')

def wire_record(r):
 return {k:r[k] for k in ['id','kind','visibility','locator','payload'] if k in r}

def execution_context(summary,failed,records):
 """Only evidence within each provable native-clock boundary; never array-order time."""
 byid={r['id']:r for r in records};bounds={}
 for ref in failed['end_refs']:
  loc=byid[ref]['locator']
  for k in ['tool_step','stream_line','video_time_s']:
   if isinstance(loc.get(k),(int,float)):bounds[k]=max(bounds.get(k,float('-inf')),loc[k])
  # Historical image receipts explicitly join a tool step to its stream result lines.
  # This is a real recorded join, not a video-to-tool time interpolation.
  if loc.get('historically_delivered') and loc.get('stream_lines'):
   bounds['stream_line']=max(bounds.get('stream_line',float('-inf')),*loc['stream_lines'])
 if not bounds:raise ValueError('no native boundary; cannot fabricate temporal relation')
 allowed=set()
 for r in records:
  loc=r['locator']
  known=[(k,loc[k]) for k in ['tool_step','stream_line','video_time_s'] if isinstance(loc.get(k),(int,float))]
  # At least one same-clock relationship, and no contrary later coordinate.
  comparable=[(k,v) for k,v in known if k in bounds]
  if comparable and all(v<=bounds[k] for k,v in comparable):allowed.add(r['id'])
 selected=dict(summary)
 kept=[i for i,e in enumerate(summary['events']) if e.get('refs') and set(e['refs'])<=allowed]
 selected['events']=[dict(summary['events'][i],original_event_index=i) for i in kept]
 selected['sensory_input']=[s for s in summary['sensory_input'] if s.get('refs') and set(s['refs'])<=allowed]
 mapped=[kept.index(i) for i in failed['event_indices'] if i in kept]
 # Empty mapping is a material limitation, not a new failure branch.
 if not mapped:
  selected['selected_event_availability']='NO_FULLY_BOUNDARY_CONTAINED_LINKED_EVENT'
  selected['selected_event_limitation']='The selected subgoal has no linked event whose complete reference group lies within this boundary. Do not reconstruct the excluded event or infer its cause; use only the retained earlier events and endpoint observations, or preserve unknown.'
 selected['subgoals']=[dict(failed,event_indices=mapped,original_event_indices=failed['event_indices'])];selected.pop('final_state',None)
 selected['recorded_plan']='Only recorded actions in the selected same-clock history; later or unaligned observations withheld.'
 selected['limitations']=summary.get('limitations',[])+['Execution explanation excludes unaligned time domains and mixed-reference groups. Their observations remain in the full process summary for coverage review.']
 if not selected['events']:
  selected['event_history_availability']='NO_PROVABLY_PRECEDING_EVENTS'
  selected['limitations'].append('No event caption is provably within this boundary. Do not invent history; only retained endpoint observations/verification can support a limited explanation.')
 return selected,{'native_boundaries':bounds,'allowed_record_ids':sorted(allowed),'events_retained':len(selected['events']),'events_excluded':len(summary['events'])-len(selected['events']),'sensory_retained':len(selected['sensory_input']),'selected_event_indices_retained':mapped,'selected_event_indices_excluded':[i for i in failed['event_indices'] if i not in kept]}
