# -*- coding: utf-8 -*-
"""continuity_ledger.py: 계량문학론 v68 고분량(L > 30,000자) Part 분할 집필용 연속성 원장 관리 도구 (표준 라이브러리 전용).
Usage:
  python -X utf8 -I -B continuity_ledger.py init <ledger.json> --target-len <L> [--parts P] [--voice-anchor "..."] [--master-ledger <md>]
  python -X utf8 -I -B continuity_ledger.py lock-part <ledger.json> --part <p> --text <part.txt> --state-json <meta.json>
  python -X utf8 -I -B continuity_ledger.py context-pack <ledger.json> --next-part <p> --out <context.md>
  python -X utf8 -I -B continuity_ledger.py status <ledger.json>
  python -X utf8 -I -B continuity_ledger.py verify-stitch <ledger.json> --out <full.txt>
  python -X utf8 -I -B continuity_ledger.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True


def init_ledger(
    ledger_path: Path,
    target_len: int,
    parts: int = 0,
    voice_anchor: str = '',
    master_ledger: str = '',
) -> dict:
    parts_n = int(parts) if parts and int(parts) > 0 else max(2, round(int(target_len) / 20000.0))
    data = {
        'version': 'v68',
        'target_len': int(target_len),
        'total_parts': parts_n,
        'recommended_part_len': round(int(target_len) / max(1, parts_n)),
        'master_ledger_path': master_ledger or '',
        'voice_anchor': voice_anchor or '',
        'locked_parts': {},
        'info_matrix': {},
        'open_fam_stack': [],
        'closed_fams': [],
        'calendar_clock': '',
    }
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return data


def lock_part(ledger_path: Path, part_no: int, text_path: Path, state_json_path: Path) -> dict:
    ledger = json.loads(ledger_path.read_text(encoding='utf-8-sig'))
    part_no = int(part_no)
    if part_no < 1 or part_no > int(ledger['total_parts']):
        raise ValueError(f'part {part_no} out of 1..{ledger["total_parts"]}')
    if part_no > 1 and str(part_no - 1) not in ledger['locked_parts']:
        raise ValueError(f'cannot lock part {part_no} before part {part_no - 1} is locked')

    txt = text_path.read_bytes().decode('utf-8-sig').replace('\r\n', '\n')
    meta = json.loads(state_json_path.read_text(encoding='utf-8-sig'))

    # 1. Info asymmetry matrix monotonic non-regression check
    old_info: dict = ledger.get('info_matrix', {})
    new_info: dict = meta.get('info_matrix', {})
    forgotten_allowed: dict = meta.get('explicit_forgetting', {})
    for actor, prev_facts in old_info.items():
        if actor not in new_info:
            raise ValueError(f'INFO_REGRESSION: actor {actor!r} missing from part {part_no} info_matrix')
        missing = set(prev_facts) - set(new_info[actor])
        allowed = set(forgotten_allowed.get(actor, []))
        unexpected = missing - allowed
        if unexpected:
            raise ValueError(
                f'INFO_REGRESSION: actor {actor!r} lost known facts {sorted(unexpected)} without explicit_forgetting'
            )

    merged_info = dict(old_info)
    for actor, facts in new_info.items():
        cur = set(facts)
        if actor in merged_info:
            allowed = set(forgotten_allowed.get(actor, []))
            cur = (set(merged_info[actor]) - allowed) | cur
        merged_info[actor] = sorted(cur)
    ledger['info_matrix'] = merged_info

    # 2. Update open/closed detail family stack
    open_stack = set(ledger.get('open_fam_stack', []))
    closed_stack = set(ledger.get('closed_fams', []))
    for f in meta.get('opened_fams', []):
        if f not in closed_stack:
            open_stack.add(f)
    for f in meta.get('closed_fams', []):
        open_stack.discard(f)
        closed_stack.add(f)
    ledger['open_fam_stack'] = sorted(open_stack)
    ledger['closed_fams'] = sorted(closed_stack)

    if meta.get('voice_anchor'):
        ledger['voice_anchor'] = str(meta['voice_anchor']).strip()
    if meta.get('calendar_clock'):
        ledger['calendar_clock'] = str(meta['calendar_clock']).strip()

    body_clean = txt.rstrip('\n')
    tail_2000 = body_clean[-2000:]
    summary = str(meta.get('part_summary') or meta.get('summary') or '').strip()

    ledger['locked_parts'][str(part_no)] = {
        'text_path': str(text_path),
        'chars_lf': len(body_clean),
        'calendar_clock': ledger.get('calendar_clock', ''),
        'end_state': meta.get('end_state', {}),
        'part_summary': summary,
        'tail_2000': tail_2000,
    }
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding='utf-8')
    return ledger


def build_context_pack(ledger_path: Path, next_part: int, out_path: Path) -> str:
    ledger = json.loads(ledger_path.read_text(encoding='utf-8-sig'))
    nxt = int(next_part)
    prev_key = str(nxt - 1)
    if prev_key not in ledger['locked_parts']:
        raise ValueError(f'part {nxt - 1} must be locked before building context-pack for part {nxt}')
    prev = ledger['locked_parts'][prev_key]

    lines = [
        f'# Part {nxt} 집필 인계 문맥 팩 (총 {ledger["total_parts"]}부 중 {nxt}부 — `v68` 연속성 원장)',
        '',
        '## 1. 시점·문체 닻 (`voice_anchor`) & 마스터 잠금표 경로',
        f'- 화자·문체 닻: {ledger.get("voice_anchor") or "(앞 Part와 동일한 화자·시제·호칭 거리 유지)"}',
        f'- 마스터 15줄 잠금표: {ledger.get("master_ledger_path") or "(01_장면설계_v68.md §D 참조)"}',
        f'- 직전 Part 종료 시점 달력·시각(`calendar_clock`): {prev.get("calendar_clock") or ledger.get("calendar_clock") or "(미기재)"}',
        '',
        f'## 2. Part {nxt - 1} 종료 상태 (`end_state`) & 요약',
        f'- 요약: {prev.get("part_summary") or "(미기재)"}',
        f'- 종료 상태: `{json.dumps(prev.get("end_state", {}), ensure_ascii=False)}`',
        '',
        '## 3. 누적 인물 인지 원장 (`info_matrix` — 기인지 사실 망각·재발견 금지)',
        '```json',
        json.dumps(ledger.get('info_matrix', {}), ensure_ascii=False, indent=2),
        '```',
        '',
        '## 4. 미회수 모티프·디테일 계열 스택 (`open_fam_stack` — 필요 시 변주·회수, 새 Part 단발 디테일은 50% 이상 창발)',
        json.dumps(ledger.get('open_fam_stack', []), ensure_ascii=False),
        '',
        f'## 5. 직전 Part 말미 생문맥 (`tail_2000`, {len(prev["tail_2000"])}자 — 호흡·문체 직결용)',
        '```text',
        prev['tail_2000'],
        '```',
    ]
    content = '\n'.join(lines) + '\n'
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding='utf-8')
    return content


def verify_stitch(ledger_path: Path, out_path: Path) -> dict:
    ledger = json.loads(ledger_path.read_text(encoding='utf-8-sig'))
    total = int(ledger['total_parts'])
    chunks = []
    part_lens = []
    for pno in range(1, total + 1):
        key = str(pno)
        if key not in ledger['locked_parts']:
            raise ValueError(f'STITCH_FAIL: part {pno} is not locked')
        tp = Path(ledger['locked_parts'][key]['text_path'])
        if not tp.is_file():
            raise FileNotFoundError(f'STITCH_FAIL: missing part file {tp}')
        body = tp.read_bytes().decode('utf-8-sig').replace('\r\n', '\n').strip('\n')
        chunks.append(body)
        part_lens.append(len(body))

    stitched = '\n\n'.join(chunks) + '\n'
    total_len = len(stitched.rstrip('\n'))
    target = int(ledger['target_len'])
    tol_lo = int(target * 0.80)
    tol_hi = int(target * 1.25)
    if not (tol_lo <= total_len <= tol_hi):
        raise ValueError(f'STITCH_FAIL: total length {total_len:,} outside 0.80x..1.25x of target {target:,}')

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(stitched.encode('utf-8'))
    return {'total_parts': total, 'total_chars_lf': total_len, 'target_len': target, 'part_lens': part_lens, 'out': str(out_path)}


def run_self_test() -> int:
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        lp = tdir / 'ledger.json'
        d = init_ledger(lp, target_len=40000, parts=2, voice_anchor='1인칭 과거형, 동업자 반말/고객 해요체')
        assert d['total_parts'] == 2 and d['version'] == 'v68'

        p1_txt = tdir / 'part1.txt'
        p1_txt.write_text('가' * 19500 + '\n', encoding='utf-8')
        p1_meta = tdir / 'part1_meta.json'
        p1_meta.write_text(json.dumps({
            'calendar_clock': '10월 12일 화요일 저녁',
            'end_state': {'주인공': '작업실 정산 완료, 계약서 의문 품음'},
            'part_summary': '첫 계약서 대조에서 누락 항목을 발견한다.',
            'info_matrix': {'화자': ['계약서_누락_발견'], '동료': ['거래처_이전_사실']},
            'opened_fams': ['낡은_열쇠', '녹슨_셔터'],
            'closed_fams': [],
        }, ensure_ascii=False), encoding='utf-8')
        lock_part(lp, 1, p1_txt, p1_meta)

        ctx_md = tdir / 'part2_context.md'
        ctx = build_context_pack(lp, 2, ctx_md)
        assert '계약서_누락_발견' in ctx and '10월 12일 화요일 저녁' in ctx

        # Verify INFO_REGRESSION raises when known fact is dropped without explicit_forgetting
        p2_txt = tdir / 'part2.txt'
        p2_txt.write_text('나' * 20200 + '\n', encoding='utf-8')
        bad_meta = tdir / 'part2_bad.json'
        bad_meta.write_text(json.dumps({
            'calendar_clock': '10월 15일 금요일 밤',
            'info_matrix': {'화자': [], '동료': ['거래처_이전_사실']},
        }, ensure_ascii=False), encoding='utf-8')
        raised = False
        try:
            lock_part(lp, 2, p2_txt, bad_meta)
        except ValueError as e:
            raised = 'INFO_REGRESSION' in str(e)
        assert raised, 'Expected INFO_REGRESSION to be raised'

        good_meta = tdir / 'part2_good.json'
        good_meta.write_text(json.dumps({
            'calendar_clock': '10월 15일 금요일 밤',
            'end_state': {'화자': '원본 대장 확보 후 계약 파기'},
            'part_summary': '원본 대장을 대조해 결착을 짓는다.',
            'info_matrix': {'화자': ['계약서_누락_발견', '원본_대장_확인'], '동료': ['거래처_이전_사실']},
            'opened_fams': [],
            'closed_fams': ['낡은_열쇠'],
        }, ensure_ascii=False), encoding='utf-8')
        lock_part(lp, 2, p2_txt, good_meta)

        full_out = tdir / 'full.txt'
        st = verify_stitch(lp, full_out)
        assert st['total_parts'] == 2 and st['total_chars_lf'] == 19500 + 20200 + 2

    print('CONTINUITY_LEDGER_V69_SELF_TEST_OK')
    return 0


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass
    if '--self-test' in sys.argv:
        sys.exit(run_self_test())

    ap = argparse.ArgumentParser(description='계량문학론 v69 고분량 분할 집필 연속성 원장')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p_init = sub.add_parser('init')
    p_init.add_argument('ledger')
    p_init.add_argument('--target-len', type=int, required=True)
    p_init.add_argument('--parts', type=int, default=0)
    p_init.add_argument('--voice-anchor', default='')
    p_init.add_argument('--master-ledger', default='')

    p_lock = sub.add_parser('lock-part')
    p_lock.add_argument('ledger')
    p_lock.add_argument('--part', type=int, required=True)
    p_lock.add_argument('--text', required=True)
    p_lock.add_argument('--state-json', required=True)

    p_pack = sub.add_parser('context-pack')
    p_pack.add_argument('ledger')
    p_pack.add_argument('--next-part', type=int, required=True)
    p_pack.add_argument('--out', required=True)

    p_st = sub.add_parser('status')
    p_st.add_argument('ledger')

    p_stitch = sub.add_parser('verify-stitch')
    p_stitch.add_argument('ledger')
    p_stitch.add_argument('--out', required=True)

    args = ap.parse_args()
    try:
        if args.cmd == 'init':
            d = init_ledger(Path(args.ledger), args.target_len, args.parts, args.voice_anchor, args.master_ledger)
            print(f'initialized v69 ledger: target_len={d["target_len"]:,}, total_parts={d["total_parts"]} -> {args.ledger}')
        elif args.cmd == 'lock-part':
            d = lock_part(Path(args.ledger), args.part, Path(args.text), Path(args.state_json))
            pinfo = d['locked_parts'][str(args.part)]
            print(f'locked part {args.part}/{d["total_parts"]}: {pinfo["chars_lf"]:,} chars, open_fams={len(d["open_fam_stack"])}, actors={len(d["info_matrix"])}')
        elif args.cmd == 'context-pack':
            ctx = build_context_pack(Path(args.ledger), args.next_part, Path(args.out))
            print(f'wrote context-pack for part {args.next_part} -> {args.out} ({len(ctx):,} chars)')
        elif args.cmd == 'status':
            d = json.loads(Path(args.ledger).read_text(encoding='utf-8-sig'))
            print(json.dumps({
                'version': d.get('version'),
                'target_len': d.get('target_len'),
                'total_parts': d.get('total_parts'),
                'locked_parts': sorted(int(k) for k in d.get('locked_parts', {})),
                'calendar_clock': d.get('calendar_clock'),
                'open_fam_stack': d.get('open_fam_stack'),
                'actors': list(d.get('info_matrix', {}).keys()),
            }, ensure_ascii=False, indent=2))
        elif args.cmd == 'verify-stitch':
            st = verify_stitch(Path(args.ledger), Path(args.out))
            print(f'STITCH_OK: {st["total_parts"]} parts -> {st["out"]} ({st["total_chars_lf"]:,} LF chars, target={st["target_len"]:,})')
    except Exception as exc:
        print('ERROR:', exc, file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
