"""표준 라이브러리만 사용하는 새 원고 주석 집계기. 의미 라벨은 생성하지 않는다."""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True

import argparse
import collections
import json
from pathlib import Path


def aggregate(rows):
    counts = collections.Counter(row['label'] for row in rows)
    chars = sum(row['characters'] for row in rows)
    inner = counts['I'] + counts['M']
    pure_chars = sum(row['characters'] for row in rows if row['label'] == 'I')
    broad_chars = sum(row['characters'] for row in rows if row['label'] in {'I', 'M'})
    n = len(rows)
    return {
        'n': n,
        'all_characters': chars,
        'label_counts': dict(counts),
        'inner_containing_n': inner,
        'inner_containing_pct': round(100 * inner / n, 2),
        'pure_I_context_chars_pct': round(100 * pure_chars / chars, 2),
        'I_M_context_chars_pct': round(100 * broad_chars / chars, 2),
    }


def verify_reference():
    root = Path(__file__).resolve().parents[2] / '통계' / '인물과서사'
    reference = json.loads((root / '01_관측통계.json').read_text(encoding='utf-8-sig'))
    corpus = json.loads((root / '02_원문없는주석행.json').read_text(encoding='utf-8-sig'))
    checks = []

    def check(name, actual, expected):
        checks.append({'test': name, 'pass': actual == expected, 'actual': actual, 'expected': expected})

    for ref in reference['sentence_sample_results']:
        src = ref['source']
        actual = aggregate([r for r in corpus['sample_sentence_units'] if r['source'] == src])
        for field, ref_field in [
            ('n', 'n'), ('label_counts', 'counts'), ('all_characters', 'chars_total'),
            ('inner_containing_pct', 'focal_inner_sentence_including_mixed_pct'),
            ('pure_I_context_chars_pct', 'narrow_I_char_pct'),
            ('I_M_context_chars_pct', 'broad_I_M_char_pct'),
        ]:
            check('sample ' + src + ' ' + field, actual[field], ref[ref_field])
    for ref in reference['full_paragraph_results']:
        src = ref['source']
        actual = aggregate([r for r in corpus['historical_full_paragraphs'] if r['source'] == src])
        for field, ref_field in [
            ('n', 'narrative_paragraph_n'), ('label_counts', 'label_counts'),
            ('all_characters', 'all_paragraph_chars'),
            ('inner_containing_n', 'inner_containing_paragraph_n'),
            ('inner_containing_pct', 'inner_containing_paragraph_pct'),
            ('pure_I_context_chars_pct', 'pure_I_context_chars_pct'),
            ('I_M_context_chars_pct', 'I_and_M_context_chars_pct'),
        ]:
            check('paragraph ' + src + ' ' + field, actual[field], ref[ref_field])
    ref = reference['v40_7_actual_measurements']
    rows = corpus['v40_7_full_paragraphs']
    actual = aggregate(rows)
    for field, ref_field in [
        ('n', 'paragraph_n'), ('label_counts', 'label_counts'), ('all_characters', 'all_chars'),
        ('inner_containing_n', 'inner_paragraph_n'), ('inner_containing_pct', 'inner_paragraph_pct'),
        ('pure_I_context_chars_pct', 'pure_I_context_chars_pct'),
        ('I_M_context_chars_pct', 'I_M_context_chars_pct'),
    ]:
        check('v40.7 ' + field, actual[field], ref[ref_field])
    for scene in ref['scenes']:
        lo, hi = scene['paragraph_range']
        actual = aggregate([r for r in rows if lo <= r['id'] <= hi])
        for field, ref_field in [
            ('n', 'n'), ('all_characters', 'all_chars'),
            ('inner_containing_n', 'inner_paragraph_n'),
            ('inner_containing_pct', 'inner_paragraph_pct'),
        ]:
            check('v40.7 scene ' + scene['scene'] + ' ' + field, actual[field], scene[ref_field])
    for key in ['sample_sentence_units', 'historical_full_paragraphs', 'v40_7_full_paragraphs']:
        rows = corpus[key]
        check('no duplicate ' + key, len(rows), len({(r['source'], r['id']) for r in rows}))
    return {
        'status': 'pass' if all(c['pass'] for c in checks) else 'fail',
        'scope': '패키지 안 원문 제거 행의 산술 재집계. 원문 의미 라벨의 타당성·문학성 검증 아님.',
        'counts': {
            'total': len(checks),
            'passed': sum(c['pass'] for c in checks),
            'failed': sum(not c['pass'] for c in checks),
        },
        'tests': checks,
    }


def main():
    parser = argparse.ArgumentParser(description='03_원고검수표.json 형식의 실제 문단 주석을 집계한다. 원문 자동 분류나 통계 적합 판정을 하지 않는다.')
    parser.add_argument('annotation_file', type=Path, nargs='?')
    parser.add_argument('--verify-reference', action='store_true', help='패키지 내부 기존 수치 95항목을 원문 없는 행에서 재집계한다.')
    args = parser.parse_args()
    if args.verify_reference:
        result = verify_reference()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result['status'] == 'pass' else 1
    if args.annotation_file is None:
        parser.error('새 원고 주석 파일 또는 --verify-reference를 지정해야 한다.')
    data = json.loads(args.annotation_file.read_text(encoding='utf-8-sig'))
    expected = data.get('work', {}).get('paragraph_n')
    rows = data.get('annotation_rows', [])
    errors = []
    if type(expected) is not int or expected <= 0:
        errors.append('work.paragraph_n에 실제 본문 문단 수를 양의 정수로 적어야 한다.')
    if not isinstance(rows, list) or not rows:
        errors.append('annotation_rows가 비어 있거나 배열이 아니다.')
        rows = []
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            errors.append(f'주석행 {index}가 객체가 아니다.')
            continue
        if type(row.get('paragraph_id')) is not int:
            errors.append(f'주석행 {index}: 문단 번호가 정수가 아니다.')
        if row.get('label') not in {'E', 'I', 'M', 'D', 'O', 'Q'}:
            errors.append(f'주석행 {index}: 미기록 또는 허용되지 않은 의미 라벨.')
        if type(row.get('characters')) is not int or row['characters'] <= 0:
            errors.append(f'주석행 {index}: 문자량이 양의 정수가 아니다.')
        if not isinstance(row.get('scene_id'), (str, int)) or row.get('scene_id') == '':
            errors.append(f'주석행 {index}: 장면 ID가 없다.')
    if not errors:
        ids = [row['paragraph_id'] for row in rows]
        if sorted(ids) != list(range(1, expected + 1)):
            errors.append('문단 ID는 제외 범위를 확정한 본문 1..paragraph_n과 정확히 일치해야 한다. 누락·중복·범위 밖 번호를 확인하라.')
    if errors:
        print(json.dumps({'status': 'invalid', 'errors': errors}, ensure_ascii=False, indent=2))
        return 1
    scenes = {}
    for row in rows:
        scenes.setdefault(str(row['scene_id']), []).append(row)
    print(json.dumps({
        'status': 'arithmetic_complete',
        'whole_work': aggregate(rows),
        'by_scene': {name: aggregate(part) for name, part in scenes.items()},
        'limits': [
            '주석행의 산술 집계이며 실제 원문 문자량·의미 라벨의 정확성을 자동 확인하지 않았다.',
            'I+M 문맥 문자량은 외부 사건을 포함한다. 정확한 내면 자체의 문자비율이 아니다.',
            '인간 작품과의 장르 적합·독자 효과·문학성 통과를 판정하지 않았다.',
        ],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
