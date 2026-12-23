# -*- coding: utf-8 -*-
"""check_macro_sanity_audit.py: 계량소설론(Gemini) v69 Pass A/C 거시 인과·시야(V5_2)·전제 필연성·줄거리 불가침 무결성 감사 검증기 (P0/P1/P2 + 3라운드 하드캡)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

REQUIRED_AXES_V64 = (
    'timeline_and_season_physics',
    'epistemic_ledger_and_premise_necessity',
    'speaker_verb_and_action_role',
    'spatial_pov_and_prop_trajectory',
    'non_formulaic_pacing_and_ending',
)

LEGACY_V63_AXES = (
    'timeline_and_season_physics',
    'epistemic_ledger_and_causality',
    'speaker_verb_and_action_role',
    'spatial_and_prop_trajectory',
    'non_formulaic_pacing_and_ending',
)

ALLOWED_SCOPES = ('full', 'diff_regression')
MAX_AUDIT_ROUNDS = 3


def sha256_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def re_hex64(val: str) -> bool:
    return isinstance(val, str) and len(val) == 64 and all(c in '0123456789abcdef' for c in val.lower())


def validate_macro_sanity_audit(
    audit: dict,
    body_path: Path | None = None,
    intent_path: Path | None = None,
    allow_legacy: bool = False,
) -> list[str]:
    errs: list[str] = []
    if not isinstance(audit, dict):
        return ['JSON 최상위 객체가 dict가 아님']

    if audit.get('auditor_mode') != 'independent_macro_sanity_auditor':
        errs.append(f"auditor_mode는 'independent_macro_sanity_auditor'여야 함 ({audit.get('auditor_mode')!r})")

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
    is_legacy = allow_legacy and isinstance(axes, dict) and ('epistemic_ledger_and_causality' in axes)
    req_axes = LEGACY_V63_AXES if is_legacy else REQUIRED_AXES_V64

    if not is_legacy:
        scope = str(audit.get('audit_scope', '')).strip()
        if scope not in ALLOWED_SCOPES:
            errs.append(f'v66 audit_scope는 {ALLOWED_SCOPES} 중 하나여야 함 ({scope!r})')
        r_idx = audit.get('round_index')
        if not isinstance(r_idx, int) or not (1 <= r_idx <= MAX_AUDIT_ROUNDS):
            errs.append(f'v66 round_index는 1~{MAX_AUDIT_ROUNDS} 정수여야 함 ({r_idx!r})')

    if not isinstance(axes, dict):
        errs.append('axes 객체 누락')
    else:
        for ax_name in req_axes:
            ax = axes.get(ax_name)
            if not isinstance(ax, dict):
                errs.append(f'필수 거시 무결성 축 누락: {ax_name}')
                continue
            st = str(ax.get('status', '')).strip().upper()
            note = str(ax.get('evidence_note', '')).strip()
            if st != 'PASS':
                errs.append(f'{ax_name} status={st!r} != PASS')
            if len(note) < 30:
                errs.append(f'{ax_name}.evidence_note 너무 짧음 ({len(note)}자 < 30자 — 구체 검증 근거 명시 필요)')

    verdict = str(audit.get('verdict', '')).strip().upper()
    if verdict != 'PASS':
        errs.append(f'verdict={verdict!r} != PASS')

    if is_legacy:
        contradictions = audit.get('critical_contradictions')
        if not isinstance(contradictions, list) or len(contradictions) > 0:
            errs.append('레거시 critical_contradictions 잔존')
    else:
        p0 = audit.get('p0_blockers')
        if not isinstance(p0, list):
            errs.append('v66 p0_blockers는 배열이어야 함 (통과 시 빈 배열 [])')
        elif len(p0) > 0:
            errs.append(f'거시·시야·전제 치명 결함(p0_blockers) {len(p0)}건 잔존')
        for opt_k in ('p1_majors', 'p2_notes'):
            if opt_k in audit and not isinstance(audit[opt_k], list):
                errs.append(f'{opt_k}는 배열이어야 함')

    return errs


def run_self_test() -> int:
    valid_v64 = {
        'auditor_mode': 'independent_macro_sanity_auditor',
        'version': 'v69',
        'audit_scope': 'full',
        'round_index': 1,
        'body_sha256': 'a' * 64,
        'intent_sha256': 'b' * 64,
        'verdict': 'PASS',
        'axes': {
            k: {'status': 'PASS', 'evidence_note': '전 구간 연대기·인지 원장·전제 필연성·공간 및 시야 궤적을 구체 대조해 무결성을 확인함.'}
            for k in REQUIRED_AXES_V64
        },
        'p0_blockers': [],
        'p1_majors': [],
        'p2_notes': ['사소한 참고 메모'],
    }
    assert validate_macro_sanity_audit(valid_v64) == [], validate_macro_sanity_audit(valid_v64)

    valid_diff = dict(valid_v64, audit_scope='diff_regression', round_index=2)
    assert validate_macro_sanity_audit(valid_diff) == []

    bad_p0 = dict(valid_v64, p0_blockers=['2주차 결근과 3주차 지난주 지칭 충돌'])
    errs = validate_macro_sanity_audit(bad_p0)
    assert len(errs) == 1 and 'p0_blockers' in errs[0], errs

    print('MACRO_AUDIT_V69_GEMINI_SELF_TEST_OK')
    return 0


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

    ap = argparse.ArgumentParser(description='계량소설론(Gemini) v69 Pass A/C 거시·시야·전제·줄거리 불가침 무결성 감사 검증기')
    ap.add_argument('audit_json', nargs='?', help='macro_sanity_audit.json 경로')
    ap.add_argument('--body', default='', help='검증 대상 본문.txt 경로')
    ap.add_argument('--intent', default='', help='00_의도명세.json 경로 (선택)')
    ap.add_argument('--allow-legacy', action='store_true', help='구 v63 스키마 허용')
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

    if not au_p.is_file() or not body_p.is_file():
        msg = f'파일 누락: audit={au_p.is_file()}, body={body_p.is_file()}'
        print(json.dumps({'pass': False, 'errors': [msg]}, ensure_ascii=False) if args.json else f'FAIL: {msg}')
        sys.exit(1)

    audit = json.loads(au_p.read_text(encoding='utf-8-sig'))
    errs = validate_macro_sanity_audit(
        audit,
        body_p,
        int_p,
        allow_legacy=args.allow_legacy,
    )
    ok = len(errs) == 0
    if args.json:
        print(json.dumps({'pass': ok, 'errors': errs, 'body_sha256': sha256_lf(body_p)}, ensure_ascii=False, indent=2))
    else:
        print('PASS' if ok else f'FAIL ({len(errs)}): ' + ' | '.join(errs))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
