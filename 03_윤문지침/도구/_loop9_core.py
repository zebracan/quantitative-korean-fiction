# -*- coding: utf-8 -*-
"""루프 9 계량 문체·풍선효과·신체어(모티프 상한)·장부·파편 통합 점검 도구.

루프 8 도구(`작업실/안티그래비티_46루프/loop8_style_and_body_check.py`)와
`ai_style_census.py`를 재사용해 루프 6~9 지표를 기성작가 38편과 한 번에 대조한다.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE
sys.path.insert(0, str(HERE))


import ai_style_census as asc  # noqa: E402
from ai_style_census import Doc  # noqa: E402
import _loop8_core as l8  # noqa: E402


# ------------------------------------------------------------------ 루프 9 신규 정규식

VERB_END_RE = re.compile(
    r'(?:다|까|냐|지|네|군|구나|나|세|오|요|어|아|여|라|마|자|죠|데|고|며|서|니|면|'
    r'거든|잖아|는데|던가|건가|는가|는지|할지|듯|만)[.?!]?$'
)
BARE_NP_EXCLUDE_TAIL = re.compile(
    r'(?:야|요|로|에|도|만|의|는|은|와|과|을|를|이|가|께|서|부터|까지|처럼|만큼|'
    r'대로|마저|조차|뿐|따위|등|밖)[.?!]?$'
)

# 루프 9 ZERO / 3인칭 ZERO (기성작가 38편 0건 또는 3인칭 0건)
L9_ZERO: dict[str, re.Pattern] = {
    # 인지 우회 풍선효과 (1인칭 1/38, 3인칭 0/23)
    'geujeya_cog': re.compile(
        r'그제야\b[^.?!]{0,40}?(?:알았|알아차|깨달|떠올|읽었|이해했|보였|들렸|짐작|눈치)'
    ),
    # 명사/사건 + 에서야/앞에서야 + 인지·행동 결단 (0/38)
    'eseoya_cog': re.compile(
        r'(?:앞에서야|나서야|뒤에야|때서야|만에야|끝에야|가장자리에서야)[^.?!]{0,35}?'
        r'(?:알았|알아차|깨달|떠올|읽었|이해했|보였|들렸|생각|발을\s*떼|짐작)'
    ),
    # ~보며/들으며 짐작했다 (0/38)
    'bomyeo_jimjak': re.compile(
        r'(?:보며|보고|들으며|듣고)\s*(?:알았|짐작했|깨달았|눈치챘)'
    ),
    # 한동안/한참 + 대꾸하지/대답하지/움직이지 않 (0/38)
    'pause_stasis': re.compile(
        r'(?:한동안|한참)\b[^.?!]{0,30}?(?:대꾸하지\s*않|대답하지\s*않|입을\s*열지\s*않|'
        r'말을\s*하지\s*않|움직이지\s*않)'
    ),
    # 한참 + 만지작거리/매만지 (0/38)
    'hancham_fiddle': re.compile(
        r'한참\b[^.?!]{0,35}?(?:만지작거리|만지작거렸|매만지|매만졌)'
    ),
    # 신체 환유: 어깨를 춤·합격 감지기 대용으로 쓰기 (0/38)
    'eokkae_synec': re.compile(
        r'어깨(?:가\s*(?:먼저\s+)?(?:가[다았는]|갔|달라져|달라지)|를\s*(?:그만큼\s*)?읽[는다었]|'
        r'를\s*보았)|(?:일로|좋아서)\s*추는\s*어깨'
    ),
    # 신체 환유: 묻는/안다는 눈(단독), 눈이 돌아오- (0/38; 눈빛·눈짓 제외)
    'nun_proxy': re.compile(r'(?:묻는|안다는)\s*눈(?![가-힣])|눈이\s*돌아오'),
    # 신체 클리셰·과잉 무대 지문 (0/38)
    'body_metaphor': re.compile(
        r'(?:아문|아물|굳은|까진)[^.?!]{0,15}근질거리|거울과\s*씨름한\s*몸|'
        r'모르는\s*몸|몸이\s*먼저\s*갔|신발\s*끈을\s*풀었다\s*맸다|마지막\s*줄에\s*손바닥을\s*대고\s*버텼'
    ),
    # 비초점 타인의 상태를 현재형 전지로 단정 (~모르는 것이다) (0/38)
    'omni_neun_geos': re.compile(
        r'[가-힣]{2,4}(?:은|는)\s+(?:아직|여전히|미처|결국)?\s*(?:모르는|알지\s*못하는|깨닫지\s*못하는)\s*것이다[.?!]?$'
    ),
    # 대칭 고어 열거: 더러는 ~고 더러는 (0/38)
    'deoreoneun': re.compile(r'더러는\s+[^.?!]{1,25}고\s+더러는'),
    # 신분증 적요 3항목 명사 파편: [성명], [N살/N년생](, [시군구]). (0/38)
    'id_triad_frag': re.compile(
        r'^[가-힣]{2,4},\s*(?:\d+년생|\d+세|(?:스무|스물|서른|마흔|쉰|예순|일흔|여든|아흔|열)[가-힣\s]*살)'
        r'(?:,\s*[가-힣]+(?:시|군|구|동|읍|면))?\.$'
    ),
    # [명사] + 수사 + 번. 지문형 파편 (0/38)
    'num_beon_frag': re.compile(r'^[가-힣]{2,6}\s+(?:한|두|세|네|다섯|여섯)\s*번\.$'),
}

# 0건 지향 주의 항목 (기성 1/38, max=1)
L9_WARN_ZERO: dict[str, re.Pattern] = {
    'nunchi_yeo': re.compile(r'(?:모르는|아는|눈치챈|알아챈|짐작한)\s*눈치였'),
    'jido_ant': re.compile(r'지도\s*않[았는을]고\s+[^.?!]{1,25}지도\s*않[았는다]|지도\s*못했고\s+[^.?!]{1,25}지도\s*못했'),
}

# 루프 9 확장 계량 지표 정규식
ORAE_HANCHAM_HANDONGAN_L9_RE = re.compile(
    r'(?:오래|한참|한동안)\b[^.?!]{0,35}?(?:바라보|바라봤|쳐다보|쳐다봤|들여다보|지켜보|응시|'
    r'시선|눈길|눈을\s*떼|생각했|생각에|말이\s*없|아무\s*말|대꾸하지\s*않|대답하지\s*않|만지작거리|만지작거렸|매만지)'
)
IND_MULTI_RE = re.compile(
    r'(?:[가-힣]+(?:다고|라고|냐고|자고),\s*[^.?!]{2,45}?(?:고|라고|냐고|자고|하면서|며)\s*(?:했|물었|말했|적었|갔)|'
    r'[가-힣]+(?:겠다|했다),\s*[^.?!]{2,40}?(?:준다|달라|하라|라),\s*[^.?!]{2,40}?(?:들여라|나간다|말라)\.)'
)
LEDGER_STRICT_RE = re.compile(
    r'(?:(?<![가-힣])(?:[일이삼사오육칠팔구십백천]+|[0-9]+)\s*만\s*원|'
    r'(?<![가-힣])(?:[일이삼사오육칠팔구십백천]{2,}|[0-9]+)\s*원(?![인자장서주본고칙])|'
    r'[0-9]+(?:\.[0-9]+)?\s*(?:배속|년생|초)|(?<![가-힣])[0-9]+:[0-9]{2}|'
    r'(?<![가-힣])(?:일|이|삼|사|오|육|칠|팔|구|십|이삼|십이|십오|이십|삼십|사십|오십|(?:열|스물|서른|마흔|쉰)\s*(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉)?)\s*초(?![리반입점침등과록라조상인])|'
    r'(?<![가-힣])(?:일|이\s+|삼|사|오|육|칠|팔|구|십|십오|이십|삼십|사십|오십|백|이백|삼백|사백|오백|스물두|백오십|열일곱|서른)\s*'
    r'(?:분(?![명리석배열단당노류위자수야])|곡(?![선조])|칸(?![막])|명(?![령단성서예품절차])))'
)

# 루프 9 기각 대조 정규식
GEOSIDA_ALL_RE = re.compile(r'\S*(?:은|는|던|을|ㄹ)\s*것이다[.?!]?$')
EUMMYEO_RE = re.compile(r'(?:았|었|였|했)으며,')
SUBJ_OPEN_RE = re.compile(r'^\s*([가-힣]{1,5}(?:은|는|이|가))\s')
NON_PERSON_SUBJ = {'그것', '이것', '저것', '여기', '거기', '저기', '오늘', '지금', '이제', '내일', '어제', '모두', '혼자', '아무', '누구', '무엇'}
LOGIC_CONN_RE = re.compile(r'^(?:그러니|그러니까|그래서|그러나|하지만|그런데|물론|다만|게다가|더구나|그래도|결국|따라서|오히려)\b')
CONTENT_STOP = {
    '있었다', '없었다', '않았다', '했다', '한다', '하였다', '되었다', '였다', '이었다', '아니었다', '같았다', '보였다', '들렸다', '모른다', '몰랐다', '알았다',
    '것', '수', '때', '그', '이', '저', '거', '말', '일', '중', '속', '위', '앞', '뒤', '옆', '안', '밖', '밑', '곳', '데', '쪽', '채', '번', '개', '명', '년', '월', '날',
    '사람', '사람들', '자신', '자기', '하나', '둘', '다시', '이미', '아직', '지금', '이제', '그리고', '하지만', '그러나', '그런데', '그래서', '그러니', '그러니까',
    '그러자', '그러다', '그러다가', '물론', '다만', '그래도', '했다가', '하고', '하며', '해서', '했던', '하는', '있는', '없는', '같은', '다른', '모든', '어떤',
    '무슨', '어느', '아무', '조금', '너무', '매우', '아주', '잘', '더', '가장', '다', '또', '만', '좀',
}

NON_PERSON_EXTRA = l8.NON_PERSON_3SYL | {
    '손동작', '손바닥', '손가락', '발바닥', '발가락', '장마철', '정신줄', '문간방',
    '강남구', '서초구', '평택시', '순천시', '김해시', '고시원', '편의점', '조명등', '이여자',
    '소나무', '대나무', '잣나무', '밤나무', '전나무', '한구석', '신구석',
}


NON_GIVEN_TAIL_V3 = {
    '했다', '하는', '하지', '하고', '했던', '해서', '해라', '하며', '해도', '해야', '할까',
    '것은', '것이', '것을', '것도', '것만', '나를', '나가', '나는', '내가', '제가', '자가',
    '사람', '사이', '시간', '생각', '마음', '얼굴', '모습', '소리', '자리', '정도', '때문',
    '여자', '남자', '아이', '엄마', '아빠', '친구', '오늘', '내일', '어제', '지금', '이제',
    '선생', '회장', '여사', '팀장', '과장', '원장', '박사', '교수', '사장', '부장', '주임',
}
TITLE_AFTER_FN_RE = re.compile(
    r'^\s*(?:선생|회장|여사|씨|원장|박사|교수|팀장|과장|부장|차장|대리|주임|사장|대표|소장|관장|실장|국장|위원|의원|판사|검사|변호사|형사|노인|선배|후배|형|언니|오빠|누나|감독|기사|반장)'
)


def full_name_once_v2(d: Doc) -> list[tuple[int, str, str]]:
    """조사뿐 아니라 호명 쉼표(,) 직후의 1회성 3음절 성명까지 함께 탐지한다."""
    text = d.full
    cands = re.findall(r'(?<![가-힣])([가-힣]{3})(?:은|는|이|가|을|를|의|와|과|에게|한테|도|,)(?![가-힣])', text)
    cnt3 = Counter(cands)
    hits = []
    for fn, c in cnt3.items():
        if c != 1 or fn[0] not in l8.SURNAMES or fn in NON_PERSON_EXTRA or fn[1:] in NON_GIVEN_TAIL_V3:
            continue
        given = fn[1:]
        gc = len(re.findall(r'(?<![가-힣])' + re.escape(given) + l8.PART + r'(?![가-힣])', text))
        if gc >= 5:
            for pi, p in enumerate(d.P, 1):
                if re.search(r'(?<![가-힣])' + re.escape(fn) + r'(?:' + l8.PART_COP + r'|,)?(?![가-힣])', p['text']):
                    hits.append((pi, f'{fn}({given}:{gc}회)', p['text'][:80]))
                    break
    return hits


def full_name_oscillation_v3(d: Doc) -> list[tuple[int, str, str]]:
    """서술 지문 내에서 성+이름을 2~4회만 쓰고 이후 이름 단독(>=10회)으로 탈락시키거나,
    동일 서술 문단 안에서 직함 없이 성+이름과 이름 단독을 오락가락 혼용하는 패턴(예: 한세준->세준, 박미경<->미경)을 탐지한다.
    """
    fn_bare_cnt: Counter[str] = Counter()
    fn_titled_cnt: Counter[str] = Counter()
    fn_paras: dict[str, list[int]] = {}
    for pi, p in enumerate(d.P, 1):
        ntxt = ' '.join(p['narr'])
        if not ntxt:
            continue
        for m in re.finditer(r'(?<![가-힣])([가-힣]{3})(?:은|는|이|가|을|를|의|에|와|과|에게|한테|도|만|,|\s|$)', ntxt):
            fn = m.group(1)
            if fn[0] not in l8.SURNAMES or fn in NON_PERSON_EXTRA or fn[1:] in NON_GIVEN_TAIL_V3:
                continue
            after = ntxt[m.end(1):]
            if TITLE_AFTER_FN_RE.match(after):
                fn_titled_cnt[fn] += 1
            else:
                fn_bare_cnt[fn] += 1
                fn_paras.setdefault(fn, []).append(pi)
    hits: list[tuple[int, str, str]] = []
    narr_all = d.narr
    for fn, bc in fn_bare_cnt.items():
        if bc < 2 or fn_titled_cnt[fn] > bc:
            continue
        given = fn[1:]
        gc = len(re.findall(r'(?<![가-힣])' + re.escape(given) + r'(?:이)?(?:은|는|이|가|을|를|의|에|와|과|에게|한테|도|만)(?![가-힣])', narr_all))
        if gc < 2:
            continue
        same_p_list = []
        for pi in sorted(set(fn_paras.get(fn, []))):
            ntxt = ' '.join(d.P[pi - 1]['narr'])
            if re.search(r'(?<![가-힣])' + re.escape(given) + r'(?:이)?(?:은|는|이|가|을|를|의|에|와|과|에게|한테|도|만)(?![가-힣])', ntxt):
                same_p_list.append(pi)
        is_early_drop = (2 <= bc <= 4 and gc >= max(10, bc * 4))
        is_same_para_flip = (len(same_p_list) >= 1 and (bc + gc) >= 6)
        if is_early_drop or is_same_para_flip:
            pi0 = same_p_list[0] if same_p_list else fn_paras[fn][0]
            tag_detail = f'{fn}({bc}회)↔{given}({gc}회' + (f',동일문단P{same_p_list[:3]}' if same_p_list else '') + ')'
            hits.append((pi0, tag_detail, d.P[pi0 - 1]['text'][:80]))
    return hits


def measure_doc_l9(d: Doc) -> tuple[dict, dict, dict, dict, dict]:
    """루프 8 + ai_style_census 핵심 + 루프 9 신규 지표/ZERO/기각 대조를 통합 실측한다."""
    M, H, bcnt, q_sum = l8.measure_doc(d)
    M_asc, H_asc = asc.measure(d)

    nc = max(1, d.narr_chars)
    fc = max(1, d.full_chars)
    p10k_n = lambda c: round(10000 * c / nc, 3)
    p10k_f = lambda c: round(10000 * c / fc, 3)

    narr_ps = [(pi, s.strip()) for pi, p in enumerate(d.P, 1) for k, s in p['all'] if k == 'n' and s.strip()]
    narr_sents_only = [s for _, s in narr_ps]
    nn = max(1, len(narr_ps))

    # full_name_once_v2 및 성명<->이름 다회 탈락·혼용 진동(v3) 보강
    fn_v2 = full_name_once_v2(d)
    fn_osc_v3 = full_name_oscillation_v3(d)
    H['full_name_once_v2'] = fn_v2
    H['full_name_osc_v3'] = fn_osc_v3
    M['full_name_once_v2_cnt'] = len(fn_v2)
    M['full_name_osc_v3_cnt'] = len(fn_osc_v3)

    # ai_style_census 연동 과밀 지표
    for k in ('k_hands_eyes_10k', 'clock_10k', 'prop_action_10k', 'pal_noun_10k', 'measure_verbs_10k', 'conj_hajiman_100s', 'dup_para_cnt'):
        M[k] = M_asc[k]
    for hk in ('k_hands_eyes', 'clock', 'prop_action', 'pal_noun', 'measure_verbs', 'conj_hajiman'):
        resolved = []
        for tok, sent in H_asc.get(hk, []):
            pi_hit = next((pi for pi, p in enumerate(d.P, 1) if sent in p['text']), 0)
            resolved.append((pi_hit, tok, sent))
        H[f'asc_{hk}'] = resolved

    # 신체어 --motif 통합 밀도(상위 1·상위 3·전체)
    body_rates = sorted((p10k_f(c), w, c) for w, c in bcnt.items() if c > 0)
    M['top1_body_10k'] = body_rates[-1][0] if body_rates else 0.0
    M['top3_body_10k'] = round(sum(r for r, _, _ in body_rates[-3:]), 3)
    M['all_body_10k'] = p10k_f(sum(bcnt.values()))

    # 루프 9 확장 계량 지표
    l9_pause = [(pi, m.group(0), s) for pi, s in narr_ps for m in ORAE_HANCHAM_HANDONGAN_L9_RE.finditer(s)]
    H['orae_hancham_handongan_l9'] = l9_pause
    M['orae_hancham_handongan_l9_10k'] = p10k_n(len(l9_pause))

    iq_hits = [(pi, m.group(0)[:24], s) for pi, s in narr_ps for m in IND_MULTI_RE.finditer(s)]
    H['ind_multi'] = iq_hits
    M['ind_multi_10k'] = p10k_n(len(iq_hits))

    ldg_hits = [(pi, m.group(0), s) for pi, s in narr_ps for m in LEDGER_STRICT_RE.finditer(s)]
    H['ledger_strict'] = ldg_hits
    M['ledger_strict_10k'] = p10k_n(len(ldg_hits))

    # 루프 9 ZERO 및 0건 지향 경고
    FRAG_ONLY_KEYS = {'id_triad_frag', 'num_beon_frag'}
    for k, pat in L9_ZERO.items():
        hits = []
        for pi, s in narr_ps:
            if k in FRAG_ONLY_KEYS and (not s.endswith('.') or VERB_END_RE.search(s)):
                continue
            for m in pat.finditer(s):
                hits.append((pi, m.group(0), s))
        H['l9z_' + k] = hits
        M['l9z_' + k + '_cnt'] = len(hits)

    for k, pat in L9_WARN_ZERO.items():
        hits = [(pi, m.group(0), s) for pi, s in narr_ps for m in pat.finditer(s)]
        H['l9w_' + k] = hits
        M['l9w_' + k + '_cnt'] = len(hits)

    # 루프 9 기각 대조 지표
    M['geosida_all_10k'] = p10k_n(sum(1 for s in narr_sents_only if GEOSIDA_ALL_RE.search(s)))
    nq_ng = [s for s in narr_sents_only if re.search(r'[가-힣](?:는|은)\s*것이다[.?!]?$', s) and not re.search(r'(?:다는|라는|냐는|자는)\s*것이다[.?!]?$', s)]
    M['nonquote_neun_geos_10k'] = p10k_n(len(nq_ng))

    frags = [s for s in narr_sents_only if re.search(r'[.?!]$', s) and not VERB_END_RE.search(s)]
    bare_np = [s for s in frags if s.endswith('.') and not BARE_NP_EXCLUDE_TAIL.search(s) and not s.startswith(("'", '‘', '-'))]
    comma_np = [s for s in frags if ',' in s and not s.startswith(("'", '‘', '-'))]
    triple_np = [s for s in comma_np if re.match(r'^[^,]+,\s*[^,]+,\s*[^,]+\.$', s)]
    M['bare_noun_frag_10k'] = p10k_n(len(bare_np))
    M['comma_np_frag_10k'] = p10k_n(len(comma_np))
    M['triple_np_frag_cnt'] = len(triple_np)

    M['eummyeo_10k'] = p10k_n(sum(1 for s in narr_sents_only if EUMMYEO_RE.search(s)))

    subj_open = sum(1 for s in narr_sents_only if (m := SUBJ_OPEN_RE.match(s)) and m.group(1)[:-1] not in NON_PERSON_SUBJ)
    M['subj_open_pct'] = round(subj_open * 100.0 / nn, 3)

    narr_paras = [p for p in d.P if any(k == 'n' for k, _ in p['all'])]
    multi_conn = sum(1 for p in narr_paras if sum(1 for k, s in p['all'] if k == 'n' and LOGIC_CONN_RE.match(s.strip())) >= 2)
    M['multi_conn_para_pct'] = round(multi_conn * 100.0 / max(1, len(narr_paras)), 3)

    stop_subj = {'이미', '잠시', '먼저', '오늘', '다시', '아직', '지금', '결국', '많이', '없이', '같이', '멀리', '빨리', '홀로', '이내', '문득', '모두', '그만', '어느새', '갑자기', '마침'}
    c_same = 0
    for p in d.P:
        prev = None
        for k, s in p['all']:
            if k != 'n':
                continue
            m = SUBJ_OPEN_RE.match(s.strip())
            cur = m.group(1) if m and m.group(1)[:-1] not in stop_subj else None
            if cur and prev and cur[:-1] == prev[:-1]:
                c_same += 1
            prev = cur
    M['consec_same_subj_100s'] = round(c_same * 100.0 / nn, 3)

    stems = [re.sub(r'(?:은|는|이|가|을|를|의|에|에서|으로|로|과|와|도|만|부터|까지|처럼|에는|에도|까지도|에만|이라|라고)$', '', w)
             for w in re.findall(r'[가-힣]{2,}', d.full)]
    content = [w for w in stems if len(w) >= 2 and w not in CONTENT_STOP and not re.search(r'(?:었다|았다|였다|했다|겠다|인다|는다|란다|다가|면서|더니|는데|지만|아서|어서|려고|도록|으며|고서)$', w)]
    top15 = sum(c for _, c in Counter(content).most_common(15))
    M['top15_content_pct'] = round(top15 * 100.0 / max(1, len(content)), 3)

    return M, H, bcnt, q_sum, M_asc


def build_reference_l9(ref_dir: Path) -> dict:
    works = sorted(ref_dir.rglob('*.md'))
    rows = []
    for w in works:
        d = Doc(w)
        M, _, _, _, _ = measure_doc_l9(d)
        rows.append({'work': f'{w.parent.name}/{w.stem}', 'person': M['person'], 'M': M})
    keys = sorted({k for r in rows for k in r['M'] if isinstance(r['M'][k], (int, float))})
    stats = {}
    for k in keys:
        for grp, sel in (('all', rows), ('1p', [r for r in rows if r['person'] == 1]), ('3p', [r for r in rows if r['person'] == 3])):
            vals = [float(r['M'][k]) for r in sel if k in r['M']]
            if vals:
                stats.setdefault(k, {})[grp] = l8.summarize(vals)
    return {'n_works': len(rows), 'person_split': {'1p': sum(r['person'] == 1 for r in rows), '3p': sum(r['person'] == 3 for r in rows)}, 'works': rows, 'stats': stats}


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description='루프 9 계량 문체·풍선효과·신체어·장부 통합 점검')
    ap.add_argument('files', nargs='*', help='점검할 원고 파일(.txt/.md)')
    ap.add_argument('--ref', default=str(ROOT / '기성작가'), help='기성작가 38편 폴더')
    ap.add_argument('--motif', default='', help='소재/소품 신체어 예외(쉼표 구분)')
    ap.add_argument('--body-table', action='store_true', help='신체어 62종 전체 분포표 출력')
    ap.add_argument('--dump-hits', action='store_true', help='적중 문단·문장 상세 덤프')
    ap.add_argument('--out', default='', help='결과 저장 경로')
    args = ap.parse_args()

    motifs = {m.strip() for m in args.motif.split(',') if m.strip()}
    ref = build_reference_l9(Path(args.ref))
    st = ref['stats']

    lines: list[str] = []
    lines.append(f'# 루프 9 계량 문체·풍선효과·신체어·장부 통합 점검 결과 (기준: 기성작가 {ref["n_works"]}편, 1인칭 {ref["person_split"]["1p"]} / 3인칭 {ref["person_split"]["3p"]})')
    if motifs:
        lines.append(f'- 소재 신체어 예외(--motif): {", ".join(sorted(motifs))} (단, 단일 6.0↑·기성 max 2배↑ 또는 top3/all 합 초과 시 경고)')
    lines.append('')

    # 루프 6~8 지표 + 루프 9 신규 지표
    quant_metrics = [
        # L6~L8 핵심 계량
        ('cleft_time_10k', '[L6] 시간 분열문 (~것은 … 시각/때였다)', 'zero_excess'),
        ('sent_end_aratda_10k', '[L6] 문말 "알았다."', 'excess'),
        ('got_aratda_10k', '[L6] 명사절+알았다', 'excess'),
        ('sent_end_gieokhaetda_10k', '[L6] 문말 "기억했다."', 'excess'),
        ('orae_boatda_10k', '[L6] 오래 + 시선동사', 'excess'),
        ('orae_hancham_gaze_think_10k', '[L6] 오래/한참 + 시선·생각·자세', 'excess'),
        ('sent_init_daman_100s', '[L6] 문두 "다만"', 'excess'),
        ('sent_init_geuraedo_100s', '[L6] 문두 "그래도"', 'excess'),
        ('daneun_geosida_10k', '[L6] ~다는/라는 것이다/이었다.', 'excess'),
        ('heori_suk_gup_10k', '[L6] 허리를 굽히-/숙이-', 'excess'),
        ('bare_son_10k', '[L6] 단독 "손" (과소 소거 감시)', 'floor'),
        ('know_evasion_10k', '[L7] 인지 우회·이중부정', 'excess'),
        ('handongan_gaze_silence_10k', '[L7] 한동안 + 시선·침묵', 'excess'),
        ('orae_hancham_handongan_10k', '[L7] 오래/한참/한동안 + 시선·생각·침묵', 'excess'),
        ('expl_geos_ieotda_10k', '[L7] 설명형 문말 (~만든/된/한 것이었다.)', 'excess'),
        ('cheoreom_speech_tag_10k', '[L7] 혼잣말처럼/농담처럼 + 발화동사', 'excess'),
        ('postposed_frag_10k', '[L7] 후치 수식·보조사 파편', 'excess'),
        ('sent_init_gedaga_100s', '[L7] 서술 문두 "게다가"', 'excess'),
        ('sent_init_geureoda_100s', '[L7] 서술 문두 "그러다/그러다가"', 'excess'),
        ('q_eulkka_10k', '[L8] 서술 의문문 -을까/-ㄹ까/-것일까?', 'excess'),
        ('q_wh_eulkka_10k', '[L8] 의문사 + ~ -을까?', 'excess'),
        ('household_jip_10k', '[L8] 가구 수 "N 집"', 'excess'),
        ('complex_hangul_num_10k', '[L8] 비어림 3~4자리 복합 한글 수사', 'excess'),
        ('saram_copula_10k', '[L8] 인물 규정 코퓰러 (~사람이었다)', 'excess'),
        ('narr_ge_doenda_10k', '[L8] 서술 문말 ~게 된다.', 'excess'),
        ('seuda_full_10k', '[L8] "세우다" 전체 출현', 'excess'),
        ('hal_suneun_eop_10k', '[L8] 서술 문말 ~할 수는 없었다.', 'excess'),
        # L9 신규 + ai_style_census 연동 과밀 지표
        ('k_hands_eyes_10k', '[L9·ai_style] 손·눈 세부 부위 복합어 합계', 'excess'),
        ('clock_10k', '[L9·ai_style] 구체 시각 표현 (N시 N분·00:00)', 'excess'),
        ('top1_body_10k', '[L9] --motif 포함 최빈 1개 신체어 상한', 'excess'),
        ('top3_body_10k', '[L9] --motif 포함 최빈 3개 신체어 합 상한', 'excess'),
        ('all_body_10k', '[L9] --motif 포함 신체어 62종 총합 상한', 'excess'),
        ('orae_hancham_handongan_l9_10k', '[L9] 오래/한참/한동안 + 시선·침묵·만지작 확장', 'excess'),
        ('ind_multi_10k', '[L9] 무따옴표 2~3절 연쇄 간접화법 (~다고, ~다고 했다)', 'excess'),
        ('ledger_strict_10k', '[L9] 장부형 금액·정확 초/분·배속·다자리 단위 과밀', 'excess_p90_note'),
        ('prop_action_10k', '[L9·ai_style] 소품 조작 동사(내밀/꺼내/놓)', 'excess'),
        ('pal_noun_10k', '[L9·ai_style] 팔(신체/금액 동형 포함) 빈도 주의', 'excess'),
        ('measure_verbs_10k', '[L9·ai_style] 시지각/계량 동사(훑/적혀/긋)', 'excess'),
        ('conj_hajiman_100s', '[L9·ai_style] 문두 "하지만"', 'excess'),
    ]

    l9_controls = [
        ('geosida_all_10k', '[L9 기각 대조] 서술 문말 -을/는/던 것이다 전체', 'control'),
        ('nonquote_neun_geos_10k', '[L9 기각 대조] 비인용 ~는/은 것이다 전체', 'control'),
        ('bare_noun_frag_10k', '[L9 기각 대조] 조사 없는 체언 마침 파편 전체', 'control'),
        ('comma_np_frag_10k', '[L9 기각 대조] 쉼표 포함 명사구 파편 전체', 'control'),
        ('triple_np_frag_cnt', '[L9 기각 대조] 쉼표 3항 명사 나열 파편 전체(건수)', 'control'),
        ('eummyeo_10k', '[L9 기각 대조] 연결어미 -(았/었)으며,', 'control'),
        ('subj_open_pct', '[L9 기각 대조] 문두 인물/대명사 주어 개시율(%)', 'control'),
        ('multi_conn_para_pct', '[L9 기각 대조] 문단 내 논리접속어 2개+ 비율(%)', 'control'),
        ('consec_same_subj_100s', '[L9 기각 대조] 인접 문장 동일 주어 문두(/100s)', 'control'),
        ('top15_content_pct', '[L9 기각 대조] 상위 15개 내용어 점유율(%)', 'control'),
        ('pron_geu_subj_10k', '[L6 기각 대조] 3인칭 주어 "그"', 'control'),
    ]

    zero_specs = (
        [(k, f'L6:{k}', 'strict') for k in l8.L6_ZERO]
        + [('l7z_' + k, f'L7:{k}', 'strict') for k in l8.L7_ZERO]
        + [('l8z_' + k, f'L8:{k}', 'strict') for k in l8.L8_ZERO]
        + [(k, f'L6:{k}', 'strict') for k in l8.BODY_DEFECT_PATS]
        + [('l9z_' + k, f'L9:{k}', 'pov3_strict' if k == 'geujeya_cog' else 'strict') for k in L9_ZERO]
        + [('l9w_' + k, f'L9w:{k}', 'warn1') for k in L9_WARN_ZERO]
        + [('full_name_once_v2', 'L9:full_name_once_v2', 'warn_name')]
    )

    lines.append('## 1. 기성작가 38편 기준 분포 (루프 6~9 통합)')
    for k, lbl, _ in quant_metrics + l9_controls:
        lines.append(f'- `{k}` ({lbl}): {l8.fmt_stat(st[k]["all"])}')
    lines.append('')
    lines.append('### 1-2. 기성작가 38편 ZERO / 신체 결함 / 루프 9 신규 ZERO 실측')
    for mk, lbl, _ in zero_specs:
        s = st[mk + '_cnt']['all']
        extra = f' | 3p df={st[mk+"_cnt"]["3p"]["df"]}/{st[mk+"_cnt"]["3p"]["n"]}' if lbl == 'L9:geujeya_cog' else ''
        lines.append(f'- `{lbl}`: df={s["df"]}/{s["n"]} mean={s["mean"]:.2f} max={s["max"]:.0f}{extra}')
    lines.append('')

    if args.body_table:
        lines.append('### 1-3. 기성작가 38편 신체어 62종 분포 (10k full)')
        for w in l8.BODY_WORDS:
            lines.append(f'- `{w}`: {l8.fmt_stat(st[f"body_{w}_10k"]["all"])}')
        lines.append('')

    for fp in args.files:
        p = Path(fp) if Path(fp).is_absolute() else ROOT / fp
        d = Doc(p)
        M, H, bcnt, q_sum, _ = measure_doc_l9(d)
        lines.append('=' * 72)
        lines.append(
            f'## 원고: {p.name} ({M["person"]}인칭, 서술 {M["narr_chars"]}자, '
            f'전체 {M["full_chars"]}자, 문단 {M["n_paras"]}, 서술문장 {M["n_narr_sents"]})'
        )
        lines.append('### [루프 6~9 계량 지표 판정]')
        for k, lbl, mode in quant_metrics + l9_controls:
            val = float(M[k])
            s = st[k]['all']
            verdict = '참고(기각)' if mode == 'control' else '안'
            if mode == 'excess':
                if val > s['max']:
                    verdict = '초과(MAX↑)'
                elif val > s['p90']:
                    verdict = '주의(P90↑)'
            elif mode == 'excess_p90_note':
                if val > s['max']:
                    verdict = '초과(MAX↑)'
                elif val > 12.0:
                    verdict = '과밀(P90↑·37/38초과)'
                elif val > s['p90']:
                    verdict = '주의(P90↑)'
            elif mode == 'zero_excess':
                if s['df'] == 0 and val > 0:
                    verdict = '금지(인간0/38)'
                elif val > s['max']:
                    verdict = '초과(MAX↑)'
            elif mode == 'floor':
                if val < 1.0 or val < s['p10']:
                    verdict = '과소소거(P10↓·손1.0↓)'
            lines.append(f'- `{k}` ({lbl}): {val:.2f} | H P10~P90={s["p10"]:.2f}~{s["p90"]:.2f} max={s["max"]:.2f} -> **{verdict}**')

        lines.append('')
        lines.append('### [0건 지향 · 루프 6~9 ZERO · 신체 결함 · 성명 꼬리표]')
        for mk, lbl, mode in zero_specs:
            cnt = int(M[mk + '_cnt'])
            hs = st[mk + '_cnt']['all']
            if mode == 'pov3_strict' and M['person'] == 3:
                s3 = st[mk + '_cnt']['3p']
                flag = 'PASS' if cnt == 0 else f'FIX(3p 0/{s3["n"]})'
            elif mode == 'warn1':
                flag = 'PASS' if cnt == 0 else ('WARN(1건지향)' if cnt <= hs['max'] else 'FIX')
            elif mode == 'warn_name':
                flag = 'PASS' if cnt <= hs['max'] else 'FIX'
                if cnt > 0:
                    flag += '/정성확인'
            else:
                flag = 'PASS' if cnt <= hs['max'] and (hs['df'] > 0 or cnt == 0) else 'FIX'
            lines.append(f'- `{lbl}`: **{cnt}건** (H df={hs["df"]}/{hs["n"]} max={hs["max"]:.0f}) [{flag}]')
            for pi, tok, sent in H.get(mk, [])[:15]:
                lines.append(f'    P{pi} [{tok}] {sent[:90]}')

        lines.append('')
        lines.append('### [루프 8 서술 의문문 어미·통사 유형 분포]')
        share_flag = '편중(50%↑)' if q_sum['total_pure_q'] >= 3 and q_sum['eulkka_share_pct'] > 50.0 else '분산'
        lines.append(f'- 순수 서술/자유간접 `?` 문장: **{q_sum["total_pure_q"]}문장**, `-을까/-것일까` 점유율 **{q_sum["eulkka_share_pct"]}%** [{share_flag}]')
        lines.append(f'- 어미 유형 분포: {q_sum["subtypes"]}')
        lines.append(f'- 마침표(`.`) 내적 자문: {q_sum["decl_q"]}')

        lines.append('')
        lines.append('### [신체어 출현 요약 (--motif 상한 감시 포함)]')
        t1_max = st['top1_body_10k']['all']['max']
        t3_max = st['top3_body_10k']['all']['max']
        al_max = st['all_body_10k']['all']['max']
        lines.append(
            f'- 합계 요약: 최빈 1종 {M["top1_body_10k"]:.2f}/10k (H max {t1_max:.2f}), '
            f'상위 3종 합 {M["top3_body_10k"]:.2f}/10k (H max {t3_max:.2f}), '
            f'62종 총합 {M["all_body_10k"]:.2f}/10k (H max {al_max:.2f})'
        )
        present = [(bcnt[w], w, float(M[f'body_{w}_10k'])) for w in l8.BODY_WORDS if bcnt[w] > 0]
        for c, w, r in sorted(present, reverse=True):
            s = st[f'body_{w}_10k']['all']
            status = '안'
            if w in motifs:
                motif_cap = max(6.0, s['max'] * 2.0)
                if r > motif_cap:
                    status = '소재예외 과밀(--motif 상한↑)'
                else:
                    status = '소재예외(--motif)'
            elif r > s['max'] or (s['p90'] > 0 and r > max(2.0, s['p90'] * 1.5)) or (s['p90'] == 0 and c >= 2):
                status = '과다점검'
            elif r < s['p10']:
                status = 'P10↓'
            lines.append(f'- `{w}`: {c}회 ({r:.2f}/10k) | H P10~P90={s["p10"]:.2f}~{s["p90"]:.2f} max={s["max"]:.2f} [{status}]')

        if args.dump_hits:
            lines.append('')
            lines.append('### [적중 문단 상세 덤프 (루프 9 신규 및 주요 초과)]')
            dump_keys = (
                ['l9z_' + k for k in L9_ZERO]
                + ['l9w_' + k for k in L9_WARN_ZERO]
                + ['ind_multi', 'ledger_strict', 'asc_k_hands_eyes', 'asc_clock']
                + ['full_name_once_v2']
            )
            for k in dump_keys:
                if H.get(k):
                    lines.append(f'* {k} ({len(H[k])}건):')
                    for pi, tok, sent in H[k]:
                        lines.append(f'  - P{pi} [{tok}] {sent}')
        lines.append('')

    out_txt = '\n'.join(lines)
    print(out_txt)
    if args.out:
        op = Path(args.out) if Path(args.out).is_absolute() else ROOT / args.out
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(out_txt + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
