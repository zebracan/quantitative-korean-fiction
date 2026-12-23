"""접속·길이 스캐너 검토표(review.json)에 수동 판정을 채우고 measure를 실행한다.
python conn_fill.py <작업폴더> <F라벨파일> <후보판정파일> <extras.json>
F라벨파일 줄: p F 보조형식(쉼표 또는 -) | 이유
후보판정파일 줄: Mxxxx 범주[ U] | 이유      (U=분류 불확실)
extras.json: {"discoveries":[{"p":..,"surface":..,"nth":1,"category":..,"reason":..,"uncertain":false}],
              "boundary_findings":[{...}], "genre_axes":[...], "read_all_sentence_boundaries": true}
라벨은 사람이 문맥을 읽고 정한 것이다. 이 스크립트는 판정을 만들지 않는다.
"""
import sys
sys.dont_write_bytecode = True
import json, sys, subprocess
from pathlib import Path
W = Path(sys.argv[1]); Ff = Path(sys.argv[2]); Mf = Path(sys.argv[3]); Xf = Path(sys.argv[4])
TOOL = Path(__file__).resolve().parents[1] / '01_지침40_원본계승' / '방법' / '접속과디테일' / 'measure_connectives_lengths.py'
rv = json.loads((W / 'conn_review.json').read_text(encoding='utf-8'))
F = {}
for line in Ff.read_text(encoding='utf-8').splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    head, reason = line.split('|', 1)
    parts = head.split()
    F[int(parts[0])] = (parts[1], [] if len(parts) < 3 or parts[2] == '-' else parts[2].split(','), reason.strip())
for p in rv['paragraphs']:
    f, sec, reason = F[p['p']]
    p['F'] = f; p['secondary_forms'] = sec; p['F_reason'] = reason
M = {}
for line in Mf.read_text(encoding='utf-8').splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    head, reason = line.split('|', 1)
    parts = head.split()
    M[parts[0]] = (parts[1], len(parts) > 2 and parts[2] == 'U', reason.strip())
for m in rv['markers']:
    cat, unc, reason = M[m['id']]
    m['category'] = cat; m['classification_uncertainty'] = unc; m['reason'] = reason; m['context_read'] = True
X = json.loads(Xf.read_text(encoding='utf-8'))
paras = {p['p']: p for p in rv['paragraphs']}
disc = []
for k, d in enumerate(X.get('discoveries', []), 1):
    text = paras[d['p']]['text']; start = -1
    for _ in range(d.get('nth', 1)):
        start = text.find(d['surface'], start + 1)
    if start < 0:
        raise SystemExit('discovery not found: ' + d['surface'])
    sid = [s['sid'] for s in rv['sentences'] if s['p'] == d['p'] and s['start'] <= start < s['end']][0]
    disc.append({'id': f'D{k:04d}', 'p': d['p'], 'start': start, 'end': start + len(d['surface']), 'surface': d['surface'], 'sid': sid,
                 'category': d['category'], 'reason': d['reason'], 'context_read': True, 'classification_uncertainty': d.get('uncertain', False)})
rv['additional_discoveries'] = disc
rv['boundary_findings'] = X.get('boundary_findings', [])
rv['selected_genre_axes'] = X.get('genre_axes', [])
rv['read_all_sentence_boundaries'] = X.get('read_all_sentence_boundaries', False)
(W / 'conn_review_done.json').write_text(json.dumps(rv, ensure_ascii=False, indent=1), encoding='utf-8')
if (W / 'conn_metrics.json').exists():
    (W / 'conn_metrics.json').unlink()
r = subprocess.run([sys.executable, str(TOOL), 'measure', '--review', str(W / 'conn_review_done.json'), '--out', str(W / 'conn_metrics.json')], capture_output=True, text=True, encoding='utf-8')
if r.returncode != 0:
    raise SystemExit(r.stderr[-3000:])
mt = json.loads((W / 'conn_metrics.json').read_text(encoding='utf-8'))
for role in ['all', 'ACT', 'SP', 'REF', 'SUM', 'DES', 'EMB']:
    pr = mt['profiles'].get(role)
    if not pr:
        continue
    cmp = mt['human12_comparison'][role]
    def fm(k):
        x = cmp.get('metrics', {}).get(k)
        if not x:
            return f"{k}={pr.get(k)}"
        flag = ' OUT' if x['outside_observed_range'] else (' out-p10p90' if x['outside_central_p10_p90'] else '')
        return f"{k}={x['candidate']:.3f} [ref {x['observed_min']:.3f}~{x['observed_max']:.3f} med {x['reference_median']:.3f}]{flag}"
    print(role, 'n=%d' % pr['weighted_sentence_n'], '|', fm('mean_length'), '|', fm('over50_fraction'), '|', fm('links_per100_sentence'))
print('accepted types', mt['profiles']['all']['accepted_types'])
print('category counts', mt['profiles']['all']['candidate_category_counts'])
print('quarters links/100', [round(q['links_per100_sentence'], 2) if q else None for q in mt['quarters']])
for g, roles in mt['genre_axis_comparison'].items():
    a = roles.get('all', {}).get('metrics', {})
    print('axis', g, {k: (round(v['candidate'], 3), round(v['observed_min'], 3), round(v['observed_max'], 3), v['outside_observed_range']) for k, v in a.items() if k in ('mean_length', 'over50_fraction', 'links_per100_sentence')})
print('unresolved boundary findings', len(mt['unresolved_boundary_findings']))
