# -*- coding: utf-8 -*-
"""check_complexity_budget.py: v69 분량-복잡도 예산(122편 로그·거듭제곱 스케일링) · 입력모드(SEED_OPEN/PLOT_GIVEN) · 3대 궤적(E1~E3) · 전제 필연성 · 인지 시차 · 비차단 구조 거울(resolution_info) 진단기."""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys

sys.dont_write_bytecode = True

DEFAULT_SHORT_STORY_L = 17500
DEFAULT_SHORT_STORY_RANGE = [16500, 18500]
ALLOWED_SHORT_STORY_RANGE = [14000, 22000]

REL_DOMAINS = {
    'D1_KIN': '혈연·친족 (110편 다원층화 기저율 23.6%)',
    'D2_ROMANCE': '연인·부부·구연·친밀 (비혈연 peer 43.6% 중 친밀·연애 축)',
    'D3_PEER_YOUTH': '친구·동창·동료·또래 (비혈연 peer 43.6% 중 우정·동료 축)',
    'D4_WORK_MENTOR': '직장·업무·사제·제도 (110편 다원층화 기저율 26.4%)',
    'D5_NEIGHBOR_STRANGER': '이웃·타인·단독 (110편 다원층화 기저율 6.3%: 타인 4.5% + 단독 1.8%)',
}

SPATIAL_ARCHETYPES = {
    'M1_ambulatory': '보행·이동 순회형 (110편 3.6%, true_frag 중앙 7.0/10k, 단편 공간 이동 밀착 시)',
    'M2_multiday_orbit': '다일 생활 궤도형 (110편 31.8%, true_frag 중앙 10.1/10k, 수일~수주 생략 도약)',
    'M3_multistratum_weave': '다시층 교차 직조형 (110편 63.6%, true_frag 중앙 9.9/10k, 회상 복귀 시 75% 즉시 시공간 이동)',
    'M4_highstakes_chamber': '고압 밀실 대치형 (110편 0.9%, 단일 공간 장기 체류는 명확한 퇴로 봉쇄·시한·심리 압박 트리거 필수)',
}

PHASE_MODES = (
    'M1_HOOK_SETUP',
    'M2_PROBE_TRACK',
    'M3_FRICTION_ESCALATION',
    'M4_MEMORY_RESONANCE',
    'M5_CLIMAX_TURN',
    'M6_AFTERMATH_IMAGE',
)

CLIMAX_MODES = {
    'C_ACT': '물리·역할 치환형 (말보다 신체·행위·공간 규칙 전환으로 결착)',
    'C_SHOCK': '단서·목격 인식전복형 (숨은 사실 목격/역전으로 의미 붕괴)',
    'C_RES': '모티프·실존 폭발형 (반복 모티프·감각·세계관이 한순간 폭발·회수)',
    'C_CRISIS': '실시간 현장 위기 결단형 (눈앞의 위급 선택·행동으로 돌파)',
    'C_STRIKE': '응축 발화 타격형 (장부 낭독이 아닌 짧은 결정적 일격으로 국면 절단)',
}

INPUT_MODES = {
    'SEED_OPEN': '소재·아이디어·전제 입력 (결말·전개 개방, 2~3안 비교 및 1차 발상 넘기 적용)',
    'ANCHOR_PARTIAL': '부분 앵커 지정 입력 (특정 장면·전환점·결말 이미지만 지정 — 지정 앵커 불가침 + 빈 구간 SEED_OPEN 창발 설계)',
    'PLOT_GIVEN': '줄거리·사실관계 지정 입력 (줄거리 불가침: 무단 반전·B-플롯 추가 금지, 5부품 해체·비등간격 호흡 + 반예증 장면 구현)',
    'PLOT_PARTIAL': '부분 줄거리 입력 (지정 뼈대 보존, 미지정 구간만 SEED_OPEN 운용)',
}

TRAJECTORY_ENGINES = {
    'E1_DECISION_FLIP': '결단·전복형 (양립불가능 압박과 비가역 선택·구조적 증명으로 1차 예측 전복)',
    'E2_CONTINGENT_DRIFT': '우발·마찰 표류형 (초반 결말 단서 없이 타자·환경 엇박자와 우발 사건이 누적 굴절; cumulative_drift_arc 허용)',
    'E3_HORIZON_SHIFT': '인식·지평 이동형 (낯선 타자·세계 통과로 초반 질문 자체가 무화되거나 좌표축 이동; horizon_shift_axis 허용)',
}

GENRE_BUCKETS = {
    'realist_contemporary': '현실·인물 문예·드라마 (110편 중 66편)',
    'workplace_tech_social': '직업·기술·제도·사회극 (110편 중 20편)',
    'SF_fantasy_rule': 'SF·환상·특수규칙 세계 (110편 중 16편)',
    'mystery_thriller_pursuit': '미스터리·추적·스릴러 (110편 중 4편 + 지침40 epistemic)',
    'comic_satire_ensemble': '풍자·희극·앙상블 소동극 (대사·티키타카 활력 허용)',
    'historical_period': '역사·시대극 (시대 화계·대담 허용)',
}

ENGINE_AXES = {
    'engine_relationship': '친밀·돌봄·권한의 관계 변화 (단발 생활 디테일 우세)',
    'engine_loss_memory': '상실·부채 이후의 기억과 해석 (후반 신규 디테일·건조한 내면 우세)',
    'engine_epistemic': '앎·추정·진실 설명의 갱신 (단서·복선 재등장 비중 ~2배 상향)',
    'engine_professional': '전문 노동·제도·공적 표현의 작동 (빠른 장면 전환·건조한 실무 호흡)',
}

_HERE_DIR = pathlib.Path(__file__).resolve().parent
_CORPUS_STATS_PATH = _HERE_DIR.parent / '03_다원층화코퍼스_전수통계_및_대조기준.json'
_DETAIL_AXES_PATH = _HERE_DIR.parents[1] / '01_지침40_원본계승' / '통계' / '접속과디테일' / '08_디테일_장르축별관찰범위.json'
_ROLE_LENGTH_PATH = _HERE_DIR.parents[1] / '01_지침40_원본계승' / '통계' / '접속과디테일' / '01_인간12편_문단역할과장르별_길이접속분포.json'
_CACHED_CORPUS_BY_GENRE: dict | None = None
_CACHED_CORPUS_ROOT: dict | None = None
_CACHED_DETAIL_AXES: dict | None = None
_CACHED_ROLE_RHYTHM: dict | None = None


def _load_stratified_tables() -> tuple[dict, dict, dict, dict]:
    global _CACHED_CORPUS_BY_GENRE, _CACHED_CORPUS_ROOT, _CACHED_DETAIL_AXES, _CACHED_ROLE_RHYTHM
    if _CACHED_CORPUS_BY_GENRE is None or _CACHED_CORPUS_ROOT is None:
        try:
            raw = json.loads(_CORPUS_STATS_PATH.read_text(encoding='utf-8'))
            _CACHED_CORPUS_ROOT = raw
            _CACHED_CORPUS_BY_GENRE = raw.get('by_genre_human_short', {})
        except Exception:
            _CACHED_CORPUS_ROOT = {}
            _CACHED_CORPUS_BY_GENRE = {}
    if _CACHED_DETAIL_AXES is None:
        try:
            raw_d = json.loads(_DETAIL_AXES_PATH.read_text(encoding='utf-8'))
            _CACHED_DETAIL_AXES = raw_d.get('groups', {})
        except Exception:
            _CACHED_DETAIL_AXES = {}
    if _CACHED_ROLE_RHYTHM is None:
        try:
            raw_r = json.loads(_ROLE_LENGTH_PATH.read_text(encoding='utf-8'))
            hs12 = raw_r.get('human_strict12', {})
            role_map = {}
            for rk in ('SP', 'ACT', 'DES', 'REF', 'SUM', 'EMB'):
                wd = (hs12.get(rk) or {}).get('work_distribution', {})
                if wd:
                    role_map[rk] = {
                        'median_chars': round(float(wd.get('mean_length', {}).get('median', 34.0)), 1),
                        'over50_pct': round(float(wd.get('over50_fraction', {}).get('median', 0.18)) * 100.0, 1),
                        'links_per100s': round(float(wd.get('links_per100_sentence', {}).get('median', 9.0)), 1),
                    }
            _CACHED_ROLE_RHYTHM = role_map
        except Exception:
            _CACHED_ROLE_RHYTHM = {}
    return _CACHED_CORPUS_BY_GENRE, _CACHED_DETAIL_AXES, (_CACHED_CORPUS_ROOT or {}), (_CACHED_ROLE_RHYTHM or {})


def _infer_genre_from_text(txt: str) -> list[str]:
    found: list[str] = []
    if re.search(r'(?:미스터리|추리|추적|스릴러|수사|단서|범인|밀실|의문|진실\s*추적)', txt):
        found.append('mystery_thriller_pursuit')
    if re.search(r'(?:블랙코미디|코미디|희극|풍자|소동|촌극|유머|해학|핑퐁)', txt):
        found.append('comic_satire_ensemble')
    if re.search(r'(?:SF|환상|판타지|기묘|초현실|외계|안드로이드|타임|시뮬레이션)', txt, re.I):
        found.append('SF_fantasy_rule')
    if re.search(r'(?:역사|시대극|조선|유배|관아|고전|개화기|일제강점)', txt):
        found.append('historical_period')
    if re.search(r'(?:직장|실무|제도|행정|법정|입찰|감사|기자|의사|연구소|공판|노조)', txt):
        found.append('workplace_tech_social')
    if re.search(r'(?:윤리|회한|애도|드라마|여운|비극|상실|가족|부부|화해|기억|인생)', txt):
        found.append('realist_contemporary')
    return found


