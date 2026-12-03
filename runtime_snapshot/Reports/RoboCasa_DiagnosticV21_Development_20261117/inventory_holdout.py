"""Metadata projection only. No images, reports, scores or reference text loaded."""
import csv,json,pathlib,hashlib,random,collections,zipfile
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def emit(name,rows):
    p=H/name
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    old=ROOT/'Reports/RoboCasa_AllFailures_20261110';cp=ROOT/'p1/configs/s1a/catalog.json'
    catalog=read(cp)['cases'];census={x['execution_id']:x for x in read(old/'ARCHIVE_CENSUS.json')['records']}
    full={x['execution_id']:x for x in read(old/'FULL_MANIFEST.json')['cases']}
    histpath=ROOT/'Reports/RoboCasa_QuantAblation_20261030/ARCHIVE_INVENTORY_V2.csv'
    hist={x['execution_origin']:x for x in csv.DictReader(histpath.open(encoding='utf-8-sig'))}
    aliases=collections.defaultdict(set);use=collections.defaultdict(set);sources=[cp,old/'ARCHIVE_CENSUS.json',old/'FULL_MANIFEST.json',histpath]
    for name in ['RoboCasa_Independent_Comparison_20261030','RoboCasa_Additional7_20261030']:
        p=ROOT/'Reports'/name/'PAIR_MANIFEST.csv';sources.append(p)
        for x in csv.DictReader(p.open(encoding='utf-8-sig')):
            if x.get('execution_id'):
                use[x['execution_id']].add(name+':diagnostic_comparison')
                if x.get('case_id'):aliases[x['execution_id']].add(x['case_id'])
    sp=ROOT/'Reports/S1E_SelectionV2_Workbench_20261021/SELECTION_V2.json';sources.append(sp)
    for x in read(sp)['cases']:
        use[x['case_key']].add('S1E_human_and_AI_development')
        if x.get('historical_case_id'):aliases[x['case_key']].add(x['historical_case_id'])
    rows=[]
    for c in catalog:
        eid=c['case_key'];r=census.get(eid,{});historic=hist.get(c['origin'],{})
        known=set(use[eid]);success=r.get('success')
        if eid in full:
            known.add('AllFailures_172_development');aliases[eid].add(full[eid]['case_id'])
            if int(full[eid]['case_id'][1:])<=48:known.add('Author_reference_48')
        if historic.get('development_sources'):known.add(historic['development_sources'])
        result=next((ROOT/f['relative_path'] for f in c['files'] if f['name']=='result.json'),None)
        if success is None and result and result.exists():success=read(result).get('success')
        vp=next((ROOT/f['relative_path'] for f in c['files'] if f['name']=='episode.mp4'),None)
        exposed='EXPOSED' if known else 'UNKNOWN'
        reason='ENV_SUCCESS_TRUE' if success is True else 'DEVELOPMENT_EXPOSURE' if known else 'EXPOSURE_UNKNOWN'
        rows.append({'execution_id':eid,'known_aliases':' | '.join(sorted(aliases[eid])),'task':c['task'],'split':c['split'],'seed':c['seed'],'run_group':c['cohort'],
          'origin':c['origin'],'video_sha256':c['video_sha256'],'success':success if success is not None else 'UNKNOWN',
          'video_exists_local':bool(vp and vp.exists()),'time_metadata':f"duration_s={c['duration_s']};fps={c['fps']};frames={c['frame_count']}",
          'exposure_status':exposed,'exposure_sources':' | '.join(sorted(known)),'eligible_independent_failure':False,'exclusion_reason':reason})
    # Additional online research archives were explicitly used for interventions/probes.
    extras=[]
    p=ROOT/'Engineering/O1A_Stage1_20261023/o1a/RunManifest.json';sources.append(p)
    for j in read(p)['jobs']:extras.append(('O1A_Stage1',j['task'],j['evaluation_split'],j['seed'],j['episode'],str(p.relative_to(ROOT))))
    zpath=ROOT/'Reports/P2_1/Completion_20261014/P2_1_Review_Package_20261014.zip';sources.append(zpath)
    with zipfile.ZipFile(zpath) as z:
        member=next(n for n in z.namelist() if n.endswith('/o1a/RunManifest.json'));d=json.loads(z.read(member))
        for j in d['jobs']:
            origin=j.get('episode') or (d.get('run_root','UNKNOWN')+'/episodes/'+str(j.get('unit_id',j.get('index'))))
            extras.append(('O1A_history',j.get('task',j.get('task_name')),j.get('evaluation_split',j.get('split','UNKNOWN')),j['seed'],origin,str(zpath.relative_to(ROOT))+'#'+member))
    p=ROOT/'Engineering/O5_RG_Pilot_20261023/STATUS_LATEST.json';sources.append(p)
    for j in read(p)['units']:
        ident=j.get('intent') or {};origin=ident.get('episode') if isinstance(ident,dict) else None
        extras.append(('O5_pilot',j['task'],'UNKNOWN',j['seed'],origin or 'O5_pilot/'+str(j['unit']),str(p.relative_to(ROOT))))
    p=ROOT/'Engineering/RLDX_Subtask_Probe_20261025/manifest.json';sources.append(p)
    for j in read(p)['jobs']:extras.append(('RLDX_short_probe',j['task'],'UNKNOWN',j['seed'],'RLDX_short_probe/u'+str(j['unit']),str(p.relative_to(ROOT))))
    seen={r['origin'] for r in rows}
    for group,task,split,seed,origin,src in extras:
        if origin in seen:continue
        seen.add(origin);rows.append({'execution_id':'UNKNOWN:'+group+':'+origin.rsplit('/',1)[-1],'known_aliases':group+':'+origin.rsplit('/',1)[-1],'task':task,'split':split,'seed':seed,'run_group':group,
         'origin':origin,'video_sha256':'UNKNOWN','success':'UNKNOWN','video_exists_local':'NOT_CHECKED','time_metadata':'NOT_READ',
         'exposure_status':'EXPOSED','exposure_sources':src,'eligible_independent_failure':False,'exclusion_reason':'EXPOSED_INTERVENTION_OR_SHORT_PROBE; identity/hash incomplete, not a holdout'})
    emit('HOLDOUT_INVENTORY.csv',rows);emit('EXPOSURE_MANIFEST.csv',[r for r in rows if r['exposure_status']=='EXPOSED'])
    # Fixed finite proposed collection, not executable launch code. Seeds checked against indexed uses.
    used={int(r['seed']) for r in rows if str(r['seed']).isdigit()};seeds=[1001,1002,1003,1004];assert not (used&set(seeds))
    tasks=sorted({(c['split'],c['task']) for c in catalog if c['cohort']=='B0'});rng=random.Random(2026111702)
    order=[]
    for split in ['atomic','composite_seen','composite_unseen']:
        names=[t for s,t in tasks if s==split];rng.shuffle(names);order.extend((split,t) for t in names)
    jobs=[]
    for seed in seeds:
        for split,task in order:jobs.append({'candidate_index':len(jobs)+1,'task':task,'split':split,'seed':seed,'status':'PLAN_ONLY_NOT_AUTHORIZED','expected_parent':'d257cb3f20c937c379c1814f5071dbc2a79cc853'})
    emit('FINAL_COLLECTION_CANDIDATES.csv',jobs)
    result={'metadata_only':True,'original_B0':len(census),'original_B0_failures_exposed':len(full),'catalog_rows':len(catalog),'inventory_rows':len(rows),'exposed_rows':sum(r['exposure_status']=='EXPOSED' for r in rows),'proven_unexposed_failures':0,'unindexed_archives':'UNKNOWN, not globally asserted absent','candidate_rollouts':len(jobs),'candidate_tasks':len(tasks),'new_seed_scope':'unused within indexed archives; before future collection verify against authoritative remote run registry','sources':{str(p.relative_to(ROOT)):sha(p) for p in sources}}
    (H/'HOLDOUT_METADATA_CHECK.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='sources'}))
if __name__=='__main__':main()
