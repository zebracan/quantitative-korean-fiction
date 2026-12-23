"""Measure a fully manually coded new draft detail census; no source novels needed.
python measure_details.py --body body.json --review detail_review.json --out new_metrics.json
body.json: list of paragraph {text}; no title/notes. Review follows 07 blank schema,
adds body_sha256 (hash of body.json bytes), complete=true and a full para_audit.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import argparse, collections, hashlib, json, statistics
HERE=Path(__file__).resolve().parent
STAT=HERE.parents[1]/'통계/접속과디테일'
A={'O','B','H','T','E','V'}
U={'TASK','EVIDENCE','RELATION','LIFE','ASSOCIATION','ANALOGY','ORIENTATION'}
X={'first','local_continue','separated_repeat','repurpose','reinterpret','residue'}
REL={'인과고리','정보갱신','관계조건','주변병행','무연결확인','불명'}
def load(p):return json.loads(Path(p).read_text('utf-8-sig'))
def merge(xs):
    out=[]
    for a,z in sorted(xs):
        if out and a<=out[-1][1]:out[-1][1]=max(out[-1][1],z)
        else:out.append([a,z])
    return out
def union(xs):return sum(z-a for a,z in merge(xs))
def quant(xs):
    if not xs:return None
    v=sorted(xs);n=len(v)
    return {'n':n,'min':v[0],'p10':v[int((n-1)*.1)],'median':statistics.median(v),'p90':v[int((n-1)*.9)],'max':v[-1],'mean':statistics.mean(v)}
def run(body,review,out):
    body=Path(body);review=Path(review);out=Path(out)
    if out.exists():raise FileExistsError('Use a new result name.')
    ps=load(body);d=load(review)
    if not isinstance(ps,list) or not ps or any(not isinstance(p.get('text'),str) for p in ps):raise ValueError('Body must be paragraph objects.')
    if d.get('body_sha256')!=hashlib.sha256(body.read_bytes()).hexdigest():raise ValueError('Bind review.body_sha256 to exact body.json before coding.')
    if d.get('complete') is not True:raise ValueError('Full detail census remains incomplete.')
    starts={};n=0
    for p,r in enumerate(ps,1):starts[p]=n;n+=len(r['text'])
    if n!=d.get('body_chars'):raise ValueError('Wrong body_chars denominator; exclude paragraph separators only.')
    audit=d.get('para_audit',[])
    if len(audit)!=len(ps) or {r['p'] for r in audit}!=set(starts):raise ValueError('Every paragraph must have a detail audit entry.')
    fs=d.get('families',[]);fids=[f['id'] for f in fs]
    if len(set(fids))!=len(fids):raise ValueError('Duplicate family IDs.')
    for r in audit:
        if not r.get('family_ids') and not r.get('none_reason'):raise ValueError('No-detail paragraph requires an actual reason.')
        if any(f not in fids for f in r.get('family_ids',[])):raise ValueError('Unknown audit family.')
    types=collections.Counter();relations=collections.Counter();functions=collections.Counter();reuse=collections.Counter()
    allsp=[];familyrows=[];occrows=[];oid=set();paragraph_families=collections.defaultdict(set)
    for f in fs:
        if not f.get('property') or not f.get('identity_basis'):raise ValueError('Concrete property and identity basis required.')
        if not f.get('a_types') or any(a not in A for a in f['a_types']):raise ValueError('Invalid family type.')
        relation=f['main_plot_relation']
        if relation['category'] not in REL or not relation.get('reason'):raise ValueError('Explain a nonordinal plot relation.')
        for a in set(f['a_types']):types[a]+=1
        relations[relation['category']]+=1;occs=[]
        for o in f.get('occurrences',[]):
            if o['id'] in oid:raise ValueError('Duplicate occurrence ID.')
            oid.add(o['id'])
            if not o.get('episode_id') or not o.get('modality') or not o.get('reason'):raise ValueError('Occurrence needs episode/modality/reason.')
            spans=[]
            for s in o.get('attention_spans',[]):
                p=s['p'];a=s['start'];z=s['end']
                if p not in starts or not isinstance(a,int) or not isinstance(z,int) or not(0<=a<z<=len(ps[p-1]['text'])):raise ValueError('Invalid exact attention coordinates.')
                if ps[p-1]['text'][a:z]!=s['quote']:raise ValueError('Attention quote does not match new manuscript.')
                spans.append([starts[p]+a,starts[p]+z]);paragraph_families[p].add(f['id'])
            spans=merge(spans)
            if not spans:raise ValueError('Every use must have real attention spans.')
            js=sorted({(j['a'],j['U'],j['X']) for j in o.get('observed_joint',[])})
            if not js or any(a not in A or u not in U or x not in X for a,u,x in js):raise ValueError('Actual a/U/X joint required.')
            if any(a not in f['a_types'] for a,u,x in js):raise ValueError('Use type absent from family types.')
            for a,u,x in js:functions[u]+=1;reuse[x]+=1
            allsp+=spans
            row={'id':o['id'],'family_id':f['id'],'episode_id':o['episode_id'],'modality':o['modality'],'intervals':spans,
                 'first_position':spans[0][0]/n,'last_position':spans[-1][1]/n,'attention_chars':union(spans),'observed_joint':[list(j) for j in js]}
            occs.append(row);occrows.append(row)
        if not occs:raise ValueError('Empty family.')
        occs.sort(key=lambda o:o['intervals'][0][0]);gaps=[]
        if not any(j[2]=='first' for j in occs[0]['observed_joint']):raise ValueError('First observed use must include first code.')
        if any(j[2]=='first' for o in occs[1:] for j in o['observed_joint']):raise ValueError('Later use wrongly coded first; check family identity.')
        for prev,cur in zip(occs,occs[1:]):
            gap=max(0,cur['intervals'][0][0]-prev['intervals'][-1][1]);gaps.append({'from':prev['id'],'to':cur['id'],'characters_between':gap,'fraction_of_body':gap/n})
        familyrows.append({'id':f['id'],'a_types':f['a_types'],'main_plot_relation':relation['category'],'occurrence_n':len(occs),
                           'episode_n':len({o['episode_id'] for o in occs}),'first_position':occs[0]['first_position'],'last_position':occs[-1]['last_position'],
                           'attention_chars':union([s for o in occs for s in o['intervals']]),'gaps':gaps})
    if not fs:raise ValueError('No coded families; no meaningful frequency comparison.')
    for r in audit:
        if set(r.get('family_ids',[]))!=paragraph_families[r['p']]:raise ValueError('Paragraph audit and actual attention spans disagree.')
    gaps=[g['fraction_of_body'] for f in familyrows for g in f['gaps']]
    summary={'body_chars':n,'family_n':len(fs),'family_per10k':len(fs)/n*10000,'occurrence_n':len(occrows),
             'single_occurrence_family_n':sum(f['occurrence_n']==1 for f in familyrows),'repeated_property_family_n':sum(f['occurrence_n']>1 for f in familyrows),
             'single_fraction':sum(f['occurrence_n']==1 for f in familyrows)/len(fs),'type_family_n_multilabel':dict(types),
             'plot_relation_n':dict(relations),'function_occurrence_tuple_n':dict(functions),'reuse_occurrence_tuple_n':dict(reuse),
             'attention_union_chars':union(allsp),'attention_union_fraction':union(allsp)/n,
             'family_attention_sum_not_union':sum(f['attention_chars'] for f in familyrows),
             'property_recurrence_gap_fraction':quant(gaps),'late_first_family_fraction':sum(f['first_position']>=.8 for f in familyrows)/len(fs),
             'last20_return_family_n':sum(f['occurrence_n']>1 and f['last_position']>=.8 for f in familyrows)}
    ref=load(STAT/'06_인간12편_디테일작품별분포.json')['human12_comparison'];comp={}
    for k,r in ref.items():
        x=summary['property_recurrence_gap_fraction']['mean'] if k=='mean_normalized_gap' and gaps else summary.get(k)
        rr=r['twelve_equal_work_distribution']
        comp[k]={'candidate':x,'observed_min':rr['min'],'observed_max':rr['max'],'reference_median':rr['median'],
                 'outside_observed_range':not(rr['min']<=x<=rr['max']) if x is not None else None}
    result={'body_sha256':d['body_sha256'],'review_sha256':hashlib.sha256(review.read_bytes()).hexdigest(),'summary':summary,
            'families':familyrows,'occurrences':occrows,'human12_comparison':comp,
            'limits':['Full paragraph coverage and coordinates verified, semantic family granularity still requires actual reading.',
                      'No A-unit segmentation or conditional A/a/U/X success is inferred by this tool.',
                      'Attention allocation is not psychological time; recurrence distance is not story elapsed time.',
                      'No automatic afterglow/horror/tension approval.'],'literary_delivery_pass':False}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Detail metrics saved; semantic and literary review still required.')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--body',required=True);ap.add_argument('--review',required=True);ap.add_argument('--out',required=True)
    a=ap.parse_args();run(a.body,a.review,a.out)