def resolve_genre_profile(d: dict | None) -> dict:
    """사용자 지정 장르(단일/복수) 및 국면별 장르 전이(예: 초반 미스터리 -> 후반 드라마)를 통합 해석하고,
    잠자고 있던 03_다원층화코퍼스_전수통계_및_대조기준.json 및 08_디테일_장르축별관찰범위.json의 실측 기준선을 반환한다.
    """
    by_genre, detail_axes, corpus_root, role_rhythm = _load_stratified_tables()
    d = d or {}

    raw_gb = d.get('genre_buckets') or d.get('genre_bucket')
    explicit_genres: list[str] = []
    if isinstance(raw_gb, str) and raw_gb.strip() in GENRE_BUCKETS:
        explicit_genres.append(raw_gb.strip())
    elif isinstance(raw_gb, list):
        for g in raw_gb:
            gs = str(g).strip()
            if gs in GENRE_BUCKETS and gs not in explicit_genres:
                explicit_genres.append(gs)

    genre_source = 'user_or_seed_specified' if explicit_genres else 'auto_inferred'

    # Inspect phase_trajectory to detect phase-wise genre transitions (e.g. M1~M2 mystery -> M5~M6 realist drama)
    traj = d.get('phase_trajectory') if isinstance(d.get('phase_trajectory'), list) else []
    phase_genres: list[str] = []
    for ph in traj:
        if not isinstance(ph, dict):
            continue
        pg = str(ph.get('genre_bucket', '')).strip()
        if pg in GENRE_BUCKETS:
            phase_genres.append(pg)
        else:
            inferred_ph = _infer_genre_from_text(str(ph.get('genre_tone', '')) + ' ' + str(ph.get('goal', '')))
            if inferred_ph:
                phase_genres.append(inferred_ph[0])

    gt_plan = d.get('genre_transition_plan') if isinstance(d.get('genre_transition_plan'), dict) else {}
    open_g = str(gt_plan.get('opening_mid', '')).strip()
    land_g = str(gt_plan.get('late_landing', '')).strip()
    if open_g not in GENRE_BUCKETS:
        open_g = phase_genres[0] if phase_genres else ''
    if land_g not in GENRE_BUCKETS:
        land_g = phase_genres[-1] if phase_genres else ''

    active_genres = list(explicit_genres)
    if not active_genres:
        blob = ' '.join(
            str(d.get(k, '')) for k in ('story_question', 'present_engine', 'present_stake', 'midpoint_reversal')
        )
        for g in _infer_genre_from_text(blob):
            if g not in active_genres:
                active_genres.append(g)
        for pg in phase_genres:
            if pg not in active_genres:
                active_genres.append(pg)
        if bool(d.get('institutional_domain_prompt')) and 'workplace_tech_social' not in active_genres:
            active_genres.append('workplace_tech_social')
        if not active_genres:
            active_genres.append('realist_contemporary')

    for g in (open_g, land_g):
        if g and g in GENRE_BUCKETS and g not in active_genres:
            active_genres.append(g)
    if not open_g:
        open_g = active_genres[0]
    if not land_g:
        land_g = active_genres[-1]
    has_genre_shift = (open_g != land_g)

    # Engine axes resolution (explicit or inferred from genre + relationship + trajectory)
    raw_ea = d.get('engine_axes') or d.get('engine_axis')
    engine_axes: list[str] = []
    if isinstance(raw_ea, str) and raw_ea.strip() in ENGINE_AXES:
        engine_axes.append(raw_ea.strip())
    elif isinstance(raw_ea, list):
        for ea in raw_ea:
            eas = str(ea).strip()
            if eas in ENGINE_AXES and eas not in engine_axes:
                engine_axes.append(eas)
    if not engine_axes:
        if 'mystery_thriller_pursuit' in active_genres or d.get('research_mode') == 'R_engine':
            engine_axes.append('engine_epistemic')
        if 'workplace_tech_social' in active_genres or d.get('relationship_domain') == 'D4_WORK_MENTOR':
            engine_axes.append('engine_professional')
        if any(ph.get('mode') == 'M4_MEMORY_RESONANCE' for ph in traj if isinstance(ph, dict)):
            engine_axes.append('engine_loss_memory')
        if d.get('relationship_domain') in ('D1_KIN', 'D2_ROMANCE', 'D3_PEER_YOUTH') or 'realist_contemporary' in active_genres:
            if 'engine_relationship' not in engine_axes:
                engine_axes.append('engine_relationship')
        if not engine_axes:
            engine_axes.append('engine_relationship')

    # Empirical baselines per genre bucket (anchored to 03_다원층화코퍼스 JSON + small-sample safe guardrails)
    def _g_band(g: str) -> dict:
        json_key = 'ensemble_comedy_youth' if g == 'comic_satire_ensemble' else g
        gp = (by_genre.get(json_key) or {}).get('percentiles', {})
        if g == 'realist_contemporary':
            di_p25 = round(gp.get('di_char_pct', {}).get('p25', 3.3), 1)
            di_p75 = round(gp.get('di_char_pct', {}).get('p75', 15.6), 1)
            return {'di_band': [max(4.0, di_p25), min(18.0, di_p75 + 1.5)], 'di_warn': 22.5, 'inner_band': [25.0, 48.0], 'nar_mean_band': [35.0, 48.0], 'clim_q_warn': 22.0, 'thought_band': [7.5, 16.0], 'mime_band': [0.4, 2.5], 'mime_warn': 3.0, 'th_mime_min': 2.2}
        if g == 'workplace_tech_social':
            di_p25 = round(gp.get('di_char_pct', {}).get('p25', 8.2), 1)
            di_p75 = round(gp.get('di_char_pct', {}).get('p75', 20.0), 1)
            return {'di_band': [di_p25, di_p75], 'di_warn': 25.5, 'inner_band': [20.0, 36.0], 'nar_mean_band': [31.0, 46.0], 'clim_q_warn': 22.0, 'thought_band': [6.0, 14.0], 'mime_band': [0.6, 3.0], 'mime_warn': 3.6, 'th_mime_min': 2.2}
        if g == 'SF_fantasy_rule':
            di_p75 = round(gp.get('di_char_pct', {}).get('p75', 17.7), 1)
            return {'di_band': [3.0, max(18.0, di_p75)], 'di_warn': 26.5, 'inner_band': [26.0, 52.0], 'nar_mean_band': [34.0, 56.0], 'clim_q_warn': 22.0, 'thought_band': [7.0, 16.0], 'mime_band': [0.3, 2.2], 'mime_warn': 3.0, 'th_mime_min': 2.2}
        if g == 'mystery_thriller_pursuit':
            return {'di_band': [6.0, 16.0], 'di_warn': 22.0, 'inner_band': [26.0, 48.0], 'nar_mean_band': [33.0, 46.0], 'clim_q_warn': 18.0, 'thought_band': [8.0, 17.0], 'mime_band': [0.4, 2.5], 'mime_warn': 3.4, 'th_mime_min': 2.2}
        if g == 'comic_satire_ensemble':
            # Small-sample safe wide band for comic/satire ensemble (e.g. 61-10 백로 공세권)
            return {'di_band': [12.0, 30.0], 'di_warn': 35.0, 'inner_band': [20.0, 36.0], 'nar_mean_band': [32.0, 47.0], 'clim_q_warn': 28.0, 'thought_band': [5.5, 13.0], 'mime_band': [0.6, 3.2], 'mime_warn': 3.8, 'th_mime_min': 2.0}
        if g == 'historical_period':
            # Historical/period works (e.g. H_LL_007 DI=33.0%, 62-1 소금국의 식경) allow broader dialogue or monologue range
            return {'di_band': [5.0, 31.0], 'di_warn': 35.0, 'inner_band': [22.0, 48.0], 'nar_mean_band': [34.0, 52.0], 'clim_q_warn': 26.0, 'thought_band': [7.0, 16.0], 'mime_band': [0.2, 2.0], 'mime_warn': 3.0, 'th_mime_min': 2.2}
        return {'di_band': [5.0, 20.0], 'di_warn': 25.0, 'inner_band': [22.0, 45.0], 'nar_mean_band': [34.0, 48.0], 'clim_q_warn': 24.0, 'thought_band': [7.0, 15.0], 'mime_band': [0.4, 2.5], 'mime_warn': 3.0, 'th_mime_min': 2.2}

    per_g = [_g_band(g) for g in active_genres]
    open_b = _g_band(open_g)
    land_b = _g_band(land_g)
    balanced_inner_low = round((open_b['inner_band'][0] + land_b['inner_band'][0]) / 2.0, 1)
    balanced_thought_low = round((open_b['thought_band'][0] + land_b['thought_band'][0]) / 2.0, 1)

    # Detail & foreshadowing dynamics from 08_디테일_장르축별관찰범위.json + 07_디테일전수 + 03_다원층화코퍼스.json
    epistemic_active = ('engine_epistemic' in engine_axes) or (open_g == 'mystery_thriller_pursuit')
    ax_key = 'engine_epistemic' if epistemic_active else (engine_axes[0] if engine_axes else 'engine_relationship')
    ax_metrics = (detail_axes.get(ax_key) or {}).get('metrics', {})
    j40_single_med = round(float(ax_metrics.get('single_fraction', {}).get('median', 0.76 if epistemic_active else 0.885)) * 100.0, 1)
    j40_recur_med = round(100.0 - j40_single_med, 1)
    j40_gap_med_pct = round(float(ax_metrics.get('mean_normalized_gap', {}).get('median', 0.207 if epistemic_active else 0.236)) * 100.0, 1)
    j40_late_new_pct = round(float(ax_metrics.get('late_first_family_fraction', {}).get('median', 0.179)) * 100.0, 1)
    j40_fam_per10k = round(float(ax_metrics.get('family_per10k', {}).get('median', 62.5)), 1)

    # Pull dormant genre-specific prose/spacetime/dialogue medians from 03_다원층화코퍼스.json
    h_short_p = corpus_root.get('human_short_percentiles', {})
    def _gp_med(g_name: str, m_key: str, fallback: float) -> float:
        jk = 'ensemble_comedy_youth' if g_name == 'comic_satire_ensemble' else g_name
        gp_d = ((by_genre.get(jk) or {}).get('percentiles') or {}).get(m_key)
        if isinstance(gp_d, dict) and gp_d.get('p50') is not None:
            return round(float(gp_d['p50']), 2)
        hp_d = h_short_p.get(m_key)
        if isinstance(hp_d, dict) and hp_d.get('p50') is not None:
            return round(float(hp_d['p50']), 2)
        return fallback

    primary_g = active_genres[0]
    g_over50_med = _gp_med(primary_g, 'over50_pct', 16.3)
    g_struct_m_med = _gp_med(primary_g, 'struct_M_pct', 16.6)
    g_links_100s_med = _gp_med(primary_g, 'links_per100_sentence', 8.5)
    g_fdi_med = _gp_med(primary_g, 'fdi_char_pct', 3.0)
    g_ids_med = _gp_med(primary_g, 'ids_n', 8.0)
    g_silence_med = _gp_med(primary_g, 'silence_turn_pct', 6.5)
    g_frag_10k_med = _gp_med(primary_g, 'true_frag_per_10k', 9.9)
    g_ig_dead_med = _gp_med(primary_g, 'ig_dead_zone_pct', 4.8)

    return {
        'genre_source': genre_source,
        'active_genres': active_genres,
        'opening_genre': open_g,
        'landing_genre': land_g,
        'has_genre_shift': has_genre_shift,
        'engine_axes': engine_axes,
        'recommended_envelopes': {
            'di_char_pct_target_band': [min(x['di_band'][0] for x in per_g), max(x['di_band'][1] for x in per_g)],
            'di_char_pct_warn_upper': max(x['di_warn'] for x in per_g),
            'dialogue_prose_embedding_guide': {
                'emb_dialogue_para_target_pct': [25.0, 70.0],
                'human_post_quote_embed_median_pct': 38.9,
                'human_pretag_period_median_pct': 0.0,
                'human_pretag_period_p90_pct': 14.1,
                'fdi_free_indirect_median_pct': g_fdi_med,
                'ids_indirect_dissolve_median_n': g_ids_med,
                'silence_turn_median_pct': g_silence_med,
                'note': '모든 따옴표를 단독 줄로 떼어 희곡 대본화하지 않되, [행동 마침표.] “대사.” 선행 무대지문 공식(pretag_dial_pct, 기성 중앙 0%·P90 14%)을 기계적으로 찍어 내지 말고 단독 대사(~55%)와 “대사.” 뒤따르는 반응·생각·정황 결합(post-quote 중앙 38.9%)을 중심으로 자연스럽게 섞을 것. 대사 압축 시 C3/C5 생활·정서 대화를 죽이지 말고 정보 브리핑(C2/C4)만 덜어내며 절정 직접 대사를 명사절 중계(~라는 말이 이어졌다)로 바꾸지 말 것. 서술 마침표 자문(~을까./~던가./~는가., 기성 84.4%)은 정상 한국어 FDI로 허용',
            },
            'interior_para_pct_target_band': [balanced_inner_low, max(x['inner_band'][1] for x in per_g)],
            'thought_sent_pct_target_band': [balanced_thought_low, max(x['thought_band'][1] for x in per_g)],
            'body_mime_sent_pct_natural_band': [min(x['mime_band'][0] for x in per_g), max(x['mime_band'][1] for x in per_g)],
            'body_mime_sent_pct_warn_upper': max(x['mime_warn'] for x in per_g),
            'thought_to_mime_min_ratio': min(x['th_mime_min'] for x in per_g),
            'interior_architecture_guide': {
                'human89_load_bearing_pct': 93.3,
                'human89_deliberate_external_pct': 6.7,
                'human12_ref_non_action_direct_pct': 99.08,
                'human12_ref_action_direct_pct': 0.92,
                'human89_medians': {
                    'inner_para_pct_p50': 45.5,
                    'q3_inner_pct_p50': 42.6,
                    'non_sync_memory_per10k_p50': 15.01,
                    'unsaid_self_corr_per10k_p50': 5.53,
                    'counterfactual_per10k_p50': 4.22,
                },
                'stage_division_note': (
                    '1단계 inner_architecture에서는 01_국면전이 §4의 10+1 3층위 메뉴(①~④ 프리즘 × ⑤~⑨ 굴절 통로 × ⑩ 비세탁 잔여)를 직접 조합(inner_10plus1_layers)해 '
                    '소재 맞춤 3대 독립 내면 앵커 중 1축(① cross_domain_life_axis: 주인공 방어 프리즘과 내적 필연성이 있는 고유 현재 관계 [기성 19%; 기계적 Q1→Q3 원격 문자→Q5 미결 철로 및 무요청 연인 전세·이사·가계약 클론 금지] | '
                    '② mediated_or_somatic_axis: 문서/매체/작업 공정 역류·신체 감각 전도·가상 청자 [기성 40%+] | '
                    '③ temporal_or_negative_axis: 잠복 기표 지연 발화·시간 탈동조화·사유 유예/미결정 [기성 35%+]) + 불투명 방어·굴절 프리즘(refraction_prism) 1줄(또는 DELIBERATE_EXTERNAL 낙차 1줄)을 잠근다. '
                    'engine_epistemic의 현재 인간관계 마찰선은 본사건 내부 인물과의 체면·부채 마찰로도 충분하며, '
                    '2단계 초고에서는 평시(M2~M4) 혼합 내면 호흡을 보호하되 절정(M5) 진상 발화 직후 사후 도덕 반성문은 침묵·행동으로 덜어내고 가설 출석 체크 선언문·결단 직전 손익계산표·파편 과거 콜라주(<=2회)를 금한다.'
                ),
            },
            'nar_mean_chars_target_band': [min(x['nar_mean_band'][0] for x in per_g), max(x['nar_mean_band'][1] for x in per_g)],
            'genre_syntax_and_pacing_medians': {
                'over50_long_sent_pct_median': g_over50_med,
                'multi_clause_M_pct_median': g_struct_m_med,
                'connective_links_per100s_median': g_links_100s_med,
                'true_frag_per_10k_median': g_frag_10k_med,
                'ig_dead_zone_pct_human_median': g_ig_dead_med,
                'quintile_arch_guide': 'Q1~Q2 도입·탐색 -> Q3~Q4(50~80%) 선택 직전 내면·장면 밀도 정점 -> Q5(마지막 20%) 사족 수습 없는 간결 착지(정서 온도·결말 형식은 다양성 개방)',
            },
            'paragraph_role_rhythm_medians': role_rhythm or {
                'SP': {'median_chars': 17.1, 'over50_pct': 3.0, 'links_per100s': 7.2},
                'ACT': {'median_chars': 34.0, 'over50_pct': 14.0, 'links_per100s': 5.6},
                'DES': {'median_chars': 37.3, 'over50_pct': 20.0, 'links_per100s': 4.8},
                'REF': {'median_chars': 39.0, 'over50_pct': 23.0, 'links_per100s': 13.8},
                'SUM': {'median_chars': 44.0, 'over50_pct': 34.0, 'links_per100s': 10.7},
            },
            'climax_quote_pct_landing_warn_upper': land_b['clim_q_warn'],
            'detail_j40_deep_single_vs_foreshadow_pct': {
                'single_use_median_pct': j40_single_med,
                'recurring_foreshadow_median_pct': j40_recur_med,
                'foreshadow_mean_gap_pct': j40_gap_med_pct,
                'foreshadow_function_shift_pct': 48.3,
                'foreshadow_typology_mix_human12_pct': {
                    'plot_direct_causal_or_info': 55.6,
                    'non_plot_relational_parallel_residue': 44.4,
                    'separated_repeat_pct': 60.8,
                },
                'foreshadow_distance_bands': ['short(<12%)', 'mid(12~35%)', 'long(>=35%)'],
                'late_q5_new_detail_median_pct': j40_late_new_pct,
                'detail_family_per10k_median': j40_fam_per10k,
                'basis_axis': ax_key,
                'guidance': (
                    f'추리·인식 전환 축 활성: 복선·단서 재등장 계열 비중(~{j40_recur_med}%)을 촘촘히 심되 줄거리 직결 단서(~55%)와 비줄거리 관계·병행·일화/여운 복선(~45%)을 섞어 단(<12%)·중(12~35%)·장(>=35%) 다층 거리(평균 ~{j40_gap_med_pct}%)로 잠복·전환하고, 후반 20%에도 신규 현장 디테일(~{j40_late_new_pct}%) 유입'
                    if epistemic_active else
                    f'관계·기억·생활 축 활성: 단발 생활 디테일(~{j40_single_med}%) 자율성을 넓히고, 재등장 복선(~{j40_recur_med}%)은 줄거리 직결(~55%) 외에 비줄거리 관계·병행·버릇/일화 여운(~45%)을 단·중·장 다층 거리로 혼재(기계적 수미상관·추상학술어 반복 배제), 후반 20%에도 신규 현장 디테일(~{j40_late_new_pct}%) 유입'
                ),
            },
            'phase_shift_guidance': (
                f"초중반({open_g})에서 후반 착지({land_g})로 장르 전이: 도입·중반은 {open_g}의 단서·텐션을 살리고, 절정·결말(75~100%) 대사량과 여운은 착지 장르({land_g}) 기준(절정대사 WARN>={land_b['clim_q_warn']}%)으로 수렴"
                if has_genre_shift else
                f"단일/중첩 장르({', '.join(active_genres)}) 통합 포락선 적용 (하드 FAIL 없음, 과밀 시 WARN 참고 거울)"
            ),
        },
    }

