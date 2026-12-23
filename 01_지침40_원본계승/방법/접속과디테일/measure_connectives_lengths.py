"""Portable, read-only manuscript preparation and manual-code aggregation.

prepare --body BODY.json --out NEW_REVIEW.json
measure --review COMPLETED_REVIEW.json --out NEW_METRICS.json
BODY.json is an array of {text, source_line?, F?}. Include only narrative body.
No automatic semantic coding or literary approval is performed.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import argparse, collections, hashlib, json, math, re

HERE=Path(__file__).resolve().parent
PKG=HERE.parents[1]
STAT=PKG/'통계/접속과디테일'
F_CODES={'ACT','SP','REF','SUM','DES','EMB'}
CATEGORIES={'sentence_link','temporal','anaphoric_reference','stance','response','internal','reported_or_meta','other','overlap_excluded'}
# Identical sentence regex and sentence-boundary loop to the historical v26
# scanner inherited by v36/v39/v40. This is NOT the later grammar census unit.
SENTENCE_RX=re.compile(r'(?<!\d)[.!?]+[”"’]*|(?<=\d)[!?]+[”"’]*|(?<=\d)\.(?!\d)[”"’]*')

def load(p): return json.loads(Path(p).read_text('utf-8-sig'))
def digest(x): return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()
def save(p,d):
    p=Path(p)
    if p.exists():raise FileExistsError('Use a new output name; inputs and previous results are never overwritten.')
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def scan(ps):
    ss=[];normalized=[];dropped=[]
    for i,r in enumerate(ps,1):
        t=r['text']
        if not t.strip() or re.fullmatch(r'[\s*#\d∴■]+',t):dropped.append(i);continue
        t=t.replace('■','');normalized.append({'p':i,'text':t,'F':r.get('F','PENDING'),'source_line':r.get('source_line'),
                                              'F_reason':r.get('F_reason',''),'secondary_forms':r.get('secondary_forms',[])})
        start=0
        for m in SENTENCE_RX.finditer(t):
            end=m.end();raw=t[start:end];s=raw.strip()
            if s:
                left=start+len(raw)-len(raw.lstrip());ss.append({'sid':len(ss)+1,'p':i,'start':left,'end':left+len(s),'text':s,'F':r.get('F','PENDING')})
            start=end
        raw=t[start:];s=raw.strip()
        if s:
            left=start+len(raw)-len(raw.lstrip());ss.append({'sid':len(ss)+1,'p':i,'start':left,'end':left+len(s),'text':s,'F':r.get('F','PENDING')})
    return normalized,ss,dropped
def prepare(body,out):
    src=Path(body);ps=load(src)
    if not isinstance(ps,list) or not ps or any(not isinstance(p,dict) or not isinstance(p.get('text'),str) for p in ps):
        raise ValueError('BODY must be a nonempty list of paragraph objects with text fields.')
    normalized,sents,dropped=scan(ps)
    terms=load(STAT/'03_접속탐색표현_고정297.json')['terms'];hits=[]
    for p in normalized:
        for term in terms:
            for m in re.finditer(r'(?<![가-힣A-Za-z0-9])'+re.escape(term)+r'(?![가-힣A-Za-z0-9])',p['text']):
                rows=[s for s in sents if s['p']==p['p'] and s['start']<=m.start()<s['end']]
                if len(rows)!=1:raise ValueError('Marker not in exactly one scanner unit.')
                s=rows[0]
                hits.append({'p':p['p'],'start':m.start(),'end':m.end(),'surface':m.group(),'sid':s['sid'],
                             'category':'PENDING','reason':'','classification_uncertainty':False,
                             'sentence_initial':not p['text'][s['start']:m.start()].strip(' \t\n“”"\'‘’'),
                             'context_read':False})
    hits.sort(key=lambda x:(x['p'],x['start'],-len(x['surface'])))
    for i,h in enumerate(hits,1):h['id']=f'M{i:04d}'
    d={'schema':'portable_historical_surface_v1','body_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
       'input_note':'Caller explicitly chose body/exclusions. Historical source units must not be silently repaired.',
       'paragraphs':normalized,'sentences':sents,'dropped_input_paragraphs':dropped,
       'markers':hits,'additional_discoveries':[],
       'read_all_sentence_boundaries':False,'boundary_findings':[],
       'selected_genre_axes':[],
       'immutable_payload_sha256':digest({'paragraphs':[{k:p[k] for k in ['p','text','source_line']} for p in normalized],
                                          'sentences':[{k:s[k] for k in ['sid','p','start','end','text']} for s in sents],
                                          'markers':[{k:m[k] for k in ['id','p','start','end','surface','sid','sentence_initial']} for m in hits]})}
    save(out,d)
    print('Prepared; no semantic counts approved. Complete all F labels, marker decisions and boundary review before measure.')
def q(xs,p):
    xs=sorted(xs)
    return xs[max(0,math.ceil(len(xs)*p)-1)] if xs else None
def profile(ss,mm):
    if not ss:return None
    ns=len(ss);lengths=[len(s['text']) for s in ss];chars=sum(lengths);bins=[0]*5
    for n in lengths:bins[sum(n>b for b in [15,30,50,80])]+=1
    links=[m for m in mm if m['category']=='sentence_link'];cons=[m for m in links if not m.get('classification_uncertainty',False)]
    return {'weighted_sentence_n':ns,'weighted_chars':chars,'mean_length':chars/ns,'p50_length':q(lengths,.5),
            'p90_length':q(lengths,.9),'p95_length':q(lengths,.95),'max_length':max(lengths),
            'length_bin_proportions':[x/ns for x in bins],'over50_fraction':sum(bins[3:])/ns,'over80_fraction':bins[4]/ns,
            'le30_fraction':sum(bins[:2])/ns,'sentence_link_n':len(links),'sentence_initial_link_n':sum(m['sentence_initial'] for m in links),
            'links_per100_sentence':100*len(links)/ns,'links_per1000_chars':1000*len(links)/chars,
            'conservative_sentence_link_n':len(cons),'conservative_links_per100_sentence':100*len(cons)/ns,
            'conservative_links_per1000_chars':1000*len(cons)/chars,
            'accepted_types':dict(collections.Counter(m['surface'] for m in links)),
            'candidate_category_counts':dict(collections.Counter(m['category'] for m in mm))}
def compare(observed,ref):
    if observed is None:return {'status':'no_observed_role'}
    rows={}
    for k,r in ref['work_distribution'].items():
        if k not in observed:continue
        x=observed[k]
        rows[k]={'candidate':x,'reference_work_n':r['work_n'],'observed_min':r['min'],'observed_max':r['max'],
                 'reference_median':r['median'],'reference_p10':r['p10'],'reference_p90':r['p90'],
                 'outside_observed_range':not(r['min']<=x<=r['max']),
                 'outside_central_p10_p90':not(r['p10']<=x<=r['p90'])}
    return {'support':ref['support'],'reference_pooled_sentence_n':ref['pooled_sentence_n'],'metrics':rows,
            'judgment':'diagnostic; not a literary pass, not automatic permission to concatenate sentences'}
def measure(review,out):
    d=load(review);ps={p['p']:p for p in d['paragraphs']};ss=d['sentences'];mm=d['markers']
    payload={'paragraphs':[{k:p[k] for k in ['p','text','source_line']} for p in d['paragraphs']],
             'sentences':[{k:s[k] for k in ['sid','p','start','end','text']} for s in ss],
             'markers':[{k:m[k] for k in ['id','p','start','end','surface','sid','sentence_initial']} for m in mm]}
    if digest(payload)!=d['immutable_payload_sha256']:raise ValueError('Text/coordinates/original candidates changed; re-prepare instead of changing denominator.')
    if not d.get('read_all_sentence_boundaries'):raise ValueError('Read every sentence boundary including places with no matched marker.')
    for p in ps.values():
        if p['F'] not in F_CODES:raise ValueError('Every paragraph requires actual manual dominant F coding.')
        if not p.get('F_reason'):raise ValueError('Every paragraph needs a reason for its dominant form; do not assign by target length.')
        if any(f not in F_CODES or f==p['F'] for f in p.get('secondary_forms',[])):raise ValueError('Secondary F must be a different valid paragraph form.')
    for s in ss:
        if ps[s['p']]['text'][s['start']:s['end']]!=s['text']:raise ValueError('Sentence coordinate mismatch.')
        s['F']=ps[s['p']]['F']
    all_markers=mm+d.get('additional_discoveries',[]);byid={s['sid']:s for s in ss}
    if len({m['id'] for m in all_markers})!=len(all_markers):raise ValueError('Duplicate marker IDs.')
    for m in all_markers:
        if m['category'] not in CATEGORIES or not m.get('reason') or not m.get('context_read'):raise ValueError('All marker candidates require reasoned context decisions.')
        p=ps[m['p']];s=byid[m['sid']]
        if p['text'][m['start']:m['end']]!=m['surface'] or s['p']!=m['p'] or not(s['start']<=m['start']<m['end']<=s['end']):raise ValueError('Marker coordinate mismatch.')
        m['sentence_initial']=not p['text'][s['start']:m['start']].strip(' \t\n“”"\'‘’')
        m['F']=p['F']
    kept=sorted([m for m in all_markers if m['category']!='overlap_excluded'],key=lambda m:(m['p'],m['start'],m['end']))
    for a,b in zip(kept,kept[1:]):
        if a['p']==b['p'] and a['end']>b['start']:raise ValueError('Retained markers overlap; use overlap_excluded with context reason.')
    usable=[s for s in ss if any(c.isalnum() for c in s['text'])];uids={s['sid'] for s in usable}
    if not usable:raise ValueError('No usable scanner units.')
    kept=[m for m in kept if m['sid'] in uids]
    prof={'all':profile(usable,kept)}
    for f in sorted(F_CODES):prof[f]=profile([s for s in usable if s['F']==f],[m for m in kept if m['F']==f])
    refs=load(STAT/'01_인간12편_문단역할과장르별_길이접속분포.json')
    comps={f:compare(p,refs['human_strict12'][f]) for f,p in prof.items()}
    gcomp={}
    for g in d.get('selected_genre_axes',[]):
        if g not in refs['genre_axes_not_independent_samples']:raise ValueError('Unknown genre axis.')
        gref=refs['genre_axes_not_independent_samples'][g]
        gcomp[g]={f:compare(prof[f],r) for f,r in gref['F'].items()}
    quarters=[]
    for k in range(4):
        chunk=[s for i,s in enumerate(usable) if min(3,int(4*i/len(usable)))==k];ids={s['sid'] for s in chunk}
        quarters.append(profile(chunk,[m for m in kept if m['sid'] in ids]))
    save(out,{'schema':d['schema'],'body_sha256':d['body_sha256'],'review_sha256':hashlib.sha256(Path(review).read_bytes()).hexdigest(),
              'profiles':prof,'quarters':quarters,'human12_comparison':comps,'genre_axis_comparison':gcomp,
              'boundary_findings':d['boundary_findings'],'excluded_punctuation_only_sids':[s['sid'] for s in ss if s['sid'] not in uids],
              'unresolved_boundary_findings':[r for r in d['boundary_findings'] if r.get('resolved') is not True],
              'limits':['No syntax subtype coding is performed.','No A/AF annotation is inferred; use separate plot-unit annotation for those tables.',
                        'No internal grammatical endings are counted as independent links.','Semantic honesty cannot be verified by a boolean; retain actual review evidence.',
                        'In-range totals do not excuse missing links at a specific boundary.','Historical v40 inline-footnote sensitivity is a different extraction variant; record it separately.'],
              'literary_delivery_pass':False})
    print('Metrics saved. Review outliers and unresolved boundaries; this program never certifies literary quality.')
if __name__=='__main__':
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('prepare');a.add_argument('--body',required=True);a.add_argument('--out',required=True)
    a=s.add_parser('measure');a.add_argument('--review',required=True);a.add_argument('--out',required=True)
    args=p.parse_args()
    prepare(args.body,args.out) if args.cmd=='prepare' else measure(args.review,args.out)
