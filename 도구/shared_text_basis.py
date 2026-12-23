# -*- coding: utf-8 -*-
"""shared_text_basis.py: 계량문학론 v51 공용 텍스트 기저 변인 추출기 및 결합 지표 산출기 (표준 라이브러리 전용).

단일 지침용 0/1 스위치 없이 4대 공용 텍스트 기저를 단일 패스로 추출한 뒤,
문제 1(인물 입체성 서술 보증), 문제 2(세계관/설정 토스 문답·원천 직설 복붙), 문제 3(핵심 설정/규칙 명칭의 내부자 대사 노출)을
동일한 기저 변인의 대수·통계 결합으로 산출한다.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True

SUP_RX = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹¹²³⁴⁵⁶⁷⁸⁹⁰]+[⁾\)]?")
SENT_RX = re.compile(r".+?(?:[.?!…]+(?=\s|$)|$)", re.S)
HANGUL_ALNUM_RX = re.compile(r"[가-힣A-Za-z0-9]")
HANGUL_TOK_RX = re.compile(r"[가-힣A-Za-z0-9]{2,}")
SUFFIX_RX = re.compile(
    r"(?:에서|에게|한테|으로|까지|부터|처럼|보다|하고|이라|였다|했다|하는|하게|하며|하던|란|라는|에는|에도|만의|들의|[은는이가을를에로과와의도만던한])$"
)

STOP_STEMS = frozenset({
    "그리고", "그러나", "하지만", "그래서", "그런데", "그것은", "이것은", "저것은", "자신", "사람", "사람들",
    "시간", "정도", "때문", "모습", "생각", "마음", "이야기", "소리", "얼굴", "고개", "목소리", "표정", "시선",
    "기분", "느낌", "문제", "사실", "이유", "경우", "방법", "결과", "상태", "상황", "세계", "세상", "여자",
    "남자", "아이", "엄마", "아빠", "친구", "오늘", "내일", "어제", "지금", "이제", "다시", "그저", "이미",
    "아직", "조금", "한번", "결국", "혼자", "서로", "함께", "갑자기", "잠시", "잠깐", "한참", "조용히",
    "천천히", "정말", "진짜", "아주", "너무", "매우", "계속", "자꾸", "마치", "바로", "겨우", "다만",
    "오히려", "역시", "물론", "그때", "여기", "거기", "저기", "이쪽", "그쪽", "모든", "다른", "같은",
    "있는", "없는", "있었", "없었", "하였다", "되었다", "말했", "물었", "대답", "보였", "않았", "모르",
    "알았", "앞에", "뒤에", "위에", "아래", "옆에", "안에", "밖에", "사이", "가운데", "하나", "둘", "셋",
    "우리", "그녀", "누구", "무엇", "어디", "언제", "어떻", "어느", "무슨", "어떤", "그렇게", "이렇게",
    "그러", "이러", "저러", "그것", "이것", "단편", "소설", "작품", "글을", "작성", "권장", "분량",
})

# Basis 2 & 3 Syntactic/Semantic Projectors
EV_RX = re.compile(
    r"(?:열었|닫았|눌렀|잡았|끌었|밀었|당겼|들었|내렸|던졌|앉았|일어섰|걸었|뛰었|달렸|건넸|꺼냈|넣었|적었|찍었|긋|끊었|쳐다봤|돌아봤)"
)
PE_RX = re.compile(
    r"(?:빛|어둠|소리|냄새|온도|바람|바닥|벽|천장|유리|철문|금속|종이|화면|액정|불빛|그림자|진동|젖었|차갑|뜨겁|매캐|선명|흐릿)"
)
IN_RX = re.compile(
    r"(?:생각했|느꼈|짐작|추측|판단|인정했|의심했|깨달|알았|모르겠|보였|여겼|믿었|합리적|논리|타당|의미|가설|오독|해석|증언|확증|진심|악의)"
)
AF_RX = re.compile(
    r"(?:두려|무서|불안|초조|안도|분노|화났|서러|슬프|괴로|답답|역겨|구역|소름|떨렸|막막|쓸쓸|허탈|억울|부끄)"
)
KN_RX = re.compile(
    r"(?:원칙|법칙|공리|규정|규약|절차|프로토콜|매뉴얼|알고리즘|메커니즘|물리상수|열역학|유클리드|연산|압축|모드|시스템|제도|법률|조항|"
    r"원리|이론|구조|개념화|손실압축|자기촉매|초고도|문명|원리다|공리다|원칙이다|규정이다|절차다|구조다|현상이다|법칙이다|"
    r"구배|경계층|역압력|점성|관성|운동량|층류|난류|와류|진동수|고유진동|전단층|전단|응력|유속|감육|엔트로피|임계치|임계점|"
    r"주파수|파장|진폭|계수|비례|역비례|농도|반감기|공명|확산|대류|이력\s*현상|자기\s*유지|렘수면|뇌파|근전도|안전율|임계\s*압력)"
)
HY_RX = re.compile(
    r"(?:다고\s*쳐요|라면요|거라면|다면|이었을까|을까|지도\s*몰라|것이다|셈이다|터였다|가능성|가설|추정|예언|가정|오독|각인)"
)

NEG_RX = re.compile(r"(?:지\s*않|지\s*못|아니었|아닌|없었|없이|전혀|대신|말고|않았|못했)")
COP_DEF_RX = re.compile(
    r"(?:공리다|법칙이다|원칙이다|규정이다|제도다|원리다|이론이다|정의다|구문이다|공식이었다|원칙이었다|공리였다)[.?!…]*$"
)
RULE_ORD_RX = re.compile(
    r"(?:제\s*\d+\s*(?:원칙|법칙|규칙|규정|조|항|단계|공리)|(?:\d+|일|이|삼)\s*(?:원칙|법칙|공리))"
)
Q_END_RX = re.compile(r"\?[”\"'’\s]*$")

# Problem 1 shared basis patterns
DEMEANOR_SUBJ_RX = re.compile(
    r"(?:어조|말투|태도|방식|목소리|표정|얼굴|눈빛|낯빛)[은는이가에]"
)
REHAB_LITOTES_NEG_RX = re.compile(
    r"(?:무례|폭력적|야비|강압적|협박조|협박|우쭐|조롱|비웃|악의|사사로운\s*악의|거만|오만|비열|냉소|위압|무시|조급|거칠|날카롭)[^.?!]{0,20}(?:지\s*않|않았|아니|없었|없어\s*보|전혀|대신|말고)"
)
REHAB_VIRTUE_RX = re.compile(
    r"(?:오히려|도리어|진심으로|대신|차분|합리적|정중|단단|유능|성실|침착|담백|절박|안도|예의)"
)
OTHER_SINCERITY_CERT_RX = re.compile(
    r"(?:얼굴에는\s*악의\s*대신\s*진심|진심으로\s*[^.?!]{0,35}(?:안도하고|유능한\s*관리자의\s*얼굴|믿고\s*있었으며|걱정하고\s*있었으니))"
)

# Problem 2 shared basis patterns
SOCRATIC_FEEDER_Q_RX = re.compile(
    r"^(?:그럼|그러면|그\s*[가-힣]{1,8}[은는]?|그래서|도대체|왜|누가|어떻게|무엇을?|뭘|무슨)[^?]{0,44}\?$"
)
INDIRECT_Q_PARA_RX = re.compile(
    r"(?:냐고|는지|건지|거냐고|아니냐고|무엇이냐고|왜냐고|어떻게\s*되느냐고)\s*(?:물었|되물었|반문했|맞받았|따졌|캐물었)"
)
HYPO_EXPLAIN_END_RX = re.compile(
    r"(?:거든요|니까요|잖아요|거예요|거죠|셈이죠|테니까요|쳐요|라면요|몰라요|걸까요)[.?!…]*$"
)
HYPO_CONFIRM_STAMP_RX = re.compile(
    r"(?:세웠던|말했던|품었던|들었던)\s*[^.?!]{0,35}(?:가설|추측|예감|이론|가정)[은이가]\s*[^.?!]{0,40}(?:현실로|사실로|진짜로|끔찍하게)\s*(?:확증|입증|증명|드러났|확인)"
)

# Speech register projectors (Basis 1 SP_in vs SP_out)
FORMAL_SP_RX = re.compile(
    r"(?:하십시오|습니다|ㅂ니다|습니까|하십시오|시기\s*바랍니다|프로토콜|공지|경보|안내|위탁\s*구역|인가증|개시합니다)[.?!…]*$"
)
CASUAL_SP_RX = re.compile(
    r"(?:야|어|아|지|냐|니|잖아|거든|던데|나요|어요|아요|해요|해요체|죠|응|그래|아니)[.?!…]*$"
)


def load_idf44(ref_path: Path | None = None) -> tuple[dict[str, float], float]:
    if ref_path is None:
        ref_path = Path(__file__).resolve().parents[1] / "03_윤문지침/참조통계_익명요약/idf44_anon.json"
    if ref_path.is_file():
        d = json.loads(ref_path.read_text(encoding="utf-8"))
        return d.get("idf_df_ge2", {}), float(d.get("default_idf", 3.8067))
    return {}, 3.8067


def stem_tokens(text: str) -> list[str]:
    out = []
    for tok in HANGUL_TOK_RX.findall(text):
        s = SUFFIX_RX.sub("", tok)
        if 2 <= len(s) <= 8 and s not in STOP_STEMS:
            out.append(s)
    return out


def parse_body_paras(raw_text: str) -> list[str]:
    text = raw_text.replace("\r\n", "\n")
    lines = text.split("\n")
    paras = []
    for idx, ln in enumerate(lines):
        if idx > 0 and (ln.startswith("* ") or ln.startswith("## 주")):
            break
        s = ln.strip()
        if idx == 0 and len(lines) > 2 and len(s) <= 45 and not re.search(r"[.?!…\"”]$", s):
            continue
        if not s or s in ("＊", "***", "---") or re.fullmatch(r"\d{1,2}", s):
            continue
        paras.append(SUP_RX.sub("", s))
    return paras


def split_quote_spans(p: str) -> list[tuple[str, str]]:
    out, buf, mode = [], [], "NAR"
    for c in p:
        if mode == "NAR" and c in "“\"":
            if buf:
                out.append(("NAR", "".join(buf)))
            buf, mode = [], "SP"
        elif mode == "SP" and c in "”\"":
            out.append(("SP", "".join(buf)))
            buf, mode = [], "NAR"
        else:
            buf.append(c)
    if buf:
        out.append((mode, "".join(buf)))
    return out


def split_sents(t: str) -> list[str]:
    t = t.strip()
    if not t:
        return []
    res = [m.group(0).strip() for m in SENT_RX.finditer(t)]
    return [s for s in res if HANGUL_ALNUM_RX.search(s)]


def project_info_functions(sent: str, is_sp: bool) -> dict[str, float]:
    ev = len(EV_RX.findall(sent))
    pe = len(PE_RX.findall(sent))
    ins = len(IN_RX.findall(sent))
    af = len(AF_RX.findall(sent))
    kn = len(KN_RX.findall(sent))
    hy = len(HY_RX.findall(sent))
    if is_sp and HYPO_EXPLAIN_END_RX.search(sent):
        hy += 1.0
    tot = max(1.0, float(ev + pe + ins + af + kn + hy))
    return {
        "EV": ev / tot,
        "PE": pe / tot,
        "IN": ins / tot,
        "AF": af / tot,
        "KN": kn / tot,
        "HY": hy / tot,
        "raw_KN_HY": float(kn + hy),
        "raw_EV_PE": float(ev + pe),
        "raw_IN": float(ins),
    }


def extract_shared_basis(
    raw_text: str,
    syn_json_path: Path | None = None,
    idf_map: dict[str, float] | None = None,
    default_idf: float = 3.8067,
) -> dict:
    """원고에서 4대 공용 텍스트 기저(문장/채널, 정보기능, 구문양태, 어휘 준비)를 단일 패스로 추출."""
    if idf_map is None:
        idf_map, default_idf = load_idf44()
    paras = parse_body_paras(raw_text)
    full_body = "\n\n".join(paras)
    L_tot = max(1, sum(len(p) for p in paras))

    syn_lookup: list[dict] = []
    if syn_json_path and syn_json_path.is_file():
        try:
            sdata = json.loads(syn_json_path.read_text(encoding="utf-8"))
            if isinstance(sdata, dict) and isinstance(sdata.get("units"), list):
                syn_lookup = sdata["units"]
        except Exception:
            syn_lookup = []

    units = []
    cum = 0
    syn_idx = 0
    for pidx, p in enumerate(paras, 1):
        is_emb_para = bool(re.match(r"^(?:\[|\*|※|<|─|━)", p)) or bool(
            re.search(r"(?:통지서|공고|지침서|보고서|매뉴얼|로그|제\s*\d+\s*조)", p[:40]) and "“" not in p
        )
        for span_kind, seg in split_quote_spans(p):
            sents = split_sents(seg)
            for s in sents:
                if span_kind == "SP":
                    ch = "SP_out" if FORMAL_SP_RX.search(s) else "SP_in"
                else:
                    ch = "EMB" if is_emb_para else "NAR"
                fn_vec = project_info_functions(s, span_kind == "SP")
                # Optional fusion with ground-truth syn_annotated.json when available
                if syn_idx < len(syn_lookup):
                    su = syn_lookup[syn_idx]
                    pri = str(su.get("primary_function", ""))
                    secs = [str(x) for x in su.get("secondary_functions", [])]
                    for fk in ("EV", "PE", "IN", "AF", "KN", "HY"):
                        boost = (1.0 if pri == fk else 0.0) + (0.5 if fk in secs else 0.0)
                        if boost > 0:
                            fn_vec[fk] = min(1.0, 0.5 * fn_vec[fk] + 0.5 * boost)
                    syn_idx += 1

                q_score = 1.0 if Q_END_RX.search(s) else 0.0
                nu_score = min(1.0, len(NEG_RX.findall(s)) / 2.0)
                kappa_score = 1.0 if COP_DEF_RX.search(s) else 0.0
                mid_pos = min(1.0, max(0.0, (cum + 0.5 * len(s)) / L_tot))
                units.append({
                    "pidx": pidx,
                    "text": s,
                    "len": len(s),
                    "start": cum,
                    "pos": mid_pos,
                    "channel": ch,
                    "is_sp": span_kind == "SP",
                    "fn": fn_vec,
                    "q": q_score,
                    "nu": nu_score,
                    "kappa": kappa_score,
                    "stems": stem_tokens(s),
                })
                cum += len(s) + 1

    return {
        "L": L_tot,
        "paras": paras,
        "full_body": full_body,
        "units": units,
        "idf_map": idf_map,
        "default_idf": default_idf,
    }


def lexical_tensor(basis: dict, terms: list[str], exact_substrings: bool = True) -> dict:
    """공용 어휘 시공간 분포 텐서 m(V) 산출 (문제 2 원천 프롬프트 분산과 문제 3 설정 노출 공유)."""
    L = basis["L"]
    units = basis["units"]
    idf_map = basis["idf_map"]
    def_idf = basis["default_idf"]
    clean_terms = sorted({t.strip() for t in terms if t and len(t.strip()) >= 2}, key=lambda x: -len(x))
    if not clean_terms:
        return {
            "total": 0, "density_10k": 0.0, "idf_mass_10k": 0.0,
            "pos_entropy": 0.0, "first_pos": 1.0, "q1_share": 0.0,
            "quintile_density_10k": [0.0] * 5, "max_quintile_density_10k": 0.0,
            "sp_in_cnt": 0, "sp_in_10k": 0.0, "sp_in_share": 0.0,
            "sp_all_cnt": 0, "sp_all_share": 0.0, "wiki_def_10k": 0.0,
            "max_1k_win_recall": 0.0, "max_1k_sp_recall": 0.0,
            "max_1k_cnt": 0, "max_1k_nar_cnt": 0,
        }

    if exact_substrings:
        rx = re.compile("|".join(re.escape(t) for t in clean_terms))
    else:
        rx = None

    total = 0
    sp_in_cnt = 0
    sp_all_cnt = 0
    nar_cnt = 0
    q1_cnt = 0
    bins = [0] * 5
    bin_chars = [0] * 5
    positions: list[float] = []
    idf_mass = 0.0
    wiki_weight = 0.0
    unit_hits: list[tuple[dict, list[str]]] = []

    for u in units:
        b_u = min(4, max(0, int(u["pos"] * 5)))
        bin_chars[b_u] += u["len"]
        if rx is not None:
            matches = rx.findall(u["text"])
        else:
            matches = [st for st in u["stems"] if st in clean_terms]
        if not matches:
            continue
        c = len(matches)
        total += c
        unit_hits.append((u, matches))
        for m_tok in matches:
            s_tok = SUFFIX_RX.sub("", m_tok)
            w_idf = float(idf_map.get(s_tok, idf_map.get(m_tok, def_idf)))
            idf_mass += w_idf
        if u["is_sp"]:
            sp_all_cnt += c
            if u["channel"] == "SP_in":
                sp_in_cnt += c
        else:
            nar_cnt += c
        bins[b_u] += c
        if b_u == 0:
            q1_cnt += c
        positions.append(u["pos"])
        # Definitional copula coupling (Basis 2 KN x Basis 3 kappa_u)
        if not u["is_sp"] and u["kappa"] > 0 and (u["fn"]["KN"] >= 0.20 or u["fn"]["raw_KN_HY"] >= 1.0):
            wiki_weight += u["len"] * u["kappa"] * max(0.50, u["fn"]["KN"])

    # Shannon entropy over 5 narrative quintiles normalized to [0, 1]
    pos_ent = 0.0
    if total > 0:
        for bcnt in bins:
            if bcnt > 0:
                p = bcnt / total
                pos_ent -= p * math.log(p)
        pos_ent /= math.log(5.0)

    # Sliding 1000-char recall concentration across unique terms
    term_idf = {t: float(idf_map.get(SUFFIX_RX.sub("", t), idf_map.get(t, def_idf))) for t in clean_terms}
    found_terms = set()
    for _, ms in unit_hits:
        found_terms.update(ms)
    denom_idf = max(def_idf, sum(term_idf[t] for t in found_terms) if found_terms else sum(term_idf.values()))
    max_win_rec = 0.0
    max_sp_rec = 0.0
    max_1k_cnt = 0
    max_1k_nar_cnt = 0
    if found_terms:
        # Step over unit boundaries (1000-char window)
        n_u = len(units)
        for i in range(n_u):
            w_end = units[i]["start"] + 1000
            win_terms = set()
            sp_terms = set()
            win_cnt = 0
            win_nar_cnt = 0
            for j in range(i, n_u):
                if units[j]["start"] > w_end:
                    break
                uj_hits = rx.findall(units[j]["text"]) if rx is not None else [st for st in units[j]["stems"] if st in clean_terms]
                if uj_hits:
                    win_terms.update(uj_hits)
                    win_cnt += len(uj_hits)
                    if units[j]["is_sp"]:
                        sp_terms.update(uj_hits)
                    else:
                        win_nar_cnt += len(uj_hits)
            r_w = sum(term_idf[t] for t in win_terms) / denom_idf
            r_s = sum(term_idf[t] for t in sp_terms) / denom_idf
            if r_w > max_win_rec:
                max_win_rec = r_w
            if r_s > max_sp_rec:
                max_sp_rec = r_s
            if win_cnt > max_1k_cnt:
                max_1k_cnt = win_cnt
                max_1k_nar_cnt = win_nar_cnt

    q_dens_list = [round(10000.0 * bins[qi] / max(1, bin_chars[qi]), 2) for qi in range(5)]
    max_q_dens = max(q_dens_list) if q_dens_list else 0.0
    scale_10k = 10000.0 / L
    return {
        "total": total,
        "density_10k": round(total * scale_10k, 3),
        "idf_mass_10k": round(idf_mass * scale_10k, 3),
        "pos_entropy": round(pos_ent, 4),
        "first_pos": round(min(positions), 4) if positions else 1.0,
        "q1_share": round(q1_cnt / max(1, total), 4),
        "quintile_density_10k": q_dens_list,
        "max_quintile_density_10k": max_q_dens,
        "sp_in_cnt": sp_in_cnt,
        "sp_in_10k": round(sp_in_cnt * scale_10k, 3),
        "sp_in_share": round(sp_in_cnt / max(1, total), 4),
        "sp_all_cnt": sp_all_cnt,
        "sp_all_share": round(sp_all_cnt / max(1, total), 4),
        "wiki_def_10k": round(wiki_weight * scale_10k / 40.0, 3),
        "max_1k_win_recall": round(max_win_rec, 4),
        "max_1k_sp_recall": round(max_sp_rec, 4),
        "max_1k_cnt": max_1k_cnt,
        "max_1k_nar_cnt": max_1k_nar_cnt,
    }


def compute_problem_indices(
    basis: dict,
    source_prompt_text: str = "",
    premise_terms: list[str] | None = None,
    oper_terms: list[str] | None = None,
) -> dict:
    """4대 공용 텍스트 기저에서 문제 1(Phi_tell), 문제 2(Phi_exp + C_SP), 문제 3(v_prem)를 통합 산출."""
    L = basis["L"]
    units = basis["units"]
    idf_map = basis["idf_map"]
    def_idf = basis["default_idf"]
    scale_10k = 10000.0 / L

    # ------------------------------------------------------------------
    # 문제 1: 인물 입체성 서술 보증 지수 (Phi_tell: 태도명사+부정완곡+역접/진심품평 + 타인진심단정)
    # ------------------------------------------------------------------
    tell_hits = []
    tell_energy = 0.0
    narr_units = [u for u in units if not u["is_sp"] and u["channel"] == "NAR"]
    for idx, u in enumerate(narr_units):
        nxt = narr_units[idx + 1] if (idx + 1 < len(narr_units) and narr_units[idx + 1]["pidx"] == u["pidx"]) else None
        pair_txt = u["text"] + (" " + nxt["text"] if nxt else "")
        has_subj = bool(DEMEANOR_SUBJ_RX.search(u["text"]))
        has_lit_neg = bool(REHAB_LITOTES_NEG_RX.search(pair_txt))
        has_virt = bool(REHAB_VIRTUE_RX.search(pair_txt))
        has_cert = bool(OTHER_SINCERITY_CERT_RX.search(u["text"]))

        local_ev_pe = u["fn"]["raw_EV_PE"] + (nxt["fn"]["raw_EV_PE"] if nxt else 0.0)
        in_factor = max(0.5, u["fn"]["IN"] + u["kappa"] + u["nu"])
        if has_subj and has_lit_neg and has_virt:
            score_u = (1.5 * in_factor) / (1.0 + 0.35 * local_ev_pe)
            tell_energy += score_u
            tell_hits.append({"pidx": u["pidx"], "kind": "litotes_rehab", "text": pair_txt[:110], "score": round(score_u, 3)})
        elif has_cert and local_ev_pe == 0.0:
            tell_energy += 1.0
            tell_hits.append({"pidx": u["pidx"], "kind": "sincerity_cert", "text": u["text"][:110], "score": 1.0})

    # ------------------------------------------------------------------
    # 문제 2: 발화 내 원리·가설 강의 응집도(Phi_exp) & 가설 확증 도장
    # ------------------------------------------------------------------
    sp_units = [u for u in units if u["is_sp"]]
    exp_hits = []
    max_phi_exp = 0.0
    exp_chain_cnt = 0

    # Group consecutive dialogue turns (gap <= 2 paragraphs) and inspect 3-turn Q&A chains + sliding 1000-char SP windows
    for k in range(len(sp_units) - 1):
        u1 = sp_units[k]
        u2 = sp_units[k + 1]
        # Check feeder question -> explanatory conceptual answer (or previous explanatory -> feeder question -> next explanatory)
        if u2["pidx"] - u1["pidx"] <= 2 and u1["q"] > 0 and SOCRATIC_FEEDER_Q_RX.search(u1["text"]):
            # Collect multi-sentence reply burst right after u1 (within same/next 2 paragraphs)
            rep_units = [u2]
            m = k + 2
            while m < len(sp_units) and sp_units[m]["pidx"] - rep_units[-1]["pidx"] <= 1 and sp_units[m]["q"] == 0 and len(rep_units) < 6:
                if sp_units[m]["pidx"] == rep_units[-1]["pidx"]:
                    rep_units.append(sp_units[m])
                    m += 1
                else:
                    break
            rep_len = sum(x["len"] for x in rep_units)
            kn_hy_mass = sum(x["fn"]["raw_KN_HY"] for x in rep_units)
            # High-IDF domain density in reply
            rep_stems = [st for x in rep_units for st in x["stems"]]
            hi_idf_cnt = sum(1 for st in rep_stems if idf_map.get(st, def_idf) >= 2.2)
            # Must genuinely be conceptual/worldbuilding/principle exposition (KN+HY >= 2 and actual conceptual KN terms >= 1), NOT everyday quarrels!
            rep_kn = sum(x["fn"]["KN"] for x in rep_units)
            if rep_len >= 65 and kn_hy_mass >= 2.0 and rep_kn >= 0.5 and hi_idf_cnt >= 4:
                asym = min(2.0, rep_len / max(10.0, float(u1["len"])))
                phi_e = (kn_hy_mass / max(1.0, len(rep_units))) * asym * (1.0 + hi_idf_cnt / 8.0)
                if phi_e > max_phi_exp:
                    max_phi_exp = phi_e
                exp_chain_cnt += 1
                exp_hits.append({
                    "pidx": u1["pidx"],
                    "kind": "socratic_lore_qna",
                    "text": f"{u1['text']} -> {' '.join(x['text'] for x in rep_units)[:90]}",
                    "phi": round(phi_e, 3),
                })

    # Also check alternating [indirect question narration para -> long direct explanatory lecture para] (socratic_alt_n)
    socratic_alt_hits = []
    paras_all = basis["paras"]
    for idx_p in range(len(paras_all) - 1):
        p_prev = paras_all[idx_p]
        p_next = paras_all[idx_p + 1]
        if "“" not in p_prev and '"' not in p_prev and INDIRECT_Q_PARA_RX.search(p_prev):
            q_spans = [seg for kind, seg in split_quote_spans(p_next) if kind == "SP"]
            q_len = sum(len(x) for x in q_spans)
            if q_len >= 70:
                q_joined = " ".join(q_spans)
                if KN_RX.search(q_joined) or HYPO_EXPLAIN_END_RX.search(q_joined) or len(q_joined) >= 110:
                    socratic_alt_hits.append({
                        "pidx": idx_p + 1,
                        "kind": "socratic_indirect_alt",
                        "text": f"{p_prev[:50]} -> {q_joined[:80]}",
                    })

    # Also check Hypothesis Confirmation Stamps in narration (HY -> NAR factuality stamp)
    hypo_stamp_hits = []
    for u in narr_units:
        if HYPO_CONFIRM_STAMP_RX.search(u["text"]):
            hypo_stamp_hits.append({"pidx": u["pidx"], "kind": "hypo_confirm_stamp", "text": u["text"][:110]})

    # Also check direct-dialogue [short question -> 3+ sentence / >=130 char conceptual lecture] (direct_lecture_hits)
    direct_lecture_hits = []
    prem_rx = None
    if premise_terms:
        _pt_clean = sorted({t.strip() for t in premise_terms if t and len(t.strip()) >= 2}, key=lambda x: -len(x))
        if _pt_clean:
            prem_rx = re.compile("|".join(re.escape(t) for t in _pt_clean))
    sp_by_para: list[tuple[int, str, int, float]] = []
    for u in sp_units:
        kn_boost = u["fn"]["raw_KN_HY"] + (0.6 * len(prem_rx.findall(u["text"])) if prem_rx else 0.0)
        if sp_by_para and sp_by_para[-1][0] == u["pidx"]:
            p0, t0, s0, k0 = sp_by_para[-1]
            sp_by_para[-1] = (p0, t0 + " " + u["text"], s0 + 1, k0 + kn_boost)
        else:
            sp_by_para.append((u["pidx"], u["text"], 1, kn_boost))
    for i_sp in range(len(sp_by_para) - 1):
        p1, t1, s1, _ = sp_by_para[i_sp]
        p2, t2, s2, k2 = sp_by_para[i_sp + 1]
        if 1 <= (p2 - p1) <= 2 and len(t1) <= 55 and "?" in t1 and s1 <= 2:
            if s2 >= 3 and len(t2) >= 130 and k2 >= 2.5:
                direct_lecture_hits.append({
                    "pidx": p1,
                    "kind": "direct_socratic_lecture",
                    "text": f"{t1[:45]} -> {t2[:85]}",
                })

    # Sliding 1000-char SP conceptual exposition window Phi_exp_win
    max_win_exp = 0.0
    n_u = len(units)
    for i in range(n_u):
        w_end = units[i]["start"] + 1000
        sp_kn_hy_chars = 0.0
        sp_q_turns = 0
        sp_long_exp = 0
        for j in range(i, n_u):
            uj = units[j]
            if uj["start"] > w_end:
                break
            if uj["is_sp"]:
                if uj["q"] > 0 and uj["len"] <= 48:
                    sp_q_turns += 1
                prem_boost = (0.5 * len(prem_rx.findall(uj["text"]))) if prem_rx else 0.0
                eff_kn_hy = uj["fn"]["raw_KN_HY"] + prem_boost
                if ((uj["fn"]["KN"] + uj["fn"]["HY"]) >= 0.40 or prem_boost >= 0.5) and eff_kn_hy >= 1.0:
                    sp_kn_hy_chars += uj["len"] * min(1.0, eff_kn_hy / 2.0)
                    if uj["len"] >= 35:
                        sp_long_exp += 1
        win_ratio = sp_kn_hy_chars / 1000.0
        phi_w = win_ratio * (1.0 + 0.5 * min(2, sp_q_turns)) * (1.0 if sp_long_exp >= 2 else 0.4)
        if phi_w > max_win_exp:
            max_win_exp = phi_w

    # Optional External Source Prompt Leakage (C_SP, H_pos, 3-gram verbatim)
    src_metrics = None
    if source_prompt_text and source_prompt_text.strip():
        src_stems = sorted(set(stem_tokens(source_prompt_text)))
        if len(src_stems) >= 35:
            src_m = lexical_tensor(basis, src_stems, exact_substrings=False)
            src_list = stem_tokens(source_prompt_text)
            src_trigrams = set(zip(src_list, src_list[1:], src_list[2:]))
            body_stems = stem_tokens(basis["full_body"])
            body_trigrams = Counter(zip(body_stems, body_stems[1:], body_stems[2:]))
            tri_hits = sum(body_trigrams[tg] for tg in src_trigrams if tg in body_trigrams)
            matched_stems = len(set(src_stems) & set(body_stems))
            src_metrics = {
                "src_stem_n": len(src_stems),
                "matched_stems": matched_stems,
                "max_1k_sp_recall": src_m["max_1k_sp_recall"],
                "max_1k_win_recall": src_m["max_1k_win_recall"],
                "pos_entropy": src_m["pos_entropy"],
                "trigram_copy_hits": tri_hits,
            }

    # ------------------------------------------------------------------
    # 문제 3: 핵심 설정·규칙 명칭 노출 결합 상수 v_prem & 일상대사 법칙서수(RULE_ORD in SP_in)
    # ------------------------------------------------------------------
    rule_ord_sp_in = [u["text"][:90] for u in units if u["channel"] == "SP_in" and RULE_ORD_RX.search(u["text"])]
    rule_ord_sp_out = [u["text"][:90] for u in units if u["channel"] == "SP_out" and RULE_ORD_RX.search(u["text"])]
    prem_metrics = None
    if premise_terms:
        pm = lexical_tensor(basis, premise_terms, exact_substrings=True)
        op = lexical_tensor(basis, oper_terms or [], exact_substrings=True)
        ev_first = next((u["pos"] for u in units if u["fn"]["raw_EV_PE"] >= 2.0), 0.15)
        eta_oper = round(op["total"] / max(1, pm["total"] + op["total"]), 4)
        prem_metrics = {
            **pm,
            "oper_total": op["total"],
            "oper_10k": op["density_10k"],
            "eta_oper": eta_oper,
            "delta_t_enact": round(pm["first_pos"] - ev_first, 4),
            "rule_ord_sp_in_cnt": len(rule_ord_sp_in),
            "rule_ord_sp_in_10k": round(len(rule_ord_sp_in) * scale_10k, 3),
            "rule_ord_sp_out_cnt": len(rule_ord_sp_out),
            "rule_ord_sp_in_samples": rule_ord_sp_in[:10],
        }
    else:
        prem_metrics = {
            "rule_ord_sp_in_cnt": len(rule_ord_sp_in),
            "rule_ord_sp_in_10k": round(len(rule_ord_sp_in) * scale_10k, 3),
            "rule_ord_sp_out_cnt": len(rule_ord_sp_out),
            "rule_ord_sp_in_samples": rule_ord_sp_in[:10],
        }

    return {
        "L": L,
        "problem1": {
            "tell_cnt": len(tell_hits),
            "tell_10k": round(len(tell_hits) * scale_10k, 3),
            "tell_energy_10k": round(tell_energy * scale_10k, 3),
            "hits": tell_hits,
        },
        "problem2": {
            "exp_chain_cnt": exp_chain_cnt,
            "socratic_alt_cnt": len(socratic_alt_hits),
            "direct_lecture_cnt": len(direct_lecture_hits),
            "max_phi_exp": round(max_phi_exp, 3),
            "max_win_exp": round(max_win_exp, 4),
            "hypo_stamp_cnt": len(hypo_stamp_hits),
            "hits": exp_hits + socratic_alt_hits + direct_lecture_hits + hypo_stamp_hits,
            "source_prompt_leak": src_metrics,
        },
        "problem3": prem_metrics,
    }


def auto_extract_seed_terms(
    seed_path: Path | None = None,
    notes_path: Path | None = None,
    idf_map: dict[str, float] | None = None,
    default_idf: float = 3.8067,
) -> tuple[list[str], list[str], str]:
    """00_의도명세.json 및 형제 자료정독/정독노트.md에서 premise_terms, oper_terms, source_prompt 요약을 자동 추출한다."""
    p_terms: list[str] = []
    o_terms: list[str] = []
    raw_src = ""
    if idf_map is None:
        idf_map, default_idf = load_idf44()
    if seed_path and seed_path.is_file():
        try:
            sd = json.loads(seed_path.read_text(encoding="utf-8-sig"))
            if isinstance(sd.get("premise_terms"), list):
                p_terms = [str(x).strip() for x in sd["premise_terms"] if str(x).strip()]
            if isinstance(sd.get("oper_terms"), list):
                o_terms = [str(x).strip() for x in sd["oper_terms"] if str(x).strip()]
            src_parts = [
                str(sd.get(k, "")).strip()
                for k in ("story_question", "present_engine", "present_stake", "midpoint_reversal")
                if str(sd.get(k, "")).strip()
            ]
            if src_parts:
                raw_src = "\n".join(src_parts)
            if not p_terms:
                seed_blob = " ".join([
                    str(sd.get("story_question", "")),
                    str(sd.get("present_engine", "")),
                    str(sd.get("present_stake", "")),
                    json.dumps(sd.get("physical_hubs_k34", []), ensure_ascii=False),
                ])
                if notes_path and notes_path.is_file():
                    try:
                        seed_blob += " " + notes_path.read_text(encoding="utf-8-sig")[:6000]
                    except Exception:
                        pass
                tok_counts = Counter(
                    st for st in stem_tokens(seed_blob)
                    if idf_map.get(st, default_idf) >= 3.0 and 2 <= len(st) <= 7
                    and not re.fullmatch(r"[A-Za-z0-9_]+", st)
                )
                cands = sorted(
                    tok_counts.keys(),
                    key=lambda s: (-tok_counts[s], -idf_map.get(s, default_idf)),
                )
                p_terms = cands[:12]
        except Exception:
            pass
    return p_terms, o_terms, raw_src


def _demo() -> None:
    if len(sys.argv) < 2:
        print("Usage: python -X utf8 -I -B shared_text_basis.py <manuscript.txt> [--syn syn_annotated.json] [--source-prompt idea.txt] [--premise-terms a,b] [--oper-terms c,d]")
        sys.exit(2)
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--syn", default="")
    ap.add_argument("--source-prompt", default="")
    ap.add_argument("--premise-terms", default="")
    ap.add_argument("--seed", default="")
    ap.add_argument("--oper-terms", default="")
    args = ap.parse_args()
    raw = Path(args.file).read_text(encoding="utf-8-sig")
    syn_p = Path(args.syn) if args.syn else None
    src_t = Path(args.source_prompt).read_text(encoding="utf-8-sig") if args.source_prompt else ""
    p_terms = [x.strip() for x in args.premise_terms.split(",") if x.strip()]
    if (not p_terms) and args.seed and Path(args.seed).is_file():
        try:
            sd = json.loads(Path(args.seed).read_text(encoding="utf-8-sig"))
            seed_blob = " ".join([
                str(sd.get("story_question", "")),
                str(sd.get("present_engine", "")),
                json.dumps(sd.get("physical_hubs_k34", []), ensure_ascii=False),
            ])
            idf_tmp, def_idf_tmp = load_idf44()
            cands = sorted(
                {st for st in stem_tokens(seed_blob) if idf_tmp.get(st, def_idf_tmp) >= 2.8 and len(st) >= 2},
                key=lambda s: -idf_tmp.get(s, def_idf_tmp),
            )
            p_terms = cands[:12]
        except Exception:
            pass
    o_terms = [x.strip() for x in args.oper_terms.split(",") if x.strip()]
    basis = extract_shared_basis(raw, syn_json_path=syn_p)
    res = compute_problem_indices(basis, source_prompt_text=src_t, premise_terms=p_terms, oper_terms=o_terms)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    _demo()