FORM_DEFAULTS = {
    '엽편': (5000, [4000, 6500]),
    '초단편': (8000, [6500, 10000]),
    '단편': (17500, [16500, 18500]),
    '경장편': (45000, [35000, 55000]),
    '중편': (45000, [30000, 65000]),
    '장편': (120000, [70000, 150000]),
    '대장편': (180000, [150000, 260000]),
}

REACTION_CHORE_ONLY_RE = re.compile(
    r'(?:어금니를\s*물|입술을?\s*(?:깨물|다물)|눈치를\s*보|소외감|민망|어색|거북|계면쩍|'
    r'물\s*빼기|상자\s*옮기|짐\s*나르|테이프\s*뜯|식사\s*주문|설거지|청소|바라보며)'
)
STATE_CHANGE_VERB_RE = re.compile(
    r'(?:발견|폭로|드러|전복|뒤집|거절|선택|결단|치환|위협|요구|탈출|계약|해지|인정|부정|'
    r'교체|차단|침입|발각|고백|파기|넘기|빼돌|훔|숨|밝히|무너|깨지|합의|출현|사라)'
)
MACRO_ID_PREFIX_RE = re.compile(r'^\s*(M\d+)(?![0-9A-Za-z])', re.I)
EDGE_SPLIT_RE = re.compile(r'\s*(?:->|→)\s*')
TURN_INITIATION_PRED_RE = re.compile(
    r'(?:(?:하기로|나서기로|파헤치기로|발송하기로|조회[^\n]{0,12})\s*(?:결심|결단)한다|'
    r'(?:시작|착수)한다|'
    r'(?:전원|코드)[^\n]{0,16}뽑아\s*버린다)\s*\.?$'
)
TURN_STRONG_SHIFT_RE = re.compile(
    r'(?:전복|뒤집|붕괴|폭로|역추적|역전|도발|꺾어|누설|노출|틈을\s*열|압박을?\s*거절|'
    r'지시를?\s*거슬|포기서에|도장을\s*찍|파기|배신|방관자로\s*남지\s*못|치환|차단)'
)


def compute_d0_core_max_cap(target_L: int) -> int:
    """122편 실측 거듭제곱 증가 레짐(rho=+0.412): 단편(<=25k)은 14 고정, 중·장편은 비선형 확장."""
    if target_L <= 25000:
        return 14
    return max(14, math.ceil(14.0 * ((target_L / 17500.0) ** 0.70)))


def compute_backstory_cap(target_L: int) -> int:
    if target_L < 12000:
        return 1
    if target_L <= 25000:
        return 2
    if target_L <= 65000:
        return 4
    if target_L <= 150000:
        return 7
    return 10


def compute_physical_hub_bounds(target_L: int) -> tuple[int, int]:
    if target_L <= 25000:
        return (1, 3)
    if target_L <= 65000:
        return (1, 6)
    return (2, 10)


def analyze_resolution_info(d: dict, req_e_causal_min: int, target_L: int = DEFAULT_SHORT_STORY_L) -> dict:
    """v66~v68 비차단(non-blocking) 중립 참고 계기판: 죽어 있던 3개 필드 + v68 입력모드·궤적·장식 회상 점검만 중립 사실로 표시한다.
    절대 triage(MATCH/UNDER/OVER)나 Pi_load 가중치를 변경하지 않으며, notes 0건이 목표가 아니다.
    """
    notes: list[str] = []
    ver_str = str(d.get('version', '')).strip()
    in_mode = str(d.get('input_mode', 'SEED_OPEN')).strip() or 'SEED_OPEN'
    traj_eng = str(d.get('trajectory_engine', 'E1_DECISION_FLIP')).strip() or 'E1_DECISION_FLIP'

    # 1) orthogonal_axes -> macro_coupling.independence_test 1줄 반증 (의도적 단일 축 집중형 선언도 정상 기재로 인정)
    mc = d.get('macro_coupling') if isinstance(d.get('macro_coupling'), dict) else {}
    indep = str(mc.get('independence_test', '')).strip()
    has_indep = len(indep) >= 12
    is_intentional_single = bool(re.search(r'(?:의도적\s*단일\s*축|단일\s*축\s*집중)', indep))
    if ver_str.startswith(('v66', 'v67', 'v68', 'v69')) and not has_indep and in_mode != 'PLOT_GIVEN':
        notes.append(
            "[참고] macro_coupling.independence_test 미기재 "
            "(2축 비자동해소 이유 또는 '의도적 단일 축 집중형: 사유' 1줄 권장; 비차단)"
        )

    # 1b) v68 decorative vignette analepsis check (short story 2nd backstory thread without causal link)
    cog = d.get('cognitive_load') if isinstance(d.get('cognitive_load'), dict) else {}
    back_n = cog.get('independent_backstory_threads')
    sec_link = str(cog.get('secondary_backstory_causal_link', '')).strip()
    if ver_str.startswith(('v68', 'v69')) and target_L <= 25000 and isinstance(back_n, int) and back_n == 2 and len(sec_link) < 10:
        notes.append(
            "[참고] 단편 제2 과거 스레드(independent_backstory_threads=2)의 후반 허브·선택 인과 연결(secondary_backstory_causal_link) 미기재 — "
            "5~6줄 장식용 토막 회상이라면 삭제해 1개로 집중 권장 (비차단)"
        )
    if in_mode == 'PLOT_GIVEN':
        notes.append(
            "[참고] PLOT_GIVEN(줄거리 지정 모드): 요약문 1:1 등간격 배급을 금하고 5부품 해체(핵심 대면 60%+ 집중 · 회상 미진입 가짜 예고문 금지 · 과거 과오-현재 타자 자기투영 직설 해설 0~1회 봉쇄 · 프롬프트 비유 구어 해체)로 밀도 확보"
        )
    elif in_mode in ('ANCHOR_PARTIAL', 'PLOT_PARTIAL'):
        notes.append(
            f"[참고] {in_mode}(부분 앵커/줄거리 모드): 지정 앵커는 불가침으로 보존하되, 결말 함의를 1~4부 반복 찬반 토론 안건으로 만들지 말고 직교 생활·관계 서브쟁점 2~3개와 비가역 결단의 감정적 방아쇠 사건 1개로 서사를 구동하세요"
        )
    if (d.get('title') or d.get('title_working')) and not d.get('user_specified_title'):
        notes.append(
            "[참고] 1단계 문학적 가제 사전 작명 지양: 1~4단계에서는 working_label(중립 작업 식별자)만 쓰고 완고·Pass C 봉인 후 5단계 06_제목지침으로 최종 제목을 도출하세요 (비차단)"
        )
    in_arch = d.get('inner_architecture') if isinstance(d.get('inner_architecture'), dict) else {}
    in_arch_mode = str(in_arch.get('mode', '')).strip().upper()
    if ver_str.startswith('v69') and not in_arch_mode:
        notes.append(
            "[참고] inner_architecture 미기재: 단일 화제 실무 중계에 갇혀 3단계 사후 요약 꼬리표를 덧바르지 않도록 "
            "LOAD_BEARING(3대 독립 내면 앵커 중 소재 맞춤 1축 + refraction_prism 1줄) 또는 DELIBERATE_EXTERNAL(전략적 외면화 낙차 1줄) 토양 기재 권장 (비차단)"
        )
    elif in_arch_mode == 'LOAD_BEARING':
        _has_any_anchor = any(
            len(str(in_arch.get(_ak, '')).strip()) >= 8
            for _ak in ('cross_domain_life_axis', 'mediated_or_somatic_axis', 'temporal_or_negative_axis')
        )
        if (not _has_any_anchor) or len(str(in_arch.get('refraction_prism', '')).strip()) < 8:
            notes.append(
                "[참고] inner_architecture(LOAD_BEARING): 1단계에서부터 10+1 3층위 조합(inner_10plus1_layers)과 소재 맞춤 독립 내면 앵커 1축(cross_domain_life_axis | mediated_or_somatic_axis | temporal_or_negative_axis 중 택1) 및 "
                "refraction_prism(불투명 방어·굴절 프리즘 1줄)을 함께 적으면 2단계 복합 내면 직조가 안정됩니다 (비차단)"
            )
        _cd_axis_txt = str(in_arch.get('cross_domain_life_axis', '')).strip()
        if _cd_axis_txt:
            _core_premise_txt = ' '.join([
                str(d.get('story_question', '')),
                str(d.get('present_engine', '')),
                ' '.join(str(x) for x in (d.get('premise_terms') or [])),
            ])
            _housing_core = bool(re.search(r'(?:전세|월세|부동산|임대차?|집주인|재건축|분양|청약|매매|이사)', _core_premise_txt))
            _lease_clone_hits = set(re.findall(r'(?:전세\s*만기|가계약|투룸|원룸|부동산|이삿짐|이사\s*(?:날짜|일)|합가|칫솔)', _cd_axis_txt))
            if (not _housing_core) and len(_lease_clone_hits) >= 2:
                notes.append(
                    f"[참고] 무요청 주거·연인 이사 부축 클론 주의({', '.join(sorted(_lease_clone_hits))}): "
                    "본사건이 주거·부동산 소재가 아닌데 cross_domain_life_axis에 '전세 만기·원룸/투룸·가계약·이사·합가 유예' 상투 부축이 감지되었습니다. "
                    "주인공의 핵심 방어 프리즘(refraction_prism)이 직접 부딪히는 고유 관계(또는 본사건 내부 인물 마찰·경로 2/3)로 재설계 권장 (비차단)"
                )

    # 2) causal_edges -> M1->M3 ID 정규화 DAG 위상 계기판
    m_units = d.get('macro_units') if isinstance(d.get('macro_units'), list) else []
    macro_ids: list[str] = []
    macro_index: dict[str, int] = {}
    for idx, item in enumerate(m_units):
        m = MACRO_ID_PREFIX_RE.match(str(item))
        mid = m.group(1).upper() if m else f'M{idx + 1}'
        if mid not in macro_index:
            macro_index[mid] = idx + 1
            macro_ids.append(mid)

    c_edges = d.get('causal_edges') if isinstance(d.get('causal_edges'), list) else []
    norm_edges: list[tuple[str, str]] = []
    adj_n = 0
    long_n = 0
    in_deg: dict[str, int] = {mid: 0 for mid in macro_ids}
    out_deg: dict[str, int] = {mid: 0 for mid in macro_ids}
    for e in c_edges:
        parts = EDGE_SPLIT_RE.split(str(e).strip())
        if len(parts) != 2:
            continue
        m_u = MACRO_ID_PREFIX_RE.match(parts[0])
        m_v = MACRO_ID_PREFIX_RE.match(parts[1])
        if not (m_u and m_v):
            continue
        u, v = m_u.group(1).upper(), m_v.group(1).upper()
        norm_edges.append((u, v))
        in_deg[v] = in_deg.get(v, 0) + 1
        out_deg[u] = out_deg.get(u, 0) + 1
        u_num = int(u[1:])
        v_num = int(v[1:])
        if v_num == u_num + 1:
            adj_n += 1
        else:
            long_n += 1

    convergent_nodes = sorted([k for k, deg in in_deg.items() if deg >= 2], key=lambda s: int(s[1:]))
    isolated_nodes = sorted([mid for mid in macro_ids if in_deg.get(mid, 0) == 0 and out_deg.get(mid, 0) == 0], key=lambda s: int(s[1:]))

    if len(norm_edges) > 0:
        if long_n == 0 and len(convergent_nodes) == 0:
            topo_kind = '직렬 체인형(장거리·합류 0)'
            notes.append(
                "[참고] causal_edges가 순수 직렬 체인(M1->M2->...) 구조임 (의도된 단선 집중형이면 수정 불요)"
            )
        elif len(convergent_nodes) >= 2 or long_n >= 3:
            topo_kind = '다중 합류망'
        else:
            topo_kind = '약결합 체인형'
        if isolated_nodes:
            notes.append(
                f"[참고] causal_edges에 미연결 국면 노드 있음: {', '.join(isolated_nodes)} (의도된 여백·분위기 장면이면 수정 불요)"
            )
    elif len(c_edges) > 0:
        topo_kind = '미정규화 자유문자열(그래프 미연결)'
        notes.append(
            "[참고] causal_edges가 자유 문자열이라 DAG 위상 미계산 ('M1->M2' ID 형식 사용 시 자동 집계)"
        )
    else:
        topo_kind = '간선 없음'

    # 3) N_turn -> 단순 착수·결심 서술 비중 참고 표시 (Pi_load 가중치 불변!)
    p_turns = d.get('present_irreversible_turns') if isinstance(d.get('present_irreversible_turns'), list) else []
    init_ids: list[str] = []
    for idx, t in enumerate(p_turns):
        tid = str(t.get('id', f'T{idx + 1}')) if isinstance(t, dict) else f'T{idx + 1}'
        desc = str(t.get('desc', t)).strip() if isinstance(t, dict) else str(t).strip()
        is_init = bool(TURN_INITIATION_PRED_RE.search(desc)) and not bool(TURN_STRONG_SHIFT_RE.search(desc))
        if is_init:
            init_ids.append(tid)
    turn_total = len(p_turns)
    init_ratio = round(len(init_ids) / max(1, turn_total), 3) if turn_total > 0 else 0.0
    if turn_total > 0 and (len(init_ids) >= 2 or init_ratio >= 0.5):
        notes.append(
            f"[참고] turns {turn_total}건 중 {len(init_ids)}건({', '.join(init_ids)})이 착수·마무리 결심 서술임 "
            "(Pi_load 불변; 의도된 담백·진행형이면 수정 불요)"
        )

    # 3b) Non-instrumental autonomy check & 1-tic habit anchor check
    nia_val = d.get('non_instrumental_autonomy')
    cag_val = d.get('core_axis_gravity')
    auton_blob = json.dumps(nia_val if nia_val is not None else (cag_val or ''), ensure_ascii=False)
    if re.search(r'(?:도장으로만\s*기능|기능으로만\s*쓰|여운을\s*가로채지\s*않|비중을\s*가로채지\s*않|장치로만\s*기능|수단으로만\s*기능)', auton_blob):
        notes.append(
            "[경고] 조연 도구화 선언 감지('승인 도장/기능으로만/가로채지 않-') — 조연을 주인공 결말에 봉사하는 부품으로 묶지 말고, "
            "각 조연의 독자적 생업·일정 및 거절·지연·오독 마찰을 non_instrumental_autonomy에 부여 권장"
        )
    spc_val = d.get('scene_physical_constraints')
    obl_val = d.get('oblique_scene_anchors')
    phys_blob = json.dumps(spc_val if spc_val is not None else (obl_val or ''), ensure_ascii=False)
    if re.search(r'(?:긴장할\s*때마다|불안할\s*때마다|습관처럼\s*[^"]{2,18}(?:조이|돌리|만지|접|두드리)|버릇으로\s*반복)', phys_blob):
        notes.append(
            "[참고] 장면 제약/앵커에 '긴장할 때마다 ~하는 습관' 식 1인 1틱 반복 기믹 감지 — 단편 내 동일 소품 동작 3회 이상 반복을 피하고, "
            "각 장면 고유의 실제 과업·양손 점유·환경 물리 제약(1회 사용 후 비회수)으로 교체 권장"
        )

    # 3c) L17 premise_terms wiring readiness (R_engine) & 04_장면시공간 non_return_ratio check
    r_mode_res = str(d.get('research_mode', '')).strip()
    p_terms_res = d.get('premise_terms') if isinstance(d.get('premise_terms'), list) else []
    if r_mode_res == 'R_engine' and len(p_terms_res) < 3:
        notes.append(
            "[참고] R_engine 작품에 premise_terms(정식 전문·설정 용어 5~12개) 미기재 — "
            "00_의도명세.json에 기재하면 3단계 loop10_lite_check.py --seed의 L17 강의 응집·정의 계사 자동 점검이 활성화됨 (비차단; 사전에 없는 순우리말 oper_terms 억지 조어 금지)"
        )
    st_res = d.get('spacetime_plan') if isinstance(d.get('spacetime_plan'), dict) else {}
    st_arch = str(st_res.get('spatial_engine_archetype', '')).strip()
    non_ret_n = st_res.get('non_return_loci_n')
    planned_loci = st_res.get('planned_macro_loci') if isinstance(st_res.get('planned_macro_loci'), list) else []
    n_scene_res = d.get('N_scene')
    p_frags_res = st_res.get('planned_true_fragments')
    if st_arch and st_arch != 'M4_highstakes_chamber':
        closed_loop_risk = (
            (isinstance(non_ret_n, int) and non_ret_n == 0)
            or (len(planned_loci) >= 2 and len(planned_loci) <= 3 and isinstance(p_frags_res, int) and p_frags_res >= 10)
            or (isinstance(n_scene_res, int) and n_scene_res <= 3 and isinstance(p_frags_res, int) and p_frags_res >= 12)
        )
        if closed_loop_risk:
            notes.append(
                "[참고] 시공간 폐회로 왕복 위험(04_장면시공간 기성 110편 non_return_ratio 중앙 0.545) — "
                "고압 밀실극(M4)이 아닌데 2~3개 작업 거점만 반복 왕복하면 세트장 느낌이 강해지므로, 1회 방문 비업무 생활 거점 1~2곳 개방 권장 (비차단)"
            )

    return {
        'non_blocking': True,
        'zero_notes_not_required': True,
        'input_mode': in_mode,
        'trajectory_engine': traj_eng,
        'axis_independence': {
            'has_independence_test': has_indep,
            'intentional_single_axis': is_intentional_single,
            'independence_test': indep if indep else None,
        },
        'causal_topology': {
            'total_edges': len(c_edges),
            'meets_e_causal_min': len(c_edges) >= req_e_causal_min,
            'req_e_causal_min': req_e_causal_min,
            'normalized_id_edges': len(norm_edges),
            'adjacent_chain_edges': adj_n,
            'long_range_edges': long_n,
            'convergent_nodes': convergent_nodes,
            'isolated_macro_nodes': isolated_nodes,
            'topology_kind': topo_kind,
        },
        'turn_composition': {
            'total_turns': turn_total,
            'initiation_commit_turns': len(init_ids),
            'initiation_commit_ids': init_ids,
            'initiation_commit_ratio': init_ratio,
        },
        'notes': notes,
    }


