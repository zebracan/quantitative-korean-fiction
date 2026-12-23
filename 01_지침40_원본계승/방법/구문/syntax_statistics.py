"""Portable v40.7 syntax statistics. Python standard library only.

Preserves historical counts; never infers semantic/function labels or literary quality.
Usage: python syntax_statistics.py --verify
       python syntax_statistics.py --recompute
       python syntax_statistics.py --prepare draft.txt --output annotation_template.json
       python syntax_statistics.py --seal-boundaries reviewed_template.json --output boundary_sealed.json
       python syntax_statistics.py --compare completed_annotations.json --output comparison.json
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import argparse
import collections
import hashlib
import json
import re
import statistics

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent.parent
DATA = PACKAGE / '통계' / '구문'
STRUCTURES = {'S', 'E', 'J', 'M', 'F'}
FUNCTIONS = {'EV', 'PE', 'BG', 'IN', 'AF', 'HY', 'VO', 'DI', 'KN', 'FR'}
SUBTYPES = set('anqwpscktv mgrzx'.replace(' ', ''))
DATASETS = {
    'human_full': 'human_full_710_rows.json',
    'human_transfer': 'human_transfer_92_rows.json',
    'v39.6': 'ai_v39_6_529_rows.json',
    'v40.1': 'ai_v40_1_rows.json',
    'v40.5': 'ai_v40_5_rows.json',
    'v40.7': 'ai_v40_7_483_rows.json',
}

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def pct(k, n):
    return round(100 * k / n, 2) if n else None

def quantile(v, q):
    if not v:
        return None
    v = sorted(v)
    pos = (len(v) - 1) * q
    a = int(pos)
    b = min(a + 1, len(v) - 1)
    return round(v[a] + (v[b] - v[a]) * (pos - a), 3)

def stats(rr):
    n = len(rr)
    chars = sum(r['chars'] for r in rr)
    counter = collections.Counter(r['structure'] for r in rr)
    mass = collections.Counter()
    for r in rr:
        mass[r['structure']] += r['chars']
    return dict(n=n, char_sum=chars,
                chars_mean=round(chars / n, 3) if n else None,
                chars_median=statistics.median([r['chars'] for r in rr]) if n else None,
                p90=quantile([r['chars'] for r in rr], .9),
                p95=quantile([r['chars'] for r in rr], .95),
                structure_count=dict(counter),
                structure_percent={k: pct(v, n) for k, v in counter.items()},
                structure_char_percent={k: pct(v, chars) for k, v in mass.items()},
                long_gt50=sum(r['chars'] > 50 for r in rr),
                long_gt50_percent=pct(sum(r['chars'] > 50 for r in rr), n),
                primary_functions=dict(collections.Counter(r['function_primary'] for r in rr)),
                small_cell=n < 20)

def by(rr, key):
    return {str(k): stats([r for r in rr if r.get(key) == k])
            for k in sorted({r.get(key) for r in rr if r.get(key) is not None}, key=str)}

def length_bin(chars):
    return '<=25' if chars <= 25 else '26-50' if chars <= 50 else '51-80' if chars <= 80 else '>80'

def exclusive_position(r):
    p, n = r.get('paragraph_sentence'), r.get('paragraph_n')
    if p is None or n is None:
        return None
    if n == 1:
        return 'only'
    return 'initial' if p == 1 else 'final' if p == n else 'middle'

def validate(rows):
    errors = []
    ids = set()
    for i, r in enumerate(rows):
        identifier = (r.get('work', 'candidate'), r.get('id', r.get('sid')))
        if identifier in ids or identifier[1] is None:
            errors.append(f'row {i}: missing or duplicate ID')
        ids.add(identifier)
        if r.get('structure') not in STRUCTURES:
            errors.append(f'{identifier}: structure must be manually assigned')
        if r.get('function_primary') not in FUNCTIONS:
            errors.append(f'{identifier}: function_primary must be manually assigned')
        if not isinstance(r.get('chars'), int) or r['chars'] < 1:
            errors.append(f'{identifier}: invalid chars')
        if 'text' in r and len(r['text']) != r.get('chars'):
            errors.append(f'{identifier}: chars does not match text')
        if not set(r.get('subtypes', r.get('structure_subtypes', []))) <= SUBTYPES:
            errors.append(f'{identifier}: unknown subtype')
        if not set(r.get('secondary_functions', r.get('function_secondary', []))) <= FUNCTIONS:
            errors.append(f'{identifier}: unknown secondary function')
    if errors:
        raise ValueError('\n'.join(errors[:40]) + f'\nTotal errors: {len(errors)}')

def conditionals(rows):
    validate(rows)
    rr = []
    for original in rows:
        r = dict(original)
        r['length_bin'] = length_bin(r['chars'])
        r['position_exclusive'] = exclusive_position(r)
        r['subtypes'] = r.get('subtypes', r.get('structure_subtypes', []))
        rr.append(r)
    transitions, functions = collections.Counter(), collections.Counter()
    for a, b in zip(rr, rr[1:]):
        if a.get('paragraph') is not None and (a.get('work'), a['paragraph']) == (b.get('work'), b.get('paragraph')):
            transitions[a['structure'] + '>' + b['structure']] += 1
            functions[a['function_primary'] + '>' + b['function_primary']] += 1
    grouped = collections.defaultdict(list)
    for r in rr:
        grouped[(r['function_primary'], r['structure'], r['length_bin'], r['position_exclusive'])].append(r)
    subtype_function = {}
    for f in sorted({r['function_primary'] for r in rr}):
        subset = [r for r in rr if r['function_primary'] == f]
        counts = collections.Counter(t for r in subset for t in set(r['subtypes']))
        combos = collections.Counter(''.join(sorted(set(r['subtypes']))) for r in subset)
        subtype_function[f] = {'n': len(subset), 'subtype_sentence_counts': dict(counts),
                               'subtype_sentence_percent': {t: pct(n, len(subset)) for t, n in counts.items()},
                               'exact_combination_count': dict(combos), 'multi_label': True}
    return {
        'whole': stats(rr), 'function': by(rr, 'function_primary'),
        'structure': by(rr, 'structure'), 'length_bin': by(rr, 'length_bin'),
        'section': by(rr, 'section'), 'quartile': by(rr, 'quartile'),
        'direct_speech': by(rr, 'direct_speech'),
        'paragraph_position_exclusive': by(rr, 'position_exclusive'),
        'paragraph_position_nonexclusive': {
            p: stats([r for r in rr if p in r.get('paragraph_position_flags', [])])
            for p in ['only', 'initial', 'middle', 'final']},
        'subtype_by_primary_function': subtype_function,
        'joint_function_structure_length_position': [
            {'primary_function': k[0], 'structure': k[1], 'length_bin': k[2], 'position': k[3],
             'n': len(v), 'chars_mean': round(sum(r['chars'] for r in v) / len(v), 3),
             'ids': [r.get('id', r.get('sid')) for r in v], 'small_cell': len(v) < 20}
            for k, v in sorted(grouped.items(), key=lambda item: str(item[0]))],
        'within_paragraph_transitions': {'n': sum(transitions.values()), 'structure': dict(transitions), 'function': dict(functions)},
        'warning': '빈도는 관측값이다. 모든 장르에 강제할 통과 범위가 아니다. 하위유형은 복수라 백분율 합계가100을 넘을 수 있다.'}

def split_counts(data, overrides=None):
    out = collections.defaultdict(list)
    for r in data['rows']:
        losses = r['variants'][r['selected_actual_variant']]['loss']
        klass = r['split_class']
        if overrides and r['id'] in overrides:
            losses = overrides[r['id']]['new_loss']
            klass = overrides[r['id']]['sensitivity_class']
        out[r['work']].append((klass, losses, r['function_primary']))
    return {w: {'n': len(v), 'counts': dict(collections.Counter(x[0] for x in v)),
                'selected_rhythm': dict(collections.Counter(str(x[1]['rhythm']) for x in v)),
                'by_function': {f: {'n': len([x for x in v if x[2] == f]),
                                    'counts': dict(collections.Counter(x[0] for x in v if x[2] == f))}
                                for f in sorted({x[2] for x in v})}}
            for w, v in out.items()}

def recompute():
    datasets = {k: load(DATA / f) for k, f in DATASETS.items()}
    result = {'method': '기존 주석을 원문 없이 재집계; 새로운 의미 독해·장르 추정 없음.',
              'datasets': {k: conditionals(v) for k, v in datasets.items() if k != 'human_transfer'},
              'transfer_by_work': {w: conditionals([r for r in datasets['human_transfer'] if r['work'] == w])
                                   for w in sorted({r['work'] for r in datasets['human_transfer']})},
              'limitations': ['인간 전편1+의도적 연속표본3. 모집단·작가전체·장르별 허용범위 아님.',
                              '기준작가_D 표본은 추출 공백/문단 손실 때문에 길이와 문단 위치의 대등 비교 제외.',
                              '기존 v40 코드북의 하위유형은 정보 포장 분류이며 확정 통사분석이 아니다.']}
    human_split = load(DATA / 'human_split_ratings.json')
    overrides = {r['id']: r for r in load(DATA / 'human_core_sensitivity.json')['rows']}
    result['human_split_original'] = split_counts(human_split)
    result['human_split_sensitivity'] = split_counts(human_split, overrides)
    result['v40_7_split'] = split_counts(load(DATA / 'ai_v40_7_split_ratings.json'))
    return result

def verify(result):
    original = load(DATA / 'human_original_measurements.json')
    current = result['datasets']['human_full']
    checks = {'human_whole': current['whole'] == original['author_a_full'],
              'human_functions': current['function'] == original['author_a_function'],
              'human_sections': current['section'] == original['author_a_section'],
              'human_quartiles': current['quartile'] == original['author_a_quartile'],
              'human_positions': current['paragraph_position_nonexclusive'] == original['author_a_paragraph_position_nonexclusive']}
    final = load(DATA / 'ai_v40_7_original_measurements.json')
    for key in ['whole', 'function', 'section', 'quartile', 'paragraph_position_nonexclusive']:
        checks['v40_7_' + key] = result['datasets']['v40.7'][key] == final[key]
    historical = load(DATA / 'historical_final_comparison.json')
    for version in ['v39.6', 'v40.1', 'v40.5', 'v40.7']:
        target = historical['v39.6'] if version == 'v39.6' else historical['candidates'][version]
        for key in ['whole', 'function']:
            checks[version + '_' + key] = result['datasets'][version][key] == target[key]
    for title, values in result['transfer_by_work'].items():
        checks['transfer_' + title] = values['whole'] == original['transfer_work'][title]
        checks['transfer_function_' + title] = values['function'] == original['transfer_work_function'][title]
    checks['human_adjusted_counts'] = result['human_split_sensitivity']['기준단편_W11']['counts'] == {'easy': 26, 'boundary': 60}
    checks['candidate_split_counts'] = result['v40_7_split']['선행작v40.7']['counts'] == {'easy': 26, 'boundary': 21}
    checks['long_row_denominators'] = all(
        {r['id'] for r in load(DATA / split_file)['rows'] if r['work'] == work}
        == {r['id'] for r in load(DATA / row_file) if r['chars'] > 50}
        for split_file, row_file, work in [('human_split_ratings.json', 'human_full_710_rows.json', '기준단편_W11'),
                                         ('ai_v40_7_split_ratings.json', 'ai_v40_7_483_rows.json', '선행작v40.7')])
    report = {'pass': all(checks.values()), 'checks': checks,
              'quality_gate': False, 'meaning': '집계 재현성 검사. 주석 정확성·문학성 합격 판정이 아님.'}
    if not report['pass']:
        raise ValueError(json.dumps(report, ensure_ascii=False, indent=2))
    return report

def split_line(s):
    bounds = []
    for match in re.finditer(r'[.!?]+[”\"]?', s):
        if match.group().count('.') >= 3:
            continue
        if match.end() == len(s) or s[match.end()].isspace():
            bounds.append(match.end())
    if not bounds or bounds[-1] != len(s):
        bounds.append(len(s))
    result, start = [], 0
    for end in bounds:
        begin = start
        while begin < end and s[begin].isspace():
            begin += 1
        if begin < end:
            result.append(s[begin:end])
        start = end
    return result

def prepare(path):
    raw = Path(path).read_bytes()
    text = raw.decode('utf-8-sig')
    rows, p = [], 0
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#') or re.match(r'^\[\^[^\]]+\]:', line):
            continue
        line = re.sub(r'\[\^[^\]]+\]', '', line)
        units = split_line(line)
        p += 1
        for j, sentence in enumerate(units, 1):
            flags = (['only'] if len(units) == 1 else []) + (['initial'] if j == 1 else []) + (['final'] if j == len(units) else []) + (['middle'] if 1 < j < len(units) else [])
            rows.append({'id': f'C{len(rows)+1:04d}', 'work': 'candidate', 'source_line': lineno,
                         'paragraph': p, 'paragraph_sentence': j, 'paragraph_n': len(units),
                         'paragraph_position_flags': flags, 'text': sentence, 'chars': len(sentence),
                         'eojeol': len(sentence.split()), 'structure': None, 'subtypes': [],
                         'function_primary': None, 'secondary_functions': [],
                         'direct_speech': None, 'section': None, 'quartile': None})
    return {'source_sha256': hashlib.sha256(raw).hexdigest(), 'boundary_review_required': True,
            'boundary_review_attested': False, 'expected_unit_count': len(rows),
            'expected_ids': [r['id'] for r in rows],
            'warning': '한 비어있지 않은 줄을 문단으로 간주한 초기 분절이다. 줄바꿈/인용/장제목/소수점을 사람이 확인하고 주석해야 한다. 의미 라벨은 자동 추정하지 않았다.', 'rows': rows}

def boundary_payload(rows):
    fields = ['id', 'work', 'paragraph', 'paragraph_sentence', 'paragraph_n',
              'paragraph_position_flags', 'text', 'chars']
    return [{k: r.get(k) for k in fields} for r in rows]

def boundary_hash(rows):
    blob = json.dumps(boundary_payload(rows), ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()

def check_candidate_boundaries(document):
    if not isinstance(document, dict) or not isinstance(document.get('rows'), list):
        raise ValueError('후보는 source_sha256·expected_unit_count·rows가 있는 문서여야 합니다. 행 배열만 주면 거부합니다.')
    rows = document['rows']
    if not rows:
        raise ValueError('빈 원고는 허용하지 않습니다.')
    if not re.fullmatch(r'[a-fA-F0-9]{64}', str(document.get('source_sha256', ''))):
        raise ValueError('원고 source_sha256이 필요합니다.')
    expected_ids = [f'C{i:04d}' for i in range(1, len(rows) + 1)]
    if [r.get('id') for r in rows] != expected_ids:
        raise ValueError('확정 후보 ID는 C0001부터 연속이어야 합니다. 누락/중복/순서/경계 수정을 확인하십시오.')
    groups = collections.OrderedDict()
    last_paragraph = None
    for r in rows:
        if not isinstance(r.get('text'), str) or not r['text'] or len(r['text']) != r.get('chars'):
            raise ValueError(f"{r.get('id')}: 후보 text와 chars를 확인하십시오.")
        p = r.get('paragraph')
        if not isinstance(p, int) or p < 1:
            raise ValueError(f"{r['id']}: 문단 번호가 필요합니다.")
        if p != last_paragraph and p in groups:
            raise ValueError('이미 끝난 문단 번호가 다시 등장합니다.')
        groups.setdefault(p, []).append(r)
        last_paragraph = p
    if list(groups) != list(range(1, len(groups) + 1)):
        raise ValueError('문단 번호는1부터 연속이어야 합니다.')
    for p, group in groups.items():
        for j, r in enumerate(group, 1):
            if r.get('paragraph_n') != len(group) or r.get('paragraph_sentence') != j:
                raise ValueError(f"{r['id']}: 문단 길이/문단 내 위치가 실제 행과 다릅니다.")
            flags = (['only'] if len(group) == 1 else []) + (['initial'] if j == 1 else []) + (['final'] if j == len(group) else []) + (['middle'] if 1 < j < len(group) else [])
            if set(r.get('paragraph_position_flags', [])) != set(flags):
                raise ValueError(f"{r['id']}: 문단 위치 flag가 실제 위치와 다릅니다.")
    return rows

def seal_boundaries(document):
    rows = check_candidate_boundaries(document)
    if document.get('boundary_review_attested') is not True:
        raise ValueError('먼저 전편 경계를 검토하고 boundary_review_attested를 true로 선언해야 합니다. 이 선언이 실제 독해를 자동 입증하지는 않습니다.')
    document['boundary_review_required'] = False
    document['expected_unit_count'] = len(rows)
    document['expected_ids'] = [r['id'] for r in rows]
    document['expected_boundary_sha256'] = boundary_hash(rows)
    document['expected_char_sum'] = sum(r['chars'] for r in rows)
    document['seal_note'] = '경계 검토 선언 후 잠금. 전편 독해의 실제 수행 여부 자체는 자동 검증할 수 없다. 본문을 바꾸면 새 경계 잠금과 문맥 주석이 필요하다.'
    return document

def validate_candidate(document):
    rows = check_candidate_boundaries(document)
    if document.get('boundary_review_required') is not False or document.get('boundary_review_attested') is not True:
        raise ValueError('후보 경계 검토와 --seal-boundaries 단계가 미완료입니다.')
    if document.get('expected_unit_count') != len(rows) or document.get('expected_ids') != [r['id'] for r in rows]:
        raise ValueError('잠근 총수/전체ID와 현재 주석행이 다릅니다. 일부 행만 분석해서는 통과할 수 없습니다.')
    if document.get('expected_boundary_sha256') != boundary_hash(rows):
        raise ValueError('경계/문단/본문이 잠금 이후 변경됐습니다. 경계를 재확인하고 전체 관련 주석을 검토하십시오.')
    if document.get('expected_char_sum') != sum(r['chars'] for r in rows):
        raise ValueError('확정 문자량과 현재 행의 문자량이 다릅니다.')
    validate(rows)
    missing_speech = [r['id'] for r in rows if not isinstance(r.get('direct_speech'), bool)]
    if missing_speech:
        raise ValueError('모든 후보행의 직접화법 여부도 문맥에서 확인하십시오. 미완료: ' + ', '.join(missing_speech[:20]))
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--recompute', action='store_true')
    parser.add_argument('--prepare', type=Path)
    parser.add_argument('--seal-boundaries', type=Path)
    parser.add_argument('--compare', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.prepare:
        if not args.output:
            parser.error('--prepare requires --output')
        save(args.output, prepare(args.prepare))
        print('분절 초안 저장. 수동 경계 확인·문맥 주석은 미완료입니다.')
        return
    if args.seal_boundaries:
        if not args.output:
            parser.error('--seal-boundaries requires --output')
        save(args.output, seal_boundaries(load(args.seal_boundaries)))
        print('전편 경계 총수·ID·본문/문단 해시 저장. 실제 독해 여부를 자동 보증하지는 않습니다.')
        return
    result = recompute()
    report = verify(result)
    if args.compare:
        candidate = load(args.compare)
        rows = validate_candidate(candidate)
        comparison = {'candidate': conditionals(rows), 'references': result,
                      'coverage': {'expected_unit_count': candidate['expected_unit_count'],
                                   'annotated_unit_count': len(rows),
                                   'boundary_sha256_verified': True,
                                   'source_sha256': candidate['source_sha256'],
                                   'source_hash_rechecked_against_manuscript_file': False,
                                   'reading_itself_automatically_verified': False,
                                   'missing_optional_dimensions': {k: sum(r.get(k) is None for r in rows) for k in ['section', 'quartile']}},
                      'quality_pass': None, 'warning': '관측값 비교이며 자동 문학성 합격 판정이 아니다. 비교 기준과 해석을 원고 수정 전에 고정할 것.'}
        if not args.output:
            parser.error('--compare requires --output')
        save(args.output, comparison)
    elif args.recompute:
        save(args.output or DATA / 'recomputed_conditionals.json', result)
    if args.verify or args.recompute or not args.compare:
        print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
