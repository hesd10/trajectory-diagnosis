"""Future metadata-only selection. No collection, model, video or report access."""
import pathlib,json,csv,random,hashlib,argparse,collections
H=pathlib.Path(__file__).resolve().parent
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--outcomes',type=pathlib.Path,required=True);ap.add_argument('--output',type=pathlib.Path,required=True);a=ap.parse_args()
    assert not a.output.exists(),'Selection immutable'
    plan=list(csv.DictReader((H/'FINAL_COLLECTION_CANDIDATES.csv').open(encoding='utf-8-sig')))
    actual=list(csv.DictReader(a.outcomes.open(encoding='utf-8-sig')))
    assert len(actual)==len(plan),'All preselected candidates must have an explicit terminal or technical-missing record'
    by={int(r['candidate_index']):r for r in actual};assert len(by)==len(actual)
    seen=set();usable=[];unknown=[];success=0
    for p in plan:
        r=by[int(p['candidate_index'])]
        assert (r['task'],r['split'],int(r['seed']))==(p['task'],p['split'],int(p['seed'])),'Candidate identity changed'
        assert r['success'] in ['true','false','UNKNOWN']
        if r['success']=='UNKNOWN':unknown.append(r);continue
        for k in ['execution_id','video_sha256']:assert len(r[k])==64 and all(c in '0123456789abcdef' for c in r[k])
        assert r['execution_id'] not in seen;seen.add(r['execution_id'])
        if r['success']=='true':success+=1
        else:usable.append(r)
    rng=random.Random(2026111702);chosen=[];counts={}
    for split in ['atomic','composite_seen','composite_unseen']:
        groups=collections.defaultdict(list)
        for r in usable:
            if r['split']==split:groups[r['task']].append(r)
        tasks=sorted(groups);rng.shuffle(tasks)
        for t in tasks:
            groups[t].sort(key=lambda r:(int(r['seed']),r['execution_id'],r['video_sha256']));rng.shuffle(groups[t])
        part=[]
        for i in range(2):
            for t in tasks:
                if len(part)<16 and len(groups[t])>i:part.append(groups[t][i])
        chosen+=part;counts[split]=len(part)
    out={'seed':2026111702,'source_sha256':hashlib.sha256(a.outcomes.read_bytes()).hexdigest(),'planned_candidates':len(plan),'successes':success,'failures':len(usable),'technical_missing':len(unknown),'selected':chosen,'selected_count':len(chosen),'tasks':len({r['task'] for r in chosen}),'by_split':counts,'shortfall':48-len(chosen),'generation_authorized':False,'quality_used_for_selection':False}
    a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in out.items() if k!='selected'}))
if __name__=='__main__':main()