def classify_form(length_chars: int) -> str:
    if length_chars < 6500:
        return '엽편/콩트'
    if length_chars < 12000:
        return '초단편'
    if length_chars <= 25000:
        return '단편소설'
    if length_chars <= 65000:
        return '중편소설'
    if length_chars <= 150000:
        return '장편소설'
    return '대장편소설'


def to_manuscript_pages(length_chars: int) -> int:
    return max(1, round(length_chars / 200.0))


def research_quota(length_chars: int) -> tuple[list[int], str]:
    if length_chars <= 9000:
        return [1, 3], '초단편(<=9k)'
    if length_chars <= 25000:
        return [3, 5], '단편(14k~22k 디폴트)'
    if length_chars <= 65000:
        return [5, 8], '중편(30k~65k)'
    return [8, 15], '장편(70k+)'


def compute_required_budget(target_L: int) -> dict:
    x = max(0.3, target_L / 10000.0)
    k = max(3.0, target_L / 1000.0)

    n_macro_min = max(3, math.floor(4.20 * (x ** 0.72)))
    n_macro_center = max(3, round(4.80 * (x ** 0.72)))
    n_macro_max = max(n_macro_min + 2, math.ceil(6.00 * (x ** 0.72)))

    e_causal_min = math.ceil(0.85 * n_macro_min)

    n_turn_min = max(1, math.floor(2.10 * (x ** 0.65)))
    n_turn_center = max(1, round(3.10 * (x ** 0.65)))
    n_turn_max = max(n_turn_min + 2, math.ceil(4.15 * (x ** 0.65)))

    n_beats_min = max(3, math.ceil(0.85 * k))
    n_beats_center = round(1.05 * k)
    n_beats_max = max(n_beats_min + 2, math.floor(1.38 * k))

    n_scene_min = max(1, math.floor(2.10 * (x ** 0.85)))
    n_scene_center = max(2, round(3.30 * (x ** 0.85)))
    n_scene_max = max(n_scene_min + 2, math.ceil(4.60 * (x ** 0.85)))

    n_actor_min = 2
    n_actor_center = max(2, round(2.50 * (x ** 0.40)))
    n_actor_max = max(3, math.ceil(3.60 * (x ** 0.40)))

    res_docs, res_tier = research_quota(target_L)
    backstory_cap = compute_backstory_cap(target_L)
    d0_core_cap = compute_d0_core_max_cap(target_L)
    hub_lo, hub_hi = compute_physical_hub_bounds(target_L)

    # 122-work log/power-law length scaling (12k~25k short story band stays 100% identical to v67)
    if 12000 <= target_L <= 25000:
        tf_band = [6.4, 15.5]
        tf_center = 9.9
        max_frag_cap = 24.0
        loci_band = [2.6, 7.1]
    else:
        tf_center = round(max(4.5, min(16.0, 10.03 * ((target_L / 17500.0) ** -0.188))), 2)
        tf_band = [round(max(3.2, tf_center * 0.65), 2), round(tf_center * 1.55, 2)]
        max_frag_cap = round(max(4.5, min(55.0, 24.0 * ((target_L / 17500.0) ** -0.58))), 1)
        loci_mid = max(0.5, 4.47 * ((target_L / 17500.0) ** -0.602))
        loci_band = [round(max(0.4, loci_mid * 0.58), 2), round(loci_mid * 1.60, 2)]

    part_split_req = target_L > 30000
    rec_parts = 1 if not part_split_req else max(2, round(target_L / 20000.0))
    lnL = math.log(max(3000, target_L))
    nar_mean_exp = round(17.83 + 2.113 * lnL, 1)
    nar_cv_exp = round(0.229 + 0.0338 * lnL, 3)
    fam_per10k_exp = round(34.60 * ((max(3000, target_L) / 17500.0) ** -0.207), 1)

    return {
        'N_macro': {'min': n_macro_min, 'center': n_macro_center, 'max': n_macro_max},
        'E_causal': {'min': e_causal_min, 'min_ratio': 0.85},
        'N_turn': {'min': n_turn_min, 'center': n_turn_center, 'max': n_turn_max},
        'N_beats': {'min': n_beats_min, 'center': n_beats_center, 'max': n_beats_max},
        'N_scene': {'min': n_scene_min, 'center': n_scene_center, 'max': n_scene_max},
        'N_actor': {'min': n_actor_min, 'center': n_actor_center, 'max': n_actor_max},
        'independent_backstory_threads_max': backstory_cap,
        'physical_hubs_bounds': [hub_lo, hub_hi],
        'research_docs_recommended': {'min': res_docs[0], 'max': res_docs[1], 'tier': res_tier},
        'draft_buffer_chars': [round(target_L * 1.03), round(target_L * 1.07)],
        'length_scaling_profile': {
            'corpus_basis': '122_human_works_6.7k_to_269k_in_sample',
            'part_split_required': part_split_req,
            'recommended_parts': rec_parts,
            'recommended_part_chars': [18000, 22000] if part_split_req else [round(target_L * 0.94), round(target_L * 1.06)],
            'continuity_ledger_mode': '도구/continuity_ledger.py (Part 분할 원장)' if part_split_req else '01_장면설계_v69.md §D (15줄 잠금표)',
            'nar_mean_log_expected': nar_mean_exp,
            'nar_cv_log_expected': nar_cv_exp,
            'family_per10k_power_expected': fam_per10k_exp,
            'd0_core_max_cap': d0_core_cap,
        },
        'spacetime_fragments': {
            'true_frag_per_10k_band': tf_band,
            'true_frag_per_10k_center': tf_center,
            'planned_true_fragments_band': [max(3, math.floor(tf_band[0] * x)), max(6, math.ceil(tf_band[1] * x))],
            'max_single_frag_char_pct_cap_default': max_frag_cap,
            'max_single_frag_char_pct_cap_m4_triggered': 55.0,
            'post_analepsis_immediate_shift_p50': 66.7,
            'post_analepsis_within_3p_shift_p50': 83.3,
            'shoe_leather_glue_pct_p90_cap': 36.4,
            'distinct_macro_loci_per_10k_band': loci_band,
        },
        'emotion_cause_caps': {
            'core_p50_p90': [9, 14] if target_L <= 25000 else [round(d0_core_cap * 0.65), d0_core_cap],
            'd0_core_max_cap': d0_core_cap,
            'sub_p50_p90': [6, 9] if target_L <= 25000 else [round(d0_core_cap * 0.42), round(d0_core_cap * 0.65)],
            'peripheral_p90': 6 if target_L <= 25000 else round(d0_core_cap * 0.42),
            'static_repeat_pct_target': 0.0,
            'interior_fn_T_min_pct': 22.5,
        },
    }


def estimate_implied_length(c_user: dict) -> dict:
    specs = {
        'N_macro': (4.80, 0.72, 0.30),
        'N_turn': (3.10, 0.65, 0.30),
        'N_beats': (10.50, 1.00, 0.25),
        'N_scene': (3.30, 0.85, 0.15),
    }
    axis_L = {}
    w_sum = 0.0
    log_sum = 0.0
    for key, (a_i, b_i, w_i) in specs.items():
        val = c_user.get(key)
        if val is None:
            continue
        y = max(0.5, float(val))
        l_i = 10000.0 * ((y / a_i) ** (1.0 / b_i))
        axis_L[key] = round(l_i)
        log_sum += w_i * math.log(max(500.0, l_i))
        w_sum += w_i

    if w_sum <= 0.0:
        raise ValueError('At least one material complexity metric (N_macro, N_turn, N_beats) is required.')

    l_hat = round(math.exp(log_sum / w_sum))
    l_low = max(1000, int(round(0.82 * l_hat, -2)))
    l_high = max(l_low + 500, int(round(1.22 * l_hat, -2)))
    return {
        'L_hat': l_hat,
        'L_low': l_low,
        'L_high': l_high,
        'recommended_form': classify_form(l_hat),
        'recommended_manuscript_pages': to_manuscript_pages(l_hat),
        'axis_implied_lengths': axis_L,
    }


