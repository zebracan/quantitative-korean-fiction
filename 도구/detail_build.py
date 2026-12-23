"""압축 디테일 명세를 07_디테일주석_빈양식 구조의 detail_review.json으로 만들고 measure_details.py를 실행한다.
python detail_build.py <작업폴더> <명세파일>
명세:
  MAIN <주플롯 한 문장>
  FAM <id> | <a유형,쉼표> | <속성+소유> | <동일성 근거> | <주플롯관계 범주> | <관계 이유>
  OCC <p> | <modality> | <a:U:X,쉼표> | <인용1 ;; 인용2 ...> | <사용 이유(선택)>
  NONE <p> | <디테일 없음 사유>
좌표는 인용문을 해당 문단에서 찾아 계산한다(인용은 원고와 정확히 같아야 하며 문단 안에서 유일해야 한다).
"""
import sys
sys.dont_write_bytecode = True
import json, sys, hashlib, subprocess
from pathlib import Path
W = Path(sys.argv[1]); spec = Path(sys.argv[2])
TOOL = Path(__file__).resolve().parents[1] / '01_지침40_원본계승' / '방법' / '접속과디테일' / 'measure_details.py'
body_path = W / 'body.json'
body = json.loads(body_path.read_text(encoding='utf-8'))
fams = []; nones = {}; main = None; cur = None; errors = []
for raw in spec.read_text(encoding='utf-8').splitlines():
    line = raw.strip()
    if not line or line.startswith('#'):
        continue
    tag, rest = line.split(' ', 1)
    parts = [x.strip() for x in rest.split('|')]
    if tag == 'MAIN':
        main = rest.strip()
    elif tag == 'FAM':
        fid, atypes, prop, ident, cat, why = parts[:6]
        cur = {'id': fid, 'property': prop, 'a_types': atypes.split(','), 'identity_basis': ident,
               'main_plot_relation': {'category': cat, 'reason': why}, 'related_family_ids': [], 'alternatives': [], 'occurrences': []}
        fams.append(cur)
    elif tag == 'OCC':
        p = int(parts[0]); modality = parts[1]; joints = parts[2]; quotes = parts[3]; reason = parts[4] if len(parts) > 4 and parts[4] else '해당 속성의 실제 사용'
        spans = []
        for q in [x.strip() for x in quotes.split(';;')]:
            qp = p
            if q.startswith('@'):
                _, qp, q = q.split('@', 2); qp = int(qp)
            text = body[qp - 1]['text']
            k = text.find(q)
            if k < 0:
                errors.append(f'{cur["id"]} P{qp}: quote not found: {q}'); continue
            if text.find(q, k + 1) >= 0:
                errors.append(f'{cur["id"]} P{qp}: quote not unique: {q}')
            spans.append({'p': qp, 'start': k, 'end': k + len(q), 'quote': q})
        js = []
        for j in joints.split(','):
            a, u, x = j.split(':'); js.append({'a': a, 'U': u, 'X': x})
        cur['occurrences'].append({'p': p, 'modality': modality, 'observed_joint': js, 'attention_spans': spans, 'reason': reason})
    elif tag == 'NONE':
        nones[int(parts[0])] = parts[1]
if errors:
    raise SystemExit('\n'.join(errors))
# 회차 id·episode id
for f in fams:
    ep = 0
    for k, o in enumerate(f['occurrences'], 1):
        xs = {j['X'] for j in o['observed_joint']}
        if k == 1 or xs & {'separated_repeat', 'repurpose', 'reinterpret', 'residue'}:
            ep += 1
        o['id'] = f"{f['id']}-O{k:02d}"; o['episode_id'] = f"{f['id']}-E{ep:02d}"
        o.pop('p', None)
# 문단 감사
para = {i: set() for i in range(1, len(body) + 1)}
for f in fams:
    for o in f['occurrences']:
        for s in o['attention_spans']:
            para[s['p']].add(f['id'])
audit = []; missing = []
for i in range(1, len(body) + 1):
    if para[i]:
        audit.append({'p': i, 'family_ids': sorted(para[i]), 'none_reason': None})
    elif i in nones:
        audit.append({'p': i, 'family_ids': [], 'none_reason': nones[i]})
    else:
        missing.append(i)
if missing:
    raise SystemExit('paragraphs without family or NONE reason: ' + ','.join(map(str, missing)))
doc = {'schema_version': '1.0', 'work_id': W.name, 'source_sha256': json.loads((W / 'excluded.json').read_text(encoding='utf-8'))['manuscript_sha256'],
       'body_sha256': hashlib.sha256(body_path.read_bytes()).hexdigest(), 'body_chars': sum(len(p['text']) for p in body),
       'main_plot': main, 'read_receipt': {'reader': 'agent', 'actual_read_ranges': [f'P1-P{len(body)} 전편'], 'tool_receipts': ['detail_build.py 좌표 계산, measure_details.py 집계']},
       'families': fams, 'para_audit': audit, 'excluded_paratext': ['제목', '구획표지 ＊'],
       'uncertainties': ['계열 입도는 수동 판단이며 대체 분할 가능성이 있다. 생략·일반 서술로 본 문장은 계열에서 제외했다.'],
       'complete': True,
       'limitations': ['operational manual census, not human ground-truth complete certification', 'attention characters are textual allocation, not mental dwell time']}
(W / 'detail_review.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
out = W / 'detail_metrics.json'
if out.exists():
    out.unlink()
r = subprocess.run([sys.executable, str(TOOL), '--body', str(body_path), '--review', str(W / 'detail_review.json'), '--out', str(out)], capture_output=True, text=True, encoding='utf-8')
if r.returncode != 0:
    raise SystemExit(r.stderr[-2000:])
m = json.loads(out.read_text(encoding='utf-8'))
s = m['summary']
print('families', s['family_n'], 'per10k', round(s['family_per10k'], 2), 'occ', s['occurrence_n'], 'single', round(s['single_fraction'], 3),
      'union', round(s['attention_union_fraction'], 3), 'late_first', round(s['late_first_family_fraction'], 3), 'last20_return', s['last20_return_family_n'])
print('types', s['type_family_n_multilabel'], 'relations', s['plot_relation_n'])
print('U', s['function_occurrence_tuple_n'], 'X', s['reuse_occurrence_tuple_n'])
print('gap', {k: (round(v, 3) if isinstance(v, float) else v) for k, v in (s['property_recurrence_gap_fraction'] or {}).items()})
for k, v in m['human12_comparison'].items():
    print(' ', k, 'cand', round(v['candidate'], 3) if v['candidate'] is not None else None, 'ref', round(v['observed_min'], 3), '~', round(v['observed_max'], 3), 'med', round(v['reference_median'], 3), 'OUT' if v['outside_observed_range'] else '')
