# -*- coding: utf-8 -*-
"""check_prose_craft_audit.py: 계량문학론 v69 Pass B 문예경쟁력·반예증 장면력·한국어 자연성·탈AI 산문 감사 검증기 (P0/P1/P2 + 3라운드 하드캡, 표준 라이브러리 전용)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

REQUIRED_AXES_V64 = (
    'subtext_and_appraisal_movement',
    'clarity_hook_and_zero_glossary',
    'climax_catharsis_and_non_ledger_turn',
    'character_3d_and_phase_tonality',
    'korean_naturalness_and_collocation',
    'anti_sanitized_ai_voice',
)

LEGACY_V63_AXES = (
    'subtext_and_appraisal_movement',
    'clarity_hook_and_zero_glossary',
    'climax_catharsis_and_non_ledger_turn',
    'character_3d_and_phase_tonality',
    'dialogue_pragmatics_and_anti_strawman',
    'physical_and_epistemic_continuity',
    'anti_chop_and_padding_repetition',
)

MAX_AUDIT_ROUNDS = 3


def sha256_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def re_hex64(val: str) -> bool:
    return isinstance(val, str) and len(val) == 64 and all(c in '0123456789abcdef' for c in val.lower())


def validate_prose_craft_audit(
    audit: dict,
    body_path: Path | None = None,
    intent_path: Path | None = None,
    allow_legacy: bool = False,
) -> list[str]:
    errs: list[str] = []
    if not isinstance(audit, dict):
        return ['JSON 최상위 객체가 dict가 아님']

    if audit.get('critic_mode') != 'independent_prose_craft_critic':
        errs.append(f"critic_mode는 'independent_prose_craft_critic'여야 함 ({audit.get('critic_mode')!r})")

    if body_path is not None:
        exp_body_sha = sha256_lf(body_path)
        if audit.get('body_sha256') != exp_body_sha:
            errs.append(f"body_sha256 불일치 (audit={str(audit.get('body_sha256', ''))[:12]}, actual={exp_body_sha[:12]})")
    elif not re_hex64(audit.get('body_sha256', '')):
        errs.append('body_sha256가 유효한 64자리 SHA-256이 아님')

    if intent_path and intent_path.is_file():
        exp_int_sha = sha256_lf(intent_path)
        if audit.get('intent_sha256') != exp_int_sha:
            errs.append(f"intent_sha256 불일치 (audit={str(audit.get('intent_sha256', ''))[:12]}, actual={exp_int_sha[:12]})")

    axes = audit.get('axes')
    is_legacy = allow_legacy and isinstance(axes, dict) and ('dialogue_pragmatics_and_anti_strawman' in axes)
    req_axes = LEGACY_V63_AXES if is_legacy else REQUIRED_AXES_V64

    if not is_legacy:
        r_idx = audit.get('round_index')
        if not isinstance(r_idx, int) or not (1 <= r_idx <= MAX_AUDIT_ROUNDS):
            errs.append(f'v66 round_index는 1~{MAX_AUDIT_ROUNDS} 정수여야 함 ({r_idx!r})')

    if not isinstance(axes, dict):
        errs.append('axes 객체 누락')
    else:
        for ax_name in req_axes:
            ax = axes.get(ax_name)
            if not isinstance(ax, dict):
                errs.append(f'필수 평가 축 누락: {ax_name}')
                continue
            st = str(ax.get('status', '')).strip().upper()
            note = str(ax.get('evidence_note', '')).strip()
            if st != 'PASS':
                errs.append(f'{ax_name} status={st!r} != PASS')
            if len(note) < 30:
                errs.append(f'{ax_name}.evidence_note 너무 짧음 ({len(note)}자 < 30자 — 본문 인용 근거 명시 필요)')

    verdict = str(audit.get('verdict', '')).strip().upper()
    if verdict != 'PASS':
        errs.append(f'verdict={verdict!r} != PASS')

    if is_legacy:
        cut_targets = audit.get('cut_targets')
        if not isinstance(cut_targets, list) or len(cut_targets) > 0:
            errs.append('레거시 미삭제 cut_targets 잔존')
        fix_targets = audit.get('fix_targets', [])
        if not isinstance(fix_targets, list) or len(fix_targets) > 0:
            errs.append('레거시 미수정 fix_targets 잔존')
    else:
        p0 = audit.get('p0_blockers')
        if not isinstance(p0, list):
            errs.append('v66 p0_blockers는 배열이어야 함 (통과 시 빈 배열 [])')
        elif len(p0) > 0:
            errs.append(f'치명 결함(p0_blockers) {len(p0)}건 잔존')
        for opt_k in ('p1_majors', 'p2_notes'):
            if opt_k in audit and not isinstance(audit[opt_k], list):
                errs.append(f'{opt_k}는 배열이어야 함')

    return errs


def run_self_test() -> int:
    valid_v64 = {
        'critic_mode': 'independent_prose_craft_critic',
        'version': 'v69',
        'round_index': 1,
        'body_sha256': 'a' * 64,
        'intent_sha256': 'b' * 64,
        'verdict': 'PASS',
        'axes': {
            k: {'status': 'PASS', 'evidence_note': '본문 1~5문단의 구체적 행동과 대사 인용을 바탕으로 충분히 검증함.'}
            for k in REQUIRED_AXES_V64
        },
        'p0_blockers': [],
        'p1_majors': ['문단 18 미세 호흡 보강(1회 일괄 반영 대상, PASS 차단 사유 아님)'],
        'p2_notes': ['문단 40 참고 리듬 의견'],
    }
    assert validate_prose_craft_audit(valid_v64) == [], validate_prose_craft_audit(valid_v64)

    bad_p0 = dict(valid_v64)
    bad_p0['p0_blockers'] = ['클라이맥스 구두 장부 정산 잔존']
    errs = validate_prose_craft_audit(bad_p0)
    assert len(errs) == 1 and 'p0_blockers' in errs[0], errs

    bad_round = dict(valid_v64)
    bad_round['round_index'] = 5
    errs_r = validate_prose_craft_audit(bad_round)
    assert len(errs_r) == 1 and 'round_index' in errs_r[0], errs_r

    print('PROSE_AUDIT_V69_SELF_TEST_OK')
    return 0


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

    ap = argparse.ArgumentParser(description='계량문학론 v69 Pass B 문예·반예증 장면력·한국어 자연성·탈AI 감사 검증기')
    ap.add_argument('audit_json', nargs='?', help='prose_craft_audit.json 경로')
    ap.add_argument('--body', default='', help='검증 대상 본문.txt 경로')
    ap.add_argument('--intent', default='', help='00_의도명세.json 경로 (선택)')
    ap.add_argument('--allow-legacy', action='store_true', help='구 v63 7축 스키마 허용')
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--json', action='store_true', help='JSON 출력')
    args = ap.parse_args()

    if args.self_test:
        sys.exit(run_self_test())
    if not args.audit_json or not args.body:
        ap.error('Provide audit_json and --body, or use --self-test.')

    au_p = Path(args.audit_json)
    body_p = Path(args.body)
    int_p = Path(args.intent) if args.intent else None

    audit = json.loads(au_p.read_text(encoding='utf-8-sig'))
    errs = validate_prose_craft_audit(audit, body_p, int_p, allow_legacy=args.allow_legacy)
    out = {'pass': len(errs) == 0, 'errors': errs, 'body_sha256': sha256_lf(body_p)}
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print('PASS' if out['pass'] else f'FAIL ({len(errs)}): ' + ' | '.join(errs))
    sys.exit(0 if out['pass'] else 1)


if __name__ == '__main__':
    main()