def validate_v63_seed_fields(d: dict, target_L: int, req_beats_min: int) -> tuple[list[str], dict]:
    errs: list[str] = []
    meta: dict = {}

    story_q = str(d.get('story_question', '')).strip()
    if len(story_q) < 15:
        errs.append('v63 필수 story_question(독자 흡입력 핵심 물음 1줄 >= 15자) 누락')

    pres_eng = str(d.get('present_engine', '')).strip()
    if len(pres_eng) < 20:
        errs.append('v63 필수 present_engine(현재 시점 능동 갈등·추적·선택 엔진 >= 20자) 누락')

    rel_dom = str(d.get('relationship_domain', '')).strip()
    if rel_dom not in REL_DOMAINS:
        errs.append('v63 필수 relationship_domain(D1~D5) 누락')
    meta['relationship_domain'] = rel_dom

    cog = d.get('cognitive_load') if isinstance(d.get('cognitive_load'), dict) else {}
    back_n = cog.get('independent_backstory_threads')
    back_cap = compute_backstory_cap(target_L)
    if not isinstance(back_n, int):
        errs.append('v63 필수 cognitive_load.independent_backstory_threads(정수) 누락')
    elif back_n > back_cap:
        errs.append(f'초반 인지 과부하: 독립 과거 사연/사건 스레드 {back_n}개 > 상한 {back_cap}개')
    meta['independent_backstory_threads'] = back_n

    in_mode = str(d.get('input_mode', 'SEED_OPEN')).strip() or 'SEED_OPEN'
    if in_mode not in INPUT_MODES:
        errs.append(f'v68 input_mode 오류 ({in_mode!r} not in {tuple(INPUT_MODES)})')
    meta['input_mode'] = in_mode

    raw_gb = d.get('genre_buckets') or d.get('genre_bucket')
    if raw_gb is not None:
        gb_list = [raw_gb] if isinstance(raw_gb, str) else (raw_gb if isinstance(raw_gb, list) else [])
        bad_gb = [g for g in gb_list if str(g).strip() not in GENRE_BUCKETS]
        if bad_gb:
            errs.append(f'genre_buckets 값 오류 ({bad_gb!r} not in {tuple(GENRE_BUCKETS)})')
    meta['genre_profile'] = resolve_genre_profile(d)

    traj_eng = str(d.get('trajectory_engine', 'E1_DECISION_FLIP')).strip() or 'E1_DECISION_FLIP'
    if traj_eng not in TRAJECTORY_ENGINES:
        errs.append(f'v68 trajectory_engine 오류 ({traj_eng!r} not in {tuple(TRAJECTORY_ENGINES)})')
    meta['trajectory_engine'] = traj_eng

    hubs = d.get('physical_hubs_k34') if isinstance(d.get('physical_hubs_k34'), list) else []
    valid_hubs = [h for h in hubs if len(json.dumps(h, ensure_ascii=False)) >= 15]
    hub_lo, hub_hi = compute_physical_hub_bounds(target_L)
    if not (hub_lo <= len(valid_hubs) <= hub_hi):
        errs.append(f'v63 필수 physical_hubs_k34(과거·현재 K3~K4 융합 물리 허브 {hub_lo}~{hub_hi}개) 규격 위반 (현재 {len(valid_hubs)}개)')
    meta['physical_hubs_n'] = len(valid_hubs)

    traj = d.get('phase_trajectory') if isinstance(d.get('phase_trajectory'), list) else []
    valid_phases = [
        ph for ph in traj
        if isinstance(ph, dict) and ph.get('mode') in PHASE_MODES and len(str(ph.get('goal', '')).strip()) >= 8
    ]
    if len(valid_phases) < 3:
        errs.append(f'v63 필수 phase_trajectory(국면 궤적 M1~M6 최소 3개, 현재 {len(valid_phases)}개) 누락')
    meta['phase_modes'] = [ph.get('mode') for ph in valid_phases]
    meta['distinct_phase_genres'] = len({str(ph.get('genre_tone', '')).strip() for ph in valid_phases if str(ph.get('genre_tone', '')).strip()})

    cm = str(d.get('climax_mode', '')).strip()
    if cm not in CLIMAX_MODES:
        errs.append(f'v63 필수 climax_mode({"/".join(CLIMAX_MODES)}) 누락')
    meta['climax_mode'] = cm

    non_dump = str(d.get('climax_non_ledger_dump_plan', '')).strip()
    if len(non_dump) < 15:
        errs.append('v63 필수 climax_non_ledger_dump_plan(클라이맥스 행동/목격/모티프 해소 계획 >= 15자) 누락')
    elif re.search(r'(?:식당에서|앉아서|차례로\s*실토|과거를\s*모두\s*털어놓|자백으로\s*풀)', non_dump):
        errs.append('v63 위반: climax_non_ledger_dump_plan이 대화/자백 장부 정산에 의존함')

    ver_str = str(d.get('version', ''))
    is_v64 = ver_str.startswith(('v64', 'v65', 'v66', 'v67', 'v68', 'v69'))
    pre = d.get('premortem_5checks') if isinstance(d.get('premortem_5checks'), dict) else (
        d.get('premortem_4checks') if isinstance(d.get('premortem_4checks'), dict) else {}
    )
    req_pre_keys = ('hook_grip', 'reader_clarity', 'premise_necessity', 'mid_plate_shift', 'climax_catharsis') if is_v64 else (
        'hook_grip', 'reader_clarity', 'mid_plate_shift', 'climax_catharsis'
    )
    pre_label = 'premortem_5checks' if is_v64 else 'premortem_4checks'
    for pk in req_pre_keys:
        min_len = 15 if pk == 'premise_necessity' else 12
        if len(str(pre.get(pk, '')).strip()) < min_len:
            errs.append(f'필수 {pre_label}.{pk}(사전 부검 근거 >= {min_len}자) 누락')
    meta['has_premise_necessity'] = len(str(pre.get('premise_necessity', '')).strip()) >= 15

    # Non-instrumental autonomy (check instrumentalizing declarations in v69+ seeds)
    nia_raw = d.get('non_instrumental_autonomy')
    cag_raw = d.get('core_axis_gravity')
    auton_txt = json.dumps(nia_raw if nia_raw is not None else (cag_raw or ''), ensure_ascii=False)
    if re.search(r'(?:도장으로만\s*기능|기능으로만\s*쓰|장치로만\s*기능)', auton_txt):
        errs.append('조연 비종속 자율성 위반: 조연을 "승인 도장/기능으로만" 종속시키는 설계 금지 — 각 타자의 독자적 생업·거절·퇴장 마찰을 기재할 것')

    # Optional/recommended v63 8th-axis spacetime fragment architecture check
    st_plan = d.get('spacetime_plan')
    if isinstance(st_plan, dict):
        arch = str(st_plan.get('spatial_engine_archetype', '')).strip()
        if arch not in SPATIAL_ARCHETYPES:
            errs.append(f'v63 spacetime_plan.spatial_engine_archetype 오류 ({arch!r} not in M1~M4)')
        else:
            meta['spatial_engine_archetype'] = arch
            planned_frags = st_plan.get('planned_true_fragments')
            if arch == 'M4_highstakes_chamber':
                trig = str(st_plan.get('chamber_trigger', '')).strip()
                if len(trig) < 12:
                    errs.append('무트리거 단일밀실(M4) 정체 위험: M4_highstakes_chamber 선택 시 고압 퇴로봉쇄·시한 트리거(chamber_trigger >= 12자) 필수')
            else:
                b_tf = compute_required_budget(target_L)['spacetime_fragments']['true_frag_per_10k_band'][0]
                min_f = max(3, round((b_tf * 0.85) * (target_L / 10000.0)))
                if isinstance(planned_frags, int) and planned_frags < min_f:
                    errs.append(f'시공간 단편 저분절({arch}): planned_true_fragments={planned_frags} < 하한 {min_f}')
                meta['planned_true_fragments'] = planned_frags

    # State-change beat validation (if detailed beat list is provided)
    sc_beats = d.get('state_change_beats')
    if isinstance(sc_beats, list) and len(sc_beats) > 0:
        true_sc = 0
        padded_rc = 0
        for b in sc_beats:
            txt = json.dumps(b, ensure_ascii=False) if isinstance(b, dict) else str(b)
            is_reaction_chore = bool(REACTION_CHORE_ONLY_RE.search(txt)) and not bool(STATE_CHANGE_VERB_RE.search(txt))
            if is_reaction_chore:
                padded_rc += 1
            else:
                true_sc += 1
        meta['true_state_change_beats'] = true_sc
        meta['padded_reaction_chore_beats'] = padded_rc
        if true_sc < req_beats_min:
            errs.append(f'유효 상태변화(State-Change) 비트 {true_sc}개 < 최소 {req_beats_min}개 (제자리 반응·작업 {padded_rc}개 제외)')

    return errs, meta


def evaluate_budget(
    target_L: int | None = None,
    length_source: str = 'default_short_story',
    c_user: dict | None = None,
    auto_adapt: bool = False,
) -> dict:
    if target_L is None:
        target_L = DEFAULT_SHORT_STORY_L
        length_source = 'default_short_story'

    target_L = int(target_L)
    budget = compute_required_budget(target_L)
    out = {
        'target_length': target_L,
        'target_manuscript_pages': to_manuscript_pages(target_L),
        'target_form': classify_form(target_L),
        'length_source': length_source,
        'default_short_story_band': DEFAULT_SHORT_STORY_RANGE if length_source == 'default_short_story' else None,
        'required_budget': budget,
        'genre_stratified_profile': (c_user.get('genre_profile') if isinstance(c_user, dict) and c_user.get('genre_profile') else resolve_genre_profile(c_user if isinstance(c_user, dict) else None)),
        'pre_outline_research_step': '05_자료수집지침/00_자료수집지침_핵심.md (소재·갈등 확정 후 줄거리 구체화 전 선행)',
    }

    if c_user is None:
        out['triage'] = 'BUDGET_ONLY'
        return out

    macros = int(c_user['N_macro'])
    turns = int(c_user['N_turn'])
    beats = int(c_user['N_beats'])
    turns_human = int(c_user['N_turn_human']) if c_user.get('N_turn_human') is not None else None
    beats_rel = int(c_user['N_beats_rel']) if c_user.get('N_beats_rel') is not None else None
    scenes = int(c_user['N_scene']) if c_user.get('N_scene') is not None else None
    actors = int(c_user['N_actor']) if c_user.get('N_actor') is not None else None

    implied = estimate_implied_length(c_user)
    pi_load = round(implied['L_hat'] / max(1, target_L), 3)

    in_mode = str(c_user.get('input_mode', 'SEED_OPEN')).strip() or 'SEED_OPEN'
    traj_eng = str(c_user.get('trajectory_engine', 'E1_DECISION_FLIP')).strip() or 'E1_DECISION_FLIP'
    is_plot_given = (in_mode == 'PLOT_GIVEN')
    is_drift_or_horizon = traj_eng in ('E2_CONTINGENT_DRIFT', 'E3_HORIZON_SHIFT')

    eff_turn_min = max(1, math.floor(0.65 * budget['N_turn']['min'])) if is_drift_or_horizon else budget['N_turn']['min']
    req_t_human_min = 1 if is_drift_or_horizon else (min(2, budget['N_turn']['min']) if target_L >= 14000 else 1)
    req_b_rel_min = math.ceil(0.70 * budget['N_beats']['min'])

    reasons = []
    plot_given_advisories = []
    plot_given_choices = None
    under = False
    over = False

    if is_plot_given:
        # Plot Inviolability: NEVER force unauthorized plot additions or cuts without asking the user;
        # surface explicit length/expansion choices whenever intrinsic plot complexity diverges from target_L.
        if pi_load < 0.72:
            plot_given_advisories.append(
                f"PLOT_GIVEN 분량 협의 권장: 주어진 줄거리 고유 부하(Pi_load={pi_load}, 적합 분량 '{implied['recommended_form']}' 약 {implied['L_hat']:,}자 [{implied['L_low']:,}~{implied['L_high']:,}자])가 "
                f"목표 분량({target_L:,}자)보다 가볍습니다. 무단 패딩 대신 아래 plot_given_choices 중 하나를 사용자에게 확인하세요."
            )
            plot_given_choices = [
                {
                    'choice': 1,
                    'mode': 'adjust_length_to_L_hat',
                    'label': f"(권장) 줄거리 고유 밀도에 맞춰 목표 분량을 '{implied['recommended_form']}'(약 {implied['L_hat']:,}자 / 원고지 {implied['recommended_manuscript_pages']}매)로 조정해 원 줄거리 그대로 집필",
                    'recommended_length_range': [implied['L_low'], implied['L_high']],
                },
                {
                    'choice': 2,
                    'mode': 'keep_length_by_scene_density',
                    'label': f"줄거리 사건·인물은 변조하지 않고, 반예증 생활 마찰·시공간 층위·인물 결 밀도로 호흡을 채워 지정 분량({target_L:,}자) 유지",
                },
                {
                    'choice': 3,
                    'mode': 'ai_expand_plot_to_PLOT_PARTIAL',
                    'label': f"지정 분량({target_L:,}자)에 어울리는 두께가 나오도록 원 줄거리의 핵심 뼈대·결말은 보존하면서 AI가 어울리는 세부 사건·보조 인물·전사(과거 층위)를 자연스럽게 추가해 집필 (input_mode를 PLOT_PARTIAL로 전환)",
                },
                {
                    'choice': 4,
                    'mode': 'user_specify_additions',
                    'label': '목표 분량은 유지하고 사용자가 직접 추가할 사건·등장인물·전사를 지정',
                },
            ]
        if pi_load > 1.38:
            over = True
            reasons.append(
                f"PLOT_GIVEN 분량 과밀 (Pi_load={pi_load} > 1.38; 주어진 줄거리 적합 분량 '{implied['recommended_form']}' 약 {implied['L_hat']:,}자 [{implied['L_low']:,}~{implied['L_high']:,}자] — 분량 확대 권장)"
            )
            plot_given_choices = [
                {
                    'choice': 1,
                    'mode': 'adjust_length_to_L_hat',
                    'label': f"(권장) 원 줄거리를 훼손 없이 다 담도록 목표 분량을 '{implied['recommended_form']}'(약 {implied['L_hat']:,}자 / 원고지 {implied['recommended_manuscript_pages']}매)로 확대",
                    'recommended_length_range': [implied['L_low'], implied['L_high']],
                },
                {
                    'choice': 2,
                    'mode': 'compress_pacing_keep_backbone',
                    'label': f"원 줄거리 순서·결말은 바꾸지 않되 지정 분량({target_L:,}자)에 맞춰 핵심 국면만 전면 장면화하고 경과 구간은 생략 도약·서술 압축으로 처리",
                },
                {
                    'choice': 3,
                    'mode': 'user_specify_cuts',
                    'label': '목표 분량은 유지하고 사용자가 직접 덜어내거나 통합할 사건을 지정',
                },
            ]
    else:
        if pi_load < 0.72:
            under = True
            reasons.append(f"소재 복잡도 부족 (Pi_load={pi_load} < 0.72; 소재 적합 분량 약 {implied['L_low']}~{implied['L_high']}자)")
        if macros < budget['N_macro']['min']:
            under = True
            reasons.append(f"유효 N_macro={macros} < 필요 하한 {budget['N_macro']['min']}")
        if turns < eff_turn_min:
            under = True
            reasons.append(f"현재 비가역 전환 N_turn={turns} < 필요 하한 {eff_turn_min}")
        if turns_human is not None and turns_human < req_t_human_min:
            under = True
            reasons.append(f"대인·판세 역전 T_human={turns_human} < 하한 {req_t_human_min}")
        if beats < budget['N_beats']['min']:
            under = True
            reasons.append(f"진전 비트 N_beats={beats} < 필요 하한 {budget['N_beats']['min']}")
        if beats_rel is not None and beats_rel < req_b_rel_min:
            under = True
            reasons.append(f"관계·상태변화 비트 N_beats_rel={beats_rel} < 70% 하한 {req_b_rel_min}")

    rank_axes = c_user.get('orthogonal_axes_n')
    competing_d = c_user.get('competing_desires_n')
    has_warmth_thorn = c_user.get('has_warmth_and_thorn')
    has_counterpart_auto = c_user.get('has_counterpart_autonomy')
    rel_domain = c_user.get('relationship_domain')
    if not is_plot_given and rank_axes is not None and rank_axes < 2:
        under = True
        reasons.append(f"서사 차원 Rank={rank_axes} < 2 (단일 직진 또는 동어반복 회상 — 직교 의미 축 >= 2 필요)")
    if competing_d is not None and competing_d < 2:
        under = True
        reasons.append(f"인물 양가 욕망 수={competing_d} < 2")
    if has_warmth_thorn is False:
        under = True
        reasons.append("관계 이중 시간층(shared_warmth_and_thorn) 누락")
    if has_counterpart_auto is False:
        under = True
        reasons.append("상대 인물 독립 사정(counterpart_autonomy) 누락")

    for v63_err in (c_user.get('v63_seed_errors') or []):
        if '초반 인지 과부하' in v63_err:
            over = True
        else:
            under = True
        reasons.append(v63_err)

    if not is_plot_given and (pi_load > 1.38 or macros > budget['N_macro']['max'] + 1 or turns > budget['N_turn']['max'] + 1):
        over = True
        if pi_load > 1.38:
            reasons.append(f"소재 과다 밀집 (Pi_load={pi_load} > 1.38; 소재 적합 분량 약 {implied['L_low']}~{implied['L_high']}자)")
        if macros > budget['N_macro']['max'] + 1:
            reasons.append(f"N_macro={macros} > 상한 {budget['N_macro']['max']}")
        if turns > budget['N_turn']['max'] + 1:
            reasons.append(f"N_turn={turns} > 상한 {budget['N_turn']['max']}")

    triage = 'CONFLICT' if (under and over) else ('UNDERLOADED' if under else ('OVERLOADED' if over else 'MATCH'))

    out['input_mode'] = in_mode
    out['trajectory_engine'] = traj_eng
    out['plot_length_recommendation_needed'] = bool(plot_given_choices)
    if plot_given_advisories:
        out['plot_given_advisories'] = plot_given_advisories
    if plot_given_choices:
        out['plot_given_choices'] = plot_given_choices

    out['user_material_complexity'] = {
        'N_macro': macros,
        'N_turn': turns,
        'N_turn_human': turns_human,
        'N_beats': beats,
        'N_beats_rel': beats_rel,
        'N_scene': scenes,
        'N_actor': actors,
        'orthogonal_axes_n': rank_axes,
        'competing_desires_n': competing_d,
        'relationship_domain': rel_domain,
        'v63_meta': c_user.get('v63_meta'),
    }
    out['implied_length_from_material'] = implied
    out['Pi_load'] = pi_load
    out['triage'] = triage
    out['triage_reasons'] = reasons
    if c_user.get('resolution_info') is not None:
        out['resolution_info'] = c_user['resolution_info']
    out['deltas'] = {
        'delta_N_macro_to_center': budget['N_macro']['center'] - macros,
        'delta_N_macro_to_min': max(0, budget['N_macro']['min'] - macros),
        'delta_N_turn_to_center': budget['N_turn']['center'] - turns,
        'delta_N_turn_to_min': max(0, budget['N_turn']['min'] - turns),
        'delta_N_beats_to_center': budget['N_beats']['center'] - beats,
        'delta_N_beats_to_min': max(0, budget['N_beats']['min'] - beats),
    }

    if triage == 'MATCH':
        out['user_choices'] = plot_given_choices
        return out

    if is_plot_given and plot_given_choices:
        out['user_choices'] = plot_given_choices
        if auto_adapt:
            out['auto_adapt_decision'] = plot_given_choices[1]
        return out

    opt1 = {
        'choice': 1,
        'label': f"소재 밀도에 맞춰 목표 분량을 '{implied['recommended_form']}'(약 {implied['L_hat']:,}자 / 원고지 {implied['recommended_manuscript_pages']}매)로 조정",
        'recommended_length_range': [implied['L_low'], implied['L_high']],
    }
    if over:
        opt2_action = (
            f"지정 분량({target_L:,}자)을 유지하되 독립 과거 스레드 상한({budget['independent_backstory_threads_max']}개) 이내로 정리하고 "
            f"N_macro→{budget['N_macro']['center']}개, N_turn→{budget['N_turn']['center']}건으로 부차 갈등을 통합(삭감)"
        )
    else:
        opt2_action = (
            f"지정 분량({target_L:,}자)을 유지하되 제자리 반응·노동을 쪼개지 말고 상태변화(State-Change) 비트와 "
            f"K3~K4 물리 허브를 보강해 N_macro→{budget['N_macro']['center']}개, N_turn→{budget['N_turn']['center']}건 확보"
        )
    opt2 = {
        'choice': 2,
        'label': opt2_action,
        'auto_selected': bool(auto_adapt),
    }
    opt3 = {
        'choice': 3,
        'label': '목표 분량은 유지하고 사용자가 직접 추가/삭제할 핵심 사건·갈등·사연을 지정',
    }
    out['user_choices'] = [opt1, opt2, opt3]
    if auto_adapt:
        out['auto_adapt_decision'] = opt2
    return out


def validate_stage3_parity_fields(d: dict, target_L: int = DEFAULT_SHORT_STORY_L) -> list[str]:
    """3단계(check_v69_gate.py)에서 검사하는 필수 씨앗 필드를 1단계(구상 봉인)에서 선제 검증해 Split-Brain 실패를 막는다."""
    errs: list[str] = []
    if len(str(d.get('present_stake', '')).strip()) < 15:
        errs.append('필수 present_stake 1줄 명세 부족 (>=15자)')
    f_role = str(d.get('focalizer_role', '')).strip()
    inst_prompt = bool(d.get('institutional_domain_prompt', False))
    if not f_role:
        errs.append('필수 focalizer_role(V5_2~V5_5 권장) 누락')
    elif f_role == 'V5_1' and not inst_prompt:
        errs.append('V5_1 디폴트 제한 위반 — 당사자·연루자(V5_2~V5_5) 권장')
    # v68: focalizer_stake_or_bias accepted alongside legacy narrator_flaw
    flaw_or_bias = str(d.get('focalizer_stake_or_bias') or d.get('narrator_flaw') or '').strip()
    if len(flaw_or_bias) < 15:
        errs.append('필수 focalizer_stake_or_bias(또는 narrator_flaw) 명세 부족 (>=15자)')
    if str(d.get('research_mode', '')).strip() not in ('R_backdrop', 'R_engine'):
        errs.append('필수 research_mode(R_backdrop | R_engine) 누락')
    # v68: E2_CONTINGENT_DRIFT accepts cumulative_drift_arc, E3_HORIZON_SHIFT accepts horizon_shift_axis
    traj_eng = str(d.get('trajectory_engine', 'E1_DECISION_FLIP')).strip() or 'E1_DECISION_FLIP'
    mid_shift = str(d.get('midpoint_reversal', '')).strip()
    if traj_eng == 'E2_CONTINGENT_DRIFT':
        mid_shift = str(d.get('cumulative_drift_arc') or mid_shift).strip()
    elif traj_eng == 'E3_HORIZON_SHIFT':
        mid_shift = str(d.get('horizon_shift_axis') or mid_shift).strip()
    if len(mid_shift) < 15:
        errs.append('필수 midpoint_reversal(E2는 cumulative_drift_arc, E3는 horizon_shift_axis) 명세 부족 (>=15자)')
    mc = d.get('macro_coupling') if isinstance(d.get('macro_coupling'), dict) else {}
    in_mode = str(d.get('input_mode', 'SEED_OPEN')).strip() or 'SEED_OPEN'
    if in_mode != 'PLOT_GIVEN':
        if not mc.get('primary_engine') or not mc.get('secondary_engine') or not mc.get('coupling_mode'):
            errs.append('필수 macro_coupling(primary_engine/secondary_engine/coupling_mode) 누락')
    edp = d.get('emotion_distance_plan') if isinstance(d.get('emotion_distance_plan'), dict) else {}
    d0_max = edp.get('d0_core_max')
    d0_cap = compute_d0_core_max_cap(target_L)
    d1_srcs = edp.get('d1_relational_sources') if isinstance(edp.get('d1_relational_sources'), list) else []
    d2_ancs = edp.get('d2_peripheral_anchors') if isinstance(edp.get('d2_peripheral_anchors'), list) else []
    if not isinstance(d0_max, int) or d0_max > d0_cap:
        errs.append(f'emotion_distance_plan.d0_core_max(<={d0_cap}, 분량 {target_L:,}자 기준) 누락/초과')
    if len(d1_srcs) < 3:
        errs.append('emotion_distance_plan.d1_relational_sources(>=3종) 부족')
    if len(d2_ancs) < 2:
        errs.append('emotion_distance_plan.d2_peripheral_anchors(>=2종) 부족')
    return errs


def parse_input_seed(path: pathlib.Path) -> tuple[int | None, str, dict]:
    d = json.loads(path.read_text(encoding='utf-8-sig'))
    target_L = None
    length_source = 'default_short_story'
    tc = d.get('target_body_chars')
    if isinstance(tc, list) and len(tc) == 2:
        target_L = round((int(tc[0]) + int(tc[1])) / 2.0)
        length_source = 'intent_seed_midpoint'
    elif isinstance(d.get('target_length'), (int, float)):
        target_L = int(d['target_length'])
        length_source = 'intent_seed_target_length'

    m_units = d.get('macro_units') if isinstance(d.get('macro_units'), list) else []
    p_turns = d.get('present_irreversible_turns') if isinstance(d.get('present_irreversible_turns'), list) else []
    beats_min = d.get('planned_progression_beats_min')
    if beats_min is None and isinstance(d.get('state_change_beats'), list):
        beats_min = len(d['state_change_beats'])
    t_human = sum(1 for t in p_turns if isinstance(t, dict) and t.get('kind') == 'human') if p_turns else d.get('T_human')
    beats_rel = d.get('planned_relational_beats_min')
    ver_str = str(d.get('version', ''))
    is_v64 = ver_str.startswith(('v64', 'v65', 'v66', 'v67', 'v68', 'v69'))
    is_v63 = (ver_str.startswith('v63') and ('proto' not in ver_str)) or is_v64
    is_rev7 = ver_str.startswith('v63_proto Rev 7')

    eff_L = target_L if target_L is not None else DEFAULT_SHORT_STORY_L
    req_budget = compute_required_budget(eff_L)
    req_beats = req_budget['N_beats']['min']
    req_e_causal_min = req_budget['E_causal']['min']
    res_info = analyze_resolution_info(d, req_e_causal_min, eff_L)
    v63_errs: list[str] = []
    v63_meta: dict | None = None
    if is_v63:
        v63_errs, v63_meta = validate_v63_seed_fields(d, eff_L, req_beats)
    if is_v64:
        v63_errs.extend(validate_stage3_parity_fields(d, eff_L))

    if is_v63 or is_rev7:
        mc = d.get('macro_coupling') if isinstance(d.get('macro_coupling'), dict) else {}
        orth = mc.get('orthogonal_axes') if isinstance(mc.get('orthogonal_axes'), list) else []
        c3d = d.get('character_3d') if isinstance(d.get('character_3d'), dict) else {}
        comp_d = c3d.get('competing_desires') if isinstance(c3d.get('competing_desires'), list) else []
        c_user = {
            'input_mode': str(d.get('input_mode', 'SEED_OPEN')).strip() or 'SEED_OPEN',
            'trajectory_engine': str(d.get('trajectory_engine', 'E1_DECISION_FLIP')).strip() or 'E1_DECISION_FLIP',
            'N_macro': len(m_units) if m_units else int(d.get('N_macro', 0)),
            'N_turn': len(p_turns) if p_turns else int(d.get('N_turn', 0)),
            'N_turn_human': t_human,
            'N_beats': int(beats_min or 0),
            'N_beats_rel': int(beats_rel) if beats_rel is not None else None,
            'N_scene': d.get('N_scene'),
            'N_actor': d.get('N_actor'),
            'orthogonal_axes_n': len([a for a in orth if len(str(a).strip()) >= 15]),
            'competing_desires_n': len([x for x in comp_d if len(str(x).strip()) >= 10]),
            'has_warmth_and_thorn': len(str(c3d.get('shared_warmth_and_thorn', '')).strip()) >= 15,
            'has_counterpart_autonomy': bool(c3d.get('counterpart_autonomy')),
            'relationship_domain': d.get('relationship_domain'),
            'v63_seed_errors': v63_errs,
            'v63_meta': v63_meta,
            'genre_profile': resolve_genre_profile(d),
            'resolution_info': res_info,
        }
    else:
        c_user = {
            'N_macro': len(m_units) if m_units else int(d.get('N_macro', 0)),
            'N_turn': len(p_turns) if p_turns else int(d.get('N_turn', 0)),
            'N_turn_human': t_human,
            'N_beats': int(beats_min or 0),
            'N_beats_rel': int(beats_rel) if beats_rel is not None else None,
            'N_scene': d.get('N_scene'),
            'N_actor': d.get('N_actor'),
            'genre_profile': resolve_genre_profile(d),
            'resolution_info': res_info,
        }
    return target_L, length_source, c_user


def run_self_test() -> int:
    # 1. Default budget = 17,500 chars
    r1 = evaluate_budget(None, 'default_short_story', None)
    assert r1['target_length'] == 17500
    assert r1['required_budget']['independent_backstory_threads_max'] == 2

    # 2. Valid v63 seed with multi-genre shift & C_ACT non-verbal climax (fully synthetic anonymized fixture)
    r2_errs, r2_meta = validate_v63_seed_fields({
        'story_question': '오래전 사라진 공동 설계자가 폐쇄 직전 작업실에 돌아온 밤, 남은 기술자는 어떤 스위치를 내릴 것인가',
        'present_engine': '철거 마감 사흘 전 조합 투표가 교착에 빠지며 지하 배전실의 자리 치환 결단이 임박한다',
        'relationship_domain': 'D3_PEER_YOUTH',
        'cognitive_load': {'independent_backstory_threads': 2},
        'physical_hubs_k34': [{'hub': '낡은 구리 열쇠와 배전반 차단기', 'binding': '과거 분실 사고와 현재 철거 저지 및 역할 치환이 한 동작에서 교차'}],
        'phase_trajectory': [
            {'mode': 'M1_HOOK_SETUP', 'genre_tone': '미스터리·긴장', 'goal': '장비 고장과 옛 동료의 갑작스러운 재등장'},
            {'mode': 'M3_FRICTION_ESCALATION', 'genre_tone': '블랙코미디·집단역학', 'goal': '조합원 다수 거수 투표와 개별 번복'},
            {'mode': 'M4_MEMORY_RESONANCE', 'genre_tone': '윤리적·비극', 'goal': '옛 일지 발견과 문틈 침묵의 공범성 드러남'},
            {'mode': 'M5_CLIMAX_TURN', 'genre_tone': '행동·해방', 'goal': '어둠 속 역할 치환과 새벽 출구 개방'},
        ],
        'climax_mode': 'C_ACT',
        'climax_non_ledger_dump_plan': '대사로 전사를 설명하지 않고 어둠 속 배전반에서 작업복과 열쇠를 바꿔 쥐는 신체 치환으로 결착',
        'premortem_4checks': {
            'hook_grip': '기계가 멈추는 첫 장면과 낡은 열쇠 하나로 즉각 궁금증 형성',
            'reader_clarity': '조합 내부 갈등 구도와 과거 분실 사실이 초반 25% 내 명료하게 잡힘',
            'mid_plate_shift': '중반에서 방관자였던 화자가 사실 침묵의 공범이었음으로 판이 뒤집힘',
            'climax_catharsis': '말 대신 역할 치환 동작으로 오랜 교착을 깨고 바깥 공기로 나오는 해방감',
        },
        'state_change_beats': [
            '야간 시운전 정지와 옛 동료의 작업실 출현',
            '조합 거수 투표 결렬과 개별 번복 고백',
            '오래된 작업 일지 전달과 판정 권한 위임',
            '과거 사고 경위와 문틈 침묵의 공범성 폭로',
            '옛 공구 전수를 통한 시운전 첫 성공',
            '창고 문간 대면과 자격 없음의 침묵 합의',
            '마감 당일 전압 저하 위기에서의 은밀한 떠받침',
            '어둠 속 작업복·열쇠 치환 실행과 비상문 탈출',
            '조합원 앞 위선의 막 해체와 합류',
            '오랜 지하 근무에서 바깥 마당으로 나온 자리 바뀜 완결',
            '옛 동료가 보이지 않는 배전실 자리를 떠맡는 역전',
            '후배 기술자가 공구 무게를 처음 견뎌냄',
            '분실 부품 반환과 원형 도면의 쓰임 증명',
            '폐기 상자 반품 거절로 결심 전조를 드러냄',
            '전야 점검에서 잠금 해제 연습 결렬',
        ],
    }, 17500, 15)
    assert r2_errs == [], f'Valid v63 seed should pass: {r2_errs}'
    assert r2_meta['distinct_phase_genres'] == 4

    # 2b. v64+ seed requires premortem_5checks.premise_necessity
    v64_missing_pre, _ = validate_v63_seed_fields({
        'version': 'v64',
        'story_question': '야간 보관소 관리인이 왜 반송 규정을 어기고 봉인 상자의 주인을 추적하는가',
        'present_engine': '기한 만료 전 상자 주인을 추적하며 계약 파기 여부를 결단한다',
        'relationship_domain': 'D4_WORK_MENTOR',
        'cognitive_load': {'independent_backstory_threads': 1},
        'physical_hubs_k34': [{'hub': '잠금 장치와 열쇠 꾸러미', 'binding': '외면한 호출과 중도 해제 시 불이익 규칙이 맞물림'}],
        'phase_trajectory': [
            {'mode': 'M1_HOOK_SETUP', 'genre_tone': '미스터리', 'goal': '이상 물품 반입과 구속 규칙 개방'},
            {'mode': 'M3_FRICTION_ESCALATION', 'genre_tone': '심리 대치', 'goal': '원주인 대면과 윤리적 전복'},
            {'mode': 'M5_CLIMAX_TURN', 'genre_tone': '행동 결단', 'goal': '보관 해제와 직접 연락 수신'},
        ],
        'climax_mode': 'C_ACT',
        'climax_non_ledger_dump_plan': '구두 자백 없이 보관 잠금을 해제하고 직접 전화를 받으며 결착',
        'premortem_5checks': {
            'hook_grip': '도입 15%에서 이상 반입 물품으로 즉시 훅 생성',
            'reader_clarity': '인물과 과거 축 1개로 구도가 명료함',
            'mid_plate_shift': '초반 가설이 현장 대면을 통해 정면 전복됨',
            'climax_catharsis': '우회 수단을 끊고 직접 응답하는 절제된 행동 결착',
        },
    }, 17500, 15)
    assert any('premise_necessity' in e for e in v64_missing_pre), f'v64 missing premise_necessity must fail: {v64_missing_pre}'

    # 3. Cognitive overload (5 independent backstories) fails
    r3_errs, _ = validate_v63_seed_fields({
        'story_question': '오랜 친구 셋이 폐업한 가게에 다시 만나 무엇이 터지는가',
        'present_engine': '물건 정리 중 옛 비밀이 하나둘 드러나며 관계가 갈라진다',
        'relationship_domain': 'D3_PEER_YOUTH',
        'cognitive_load': {'independent_backstory_threads': 5},
        'physical_hubs_k34': [{'hub': '오래된 유리 진열장', 'binding': '7년 전과 현재가 겹침'}],
        'phase_trajectory': [
            {'mode': 'M1_HOOK_SETUP', 'goal': '가게 도착과 재회'},
            {'mode': 'M3_FRICTION_ESCALATION', 'goal': '처마 아래 말다툼'},
            {'mode': 'M5_CLIMAX_TURN', 'goal': '진실 폭로'},
        ],
        'climax_mode': 'C_SHOCK',
        'climax_non_ledger_dump_plan': '식당에서 앉아서 과거를 모두 털어놓고 자백으로 풀고 헤어진다',
        'premortem_4checks': {
            'hook_grip': '폐업 가게에서 셋이 마주침으로 시작함',
            'reader_clarity': '각자 사정이 서로 얽혀 진행함',
            'mid_plate_shift': '중반에 과거 사건이 언급됨',
            'climax_catharsis': '각자 갈 길을 간다',
        },
        'state_change_beats': [
            '수조 물 빼기 작업 시작',
            '어금니를 꽉 물며 민망함 느낌',
            '상자 옮기며 눈치를 봄',
            '식사 주문하며 어색해짐',
            '바짓단이 젖어 거북함을 느낌',
        ],
    }, 17500, 15)
    assert any('초반 인지 과부하' in e for e in r3_errs), f'Should catch backstory overload: {r3_errs}'
    assert any('장부 정산' in e for e in r3_errs), f'Should catch verbal ledger dump plan: {r3_errs}'
    assert any('유효 상태변화' in e for e in r3_errs), f'Should reject padded reaction/chore beats: {r3_errs}'

    # 4. Salami Rank=1 rejection
    r4 = evaluate_budget(
        17500, 'default_short_story',
        {
            'N_macro': 6, 'N_turn': 3, 'N_turn_human': 1, 'N_beats': 16, 'N_beats_rel': 7,
            'orthogonal_axes_n': 1, 'competing_desires_n': 1,
            'has_warmth_and_thorn': False, 'has_counterpart_autonomy': False,
        },
        auto_adapt=True,
    )
    assert r4['triage'] == 'UNDERLOADED'

    # 5. Match with valid complex v63 params (including D1_KIN neutral support)
    r5 = evaluate_budget(
        17500, 'default_short_story',
        {
            'N_macro': 7, 'N_turn': 4, 'N_turn_human': 3, 'N_beats': 18, 'N_beats_rel': 15,
            'orthogonal_axes_n': 3, 'competing_desires_n': 2,
            'has_warmth_and_thorn': True, 'has_counterpart_autonomy': True,
            'relationship_domain': 'D1_KIN',
        },
    )
    assert r5['triage'] == 'MATCH'

    # 6. Spacetime fragment 8th-axis validation (M3 valid, M4 with trigger valid, M4 without trigger fails, M2 under-frag fails)
    base_v63 = {
        'story_question': '오랜만에 만난 옛 동료가 왜 오늘 밤 서류를 불태우려 하는가',
        'present_engine': '자정 이전 원본 대조를 막아야 하는 현재 진행형 대치와 장소 이동이 맞물린다',
        'relationship_domain': 'D4_WORK_MENTOR',
        'cognitive_load': {'independent_backstory_threads': 1},
        'physical_hubs_k34': [{'hub': '젖은 인수인계 봉투', 'binding': '과거 은폐와 현재 검증 결단이 한 봉투에서 교차'}],
        'phase_trajectory': [
            {'mode': 'M1_HOOK_SETUP', 'genre_tone': '현실·긴장', 'goal': '봉투 발견과 첫 충돌'},
            {'mode': 'M3_FRICTION_ESCALATION', 'genre_tone': '심리전', 'goal': '서로 다른 장소에서의 추궁과 회피'},
            {'mode': 'M5_CLIMAX_TURN', 'genre_tone': '결단', 'goal': '원본 파기 저지 행동으로 결착'},
        ],
        'climax_mode': 'C_ACT',
        'climax_non_ledger_dump_plan': '긴 해명 없이 봉투를 화로 밖으로 빼내어 젖은 바닥에 펼치는 동작으로 판을 끝낸다',
        'premortem_4checks': {
            'hook_grip': '첫 문단의 타는 종이 냄새와 봉투 출현으로 즉각 호기심 형성',
            'reader_clarity': '인물 둘과 원본 대조라는 현재 목표가 15% 내 명료히 제시됨',
            'mid_plate_shift': '중반에 감추려던 서명이 상대가 아니라 화자 자신의 것임이 드러남',
            'climax_catharsis': '말이 아닌 신체 동작으로 낡은 공범 관계를 끊는 해방감',
        },
    }
    e_m3, _ = validate_v63_seed_fields({**base_v63, 'spacetime_plan': {'spatial_engine_archetype': 'M3_multistratum_weave', 'planned_true_fragments': 16}}, 17500, 15)
    assert e_m3 == [], f'Valid M3 spacetime_plan should pass: {e_m3}'
    e_m4_ok, _ = validate_v63_seed_fields({**base_v63, 'spacetime_plan': {'spatial_engine_archetype': 'M4_highstakes_chamber', 'chamber_trigger': '폭설로 산장 출입로가 막히고 새벽 첫차 전까지 경찰 도착 전 결판 필수'}}, 17500, 15)
    assert e_m4_ok == [], f'Triggered M4 spacetime_plan should pass: {e_m4_ok}'
    e_m4_bad, _ = validate_v63_seed_fields({**base_v63, 'spacetime_plan': {'spatial_engine_archetype': 'M4_highstakes_chamber', 'chamber_trigger': ''}}, 17500, 15)
    assert any('무트리거 단일밀실' in e for e in e_m4_bad), f'Untriggered M4 must fail: {e_m4_bad}'
    e_m2_low, _ = validate_v63_seed_fields({**base_v63, 'spacetime_plan': {'spatial_engine_archetype': 'M2_multiday_orbit', 'planned_true_fragments': 5}}, 17500, 15)
    assert any('시공간 단편 저분절' in e for e in e_m2_low), f'Under-fragmented M2 must fail: {e_m2_low}'

    # 7. v66 non-blocking resolution_info mirror (chain vs convergent DAG, independence_test, initiation turns; NEVER fails MATCH)
    chain_seed = {
        'version': 'v67',
        'macro_units': ['M1_시작', 'M2_조사', 'M3_추적', 'M4_방문', 'M5_결착'],
        'causal_edges': ['M1->M2', 'M2->M3', 'M3->M5'],
        'macro_coupling': {'orthogonal_axes': ['축1: 긴 설명 문자열 테스트입니다', '축2: 두 번째 문자열 테스트입니다']},
        'present_irreversible_turns': [
            {'id': 'T1', 'kind': 'human', 'desc': '전원 코드를 제 손으로 뽑아 버린다'},
            {'id': 'T2', 'kind': 'human', 'desc': '바닥까지 밤새 파헤치기로 결심한다'},
            {'id': 'T3', 'kind': 'human', 'desc': '숨은 문서를 맞춰 보며 가족사를 뒤집어 받아들인다'},
            {'id': 'T4', 'kind': 'human', 'desc': '시청 대장 조회에 나서기로 결단한다'},
        ],
    }
    ri_chain = analyze_resolution_info(chain_seed, 5)
    assert ri_chain['non_blocking'] is True
    assert ri_chain['zero_notes_not_required'] is True
    assert ri_chain['axis_independence']['has_independence_test'] is False
    assert ri_chain['causal_topology']['topology_kind'] == '약결합 체인형'
    assert ri_chain['causal_topology']['isolated_macro_nodes'] == ['M4']
    assert ri_chain['turn_composition']['initiation_commit_turns'] == 3
    assert len(ri_chain['notes']) >= 3

    pure_chain_info = analyze_resolution_info({
        'version': 'v67',
        'macro_units': ['M1_a', 'M2_b', 'M3_c', 'M4_d'],
        'causal_edges': ['M1->M2', 'M2->M3', 'M3->M4'],
        'macro_coupling': {'independence_test': '의도적 단일 축 집중형: 1대1 심리전 긴장에 집중하기 위해 외부 B-플롯을 두지 않음.'},
        'present_irreversible_turns': [
            {'id': 'T1', 'kind': 'human', 'desc': '상대의 압박을 거절하고 현장으로 직행한다'},
            {'id': 'T2', 'kind': 'human', 'desc': '결정적 증거로 기존 가설이 정면 전복된다'},
        ],
    }, 3)
    assert pure_chain_info['causal_topology']['topology_kind'] == '직렬 체인형(장거리·합류 0)'
    assert pure_chain_info['axis_independence']['has_independence_test'] is True
    assert pure_chain_info['axis_independence']['intentional_single_axis'] is True
    assert pure_chain_info['turn_composition']['initiation_commit_turns'] == 0

    convergent_info = analyze_resolution_info({
        'version': 'v67',
        'macro_units': ['M1_발단', 'M2_추적', 'M3_생활압박', 'M4_외부압박', 'M5_현장전복', 'M6_결단'],
        'causal_edges': ['M1->M2', 'M1->M3', 'M2->M5', 'M3->M6', 'M4->M5', 'M4->M6', 'M5->M6'],
        'macro_coupling': {'independence_test': '진실이 밝혀져도 금전 유혹과 인사 압박은 자동 해소되지 않고 오히려 충돌한다.'},
        'present_irreversible_turns': [
            {'id': 'T1', 'kind': 'human', 'desc': '거액 유증 통보로 더는 방관자로 남지 못하게 만든다'},
            {'id': 'T2', 'kind': 'human', 'desc': '상대의 압박을 거절하고 현장 작업실로 향한다'},
            {'id': 'T3', 'kind': 'human', 'desc': '통로 차단 뒤의 진실을 확인하고 인식이 전복된다'},
            {'id': 'T4', 'kind': 'human', 'desc': '포기서에 도장을 찍고 데스크 지시를 거슬러 송고한다'},
        ],
    }, 5)
    assert convergent_info['causal_topology']['topology_kind'] == '다중 합류망'
    assert convergent_info['causal_topology']['convergent_nodes'] == ['M5', 'M6']
    assert convergent_info['causal_topology']['isolated_macro_nodes'] == []
    assert convergent_info['turn_composition']['initiation_commit_turns'] == 0
    assert convergent_info['notes'] == []

    # Verify resolution_info NEVER breaks triage == MATCH
    r7 = evaluate_budget(
        17500, 'default_short_story',
        {
            'N_macro': 7, 'N_turn': 4, 'N_turn_human': 3, 'N_beats': 18, 'N_beats_rel': 15,
            'orthogonal_axes_n': 2, 'competing_desires_n': 2,
            'has_warmth_and_thorn': True, 'has_counterpart_autonomy': True,
            'relationship_domain': 'D1_KIN',
            'resolution_info': ri_chain,
        },
    )
    assert r7['triage'] == 'MATCH' and r7['resolution_info']['non_blocking'] is True

    # 8. Stage 1 / Stage 3 parity check + v68 focalizer_stake_or_bias, E2/E3 trajectory, PLOT_GIVEN inviolability & 122-work scaling
    p_bad = validate_stage3_parity_fields({'present_stake': '짧음'})
    assert any('focalizer_stake_or_bias' in e for e in p_bad) and any('focalizer_role' in e for e in p_bad)
    p_ok = validate_stage3_parity_fields({
        'present_stake': '금요일 자정 마감 전까지 진실과 생계 사이 결단이 걸려 있다',
        'focalizer_role': 'V5_2',
        'focalizer_stake_or_bias': '관찰자 위치의 업무 마감 압박과 현장 문맥을 표준 규격으로만 해석하는 편향',
        'trajectory_engine': 'E2_CONTINGENT_DRIFT',
        'cumulative_drift_arc': '하루 동안의 이동과 낯선 타자들의 엇박자가 겹치며 초반의 체념이 다른 정서 지점으로 이동한다',
        'research_mode': 'R_backdrop',
        'macro_coupling': {'primary_engine': 'a', 'secondary_engine': 'b', 'coupling_mode': 'c'},
        'emotion_distance_plan': {'d0_core_max': 9, 'd1_relational_sources': ['a', 'b', 'c'], 'd2_peripheral_anchors': ['x', 'y']},
    })
    assert p_ok == [], p_ok

    # 9. v68 PLOT_GIVEN inviolability (never forces unauthorized plot additions on lower-turn user plot)
    r9_plot = evaluate_budget(
        17500, 'default_short_story',
        {
            'input_mode': 'PLOT_GIVEN',
            'trajectory_engine': 'E2_CONTINGENT_DRIFT',
            'N_macro': 4, 'N_turn': 2, 'N_turn_human': 1, 'N_beats': 10, 'N_beats_rel': 8,
            'orthogonal_axes_n': 1, 'competing_desires_n': 2,
            'has_warmth_and_thorn': True, 'has_counterpart_autonomy': True,
        },
    )
    assert r9_plot['triage'] == 'MATCH' and r9_plot['input_mode'] == 'PLOT_GIVEN'
    assert len(r9_plot.get('plot_given_advisories', [])) >= 1
    assert r9_plot['plot_length_recommendation_needed'] is True
    assert len(r9_plot.get('plot_given_choices', [])) == 4
    assert r9_plot['plot_given_choices'][2]['mode'] == 'ai_expand_plot_to_PLOT_PARTIAL'

    r9_anchor = evaluate_budget(
        17500, 'default_short_story',
        {
            'input_mode': 'ANCHOR_PARTIAL',
            'trajectory_engine': 'E1_DECISION_FLIP',
            'N_macro': 7, 'N_turn': 4, 'N_turn_human': 2, 'N_beats': 18, 'N_beats_rel': 14,
            'orthogonal_axes_n': 2, 'competing_desires_n': 2,
            'has_warmth_and_thorn': True, 'has_counterpart_autonomy': True,
        },
    )
    assert r9_anchor['triage'] == 'MATCH' and r9_anchor['input_mode'] == 'ANCHOR_PARTIAL'

    # 9b. Multi-genre overlap & phase-wise genre transition (mystery -> realist drama)
    gp_shift = resolve_genre_profile({
        'genre_buckets': ['mystery_thriller_pursuit', 'realist_contemporary'],
        'phase_trajectory': [
            {'mode': 'M1_HOOK_SETUP', 'genre_tone': '미스터리·추적', 'goal': '야간 서버 접속 기록 추적'},
            {'mode': 'M3_FRICTION_ESCALATION', 'genre_tone': '심리 대치', 'goal': '당사자 대면'},
            {'mode': 'M6_AFTERMATH_IMAGE', 'genre_tone': '윤리·애도 드라마', 'goal': '조용한 송고와 여운'},
        ],
    })
    assert gp_shift['has_genre_shift'] is True
    assert gp_shift['opening_genre'] == 'mystery_thriller_pursuit'
    assert gp_shift['landing_genre'] == 'realist_contemporary'
    assert 'engine_epistemic' in gp_shift['engine_axes']
    assert gp_shift['recommended_envelopes']['detail_j40_deep_single_vs_foreshadow_pct']['recurring_foreshadow_median_pct'] >= 20.0

    # 10. v68 122-work log/power length scaling (5k micro-short, 50k novella, 180k epic novel)
    b_5k = compute_required_budget(5000)
    b_17k = compute_required_budget(17500)
    b_50k = compute_required_budget(50000)
    b_180k = compute_required_budget(180000)
    assert b_5k['independent_backstory_threads_max'] == 1
    assert b_17k['emotion_cause_caps']['d0_core_max_cap'] == 14
    assert b_17k['length_scaling_profile']['part_split_required'] is False
    assert b_50k['length_scaling_profile']['part_split_required'] is True and b_50k['length_scaling_profile']['recommended_parts'] == 2
    assert b_50k['emotion_cause_caps']['d0_core_max_cap'] >= 28
    assert b_180k['independent_backstory_threads_max'] == 10 and b_180k['length_scaling_profile']['recommended_parts'] == 9
    assert b_180k['spacetime_fragments']['max_single_frag_char_pct_cap_default'] < 10.0
    assert validate_stage3_parity_fields({
        'present_stake': '삼대에 걸친 항구 소유권과 지역 재개발 갈등이 걸려 있다',
        'focalizer_role': 'V5_2',
        'focalizer_stake_or_bias': '기록 보존과 가족 생계 사이의 장기적 긴장',
        'research_mode': 'R_backdrop',
        'midpoint_reversal': '중반 사료 발견으로 가문의 전사가 뒤집힌다',
        'macro_coupling': {'primary_engine': 'a', 'secondary_engine': 'b', 'coupling_mode': 'c'},
        'emotion_distance_plan': {'d0_core_max': 50, 'd1_relational_sources': ['a', 'b', 'c'], 'd2_peripheral_anchors': ['x', 'y']},
    }, target_L=180000) == []

    print('SELF_TEST_OK (10/10 suites passed)')
    return 0


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    ap = argparse.ArgumentParser(description='v69 분량-복잡도 예산(122편 로그 스케일링) · 입력모드(SEED_OPEN/PLOT_GIVEN) · 3대 궤적 · 비차단 구조 거울(INFO) 진단')
    ap.add_argument('--target-length', type=int, default=None, help='목표 본문 글자 수 (미지정 시 단편 디폴트 17,500)')
    ap.add_argument('--manuscript-pages', type=int, default=None, help='200자 원고지 매수 기준 입력')
    ap.add_argument('--form', choices=list(FORM_DEFAULTS), default=None, help='작품 형식 지정')
    ap.add_argument('--macros', type=int, default=None)
    ap.add_argument('--turns', type=int, default=None)
    ap.add_argument('--turns-human', type=int, default=None)
    ap.add_argument('--beats', type=int, default=None)
    ap.add_argument('--beats-rel', type=int, default=None)
    ap.add_argument('--scenes', type=int, default=None)
    ap.add_argument('--actors', type=int, default=None)
    ap.add_argument('--input-mode', choices=list(INPUT_MODES), default='SEED_OPEN', help='0단계 사전 복잡도 추정용 입력 모드 (SEED_OPEN/ANCHOR_PARTIAL/PLOT_GIVEN/PLOT_PARTIAL)')
    ap.add_argument('--genres', default=None, help='콤마 구분 장르 버킷 (예: mystery_thriller_pursuit,realist_contemporary)')
    ap.add_argument('--auto-adapt', action='store_true')
    ap.add_argument('--input', default=None, help='00_의도명세.json 경로')
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    if args.self_test:
        sys.exit(run_self_test())

    target_L = args.target_length
    length_source = 'user_target_length' if target_L is not None else 'default_short_story'
    if target_L is None and args.manuscript_pages is not None:
        target_L = args.manuscript_pages * 200
        length_source = 'user_manuscript_pages'
    elif target_L is None and args.form is not None:
        target_L = FORM_DEFAULTS[args.form][0]
        length_source = f'user_form_{args.form}'

    c_user = None
    if args.input:
        in_L, in_src, c_user = parse_input_seed(pathlib.Path(args.input))
        if target_L is None and in_L is not None:
            target_L = in_L
            length_source = in_src
    elif any(x is not None for x in (args.macros, args.turns, args.beats)):
        if args.macros is None or args.turns is None or args.beats is None:
            ap.error('--macros, --turns, --beats must be provided together.')
        raw_cli_genres = [g.strip() for g in args.genres.split(',') if g.strip()] if args.genres else None
        c_user = {
            'input_mode': args.input_mode,
            'N_macro': args.macros,
            'N_turn': args.turns,
            'N_turn_human': args.turns_human,
            'N_beats': args.beats,
            'N_beats_rel': args.beats_rel,
            'N_scene': args.scenes,
            'N_actor': args.actors,
            'genre_profile': resolve_genre_profile({'genre_buckets': raw_cli_genres} if raw_cli_genres else None),
        }

    res = evaluate_budget(target_L, length_source, c_user, auto_adapt=args.auto_adapt)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"목표: {res['target_form']} ({res['target_length']:,}자 / 약 {res['target_manuscript_pages']}매)")
        b = res['required_budget']
        print(
            f"필요 예산: N_macro={b['N_macro']['min']}~{b['N_macro']['max']}, "
            f"N_turn={b['N_turn']['min']}~{b['N_turn']['max']}, N_beats={b['N_beats']['min']}~{b['N_beats']['max']}, "
            f"독립과거상한={b['independent_backstory_threads_max']}개"
        )
        print(f"판정: {res['triage']}")
        for r in res.get('triage_reasons', []):
            print(f"  - {r}")
        for adv in res.get('plot_given_advisories', []):
            print(f"  [줄거리-분량 안내] {adv}")
        if res.get('plot_given_choices'):
            for ch in res['plot_given_choices']:
                print(f"    ({ch['choice']}) {ch['label']}")
        gp = res.get('genre_stratified_profile')
        if isinstance(gp, dict):
            env = gp.get('recommended_envelopes', {})
            det = env.get('detail_j40_deep_single_vs_foreshadow_pct', {})
            print(
                f"장르·엔진 기준선({gp.get('genre_source')}): 장르={gp.get('active_genres')} (도입={gp.get('opening_genre')}->착지={gp.get('landing_genre')}) | "
                f"엔진={gp.get('engine_axes')} | 권장 DI={env.get('di_char_pct_target_band')}% (WARN>={env.get('di_char_pct_warn_upper')}%) | "
                f"내면={env.get('interior_para_pct_target_band')}% | 절정대사WARN>={env.get('climax_quote_pct_landing_warn_upper')}% | "
                f"디테일(단발 {det.get('single_use_median_pct')}% / 복선재등장 {det.get('recurring_foreshadow_median_pct')}%)"
            )
        ri = res.get('resolution_info')
        if isinstance(ri, dict):
            ct = ri.get('causal_topology', {})
            tc = ri.get('turn_composition', {})
            ai = ri.get('axis_independence', {})
            indep_lbl = '의도적단일축' if ai.get('intentional_single_axis') else ('있음' if ai.get('has_independence_test') else '미기재')
            print(
                f"구조 거울(참고 계기판 — 비차단, 의도된 단선·담백형이면 수정 불요): 직교반증={indep_lbl} | "
                f"인과위상={ct.get('topology_kind')} (인접 {ct.get('adjacent_chain_edges', 0)} / 장거리 {ct.get('long_range_edges', 0)} / 합류 {len(ct.get('convergent_nodes', []))}) | "
                f"착수·결심턴={tc.get('initiation_commit_turns', 0)}/{tc.get('total_turns', 0)}"
            )
            for note in ri.get('notes', []):
                print(f"  * {note}")


if __name__ == '__main__':
    main()
