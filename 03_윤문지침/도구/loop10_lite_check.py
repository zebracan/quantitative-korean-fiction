# -*- coding: utf-8 -*-
"""loop10_lite_check.py: 윤문지침 7절의 기본 자동 점검 도구(2026-11-19, 48루프 1차·루프 10·루프 11 개정. 루프 12~14 통합, 2026-11-29 v47 루프 15 통합).

하는 일
- loop9 도구(작업실/안티그래비티_46루프2/loop9_style_and_body_check.py), loop8 도구(작업실/안티그래비티_46루프/
  loop8_style_and_body_check.py), ai_style_census.py의 측정 함수를 고치지 않고 불러 루프 6~9의 계량 지표, 0건 항목,
  신체어, 서술 의문문의 어미 분포를 loop9와 같은 표시로 잰다. loop9가 내지 않는 루프 6의 0건 둘
  ('그제야 … 알았-', '오래 … 생각했-')도 낸다.
- 48루프의 네 결함(후행 1-5 (16) 48-R1~R4), 루프 10의 채택·통합 항목, 루프 11의 통합 항목을 더한다.
  루프 10·11 도구의 정의 가운데 쓰는 것은 아래에 출처를 적어 옮겨 넣었다(정의는 바꾸지 않았다). 두 도구는 부르지 않는다.
- 기준은 작가 목록으로 잰 고정 파일(같은 폴더의 loop10_lite_ref.json)이다. 기성작가 폴더가 늘어도 저절로 바뀌지 않는다.
  0건은 기준의 df가 아니라 윤문지침의 목록으로, 상한은 지침에 적힌 숫자로 판정한다.
- 표시는 셋이다. '고침'(반드시 고친다. 완료 기준 (18)), '읽기'(적중을 읽고 판정을 적는다. (19)),
  '참고'(하한을 없앤 넷과 기각 대조. 판정에 쓰지 않는다).

실행(작업 루트에서)
  python -X utf8 -I -B 03_윤문지침/loop10_lite_check.py <원고.txt ...> --motif <소재 신체어> --body-table --dump-hits --commas --out <결과.txt>
  작업 폴더 안에서 부를 때는 도구 경로만 ../../로 시작하고 원고와 결과는 작업 루트 기준 경로(또는 절대 경로)로 적는다.
  기준 파일 만들기: python -X utf8 -I -B 03_윤문지침/loop10_lite_check.py --build-ref [--ref-set 44|38]
loop8·loop9·ai_style_census를 불러 쓰므로 네 파일을 옮기지 않는다. -B와 첫머리 설정 때문에 __pycache__를 쓰지 않는다.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
PKG_ROOT = HERE.parents[1]
TOOLS_DIR = PKG_ROOT / '도구'
for _p in (HERE, TOOLS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ai_style_census as asc  # noqa: E402
from ai_style_census import Doc  # noqa: E402
import _loop8_core as l8  # noqa: E402
import _loop9_core as l9  # noqa: E402
import shared_text_basis as stb  # noqa: E402

TOOL_DATE = '2026-11-30'
REF_FILE = HERE.parent / '참조통계_익명요약/loop10_lite_ref_anon.json'
V51_REF_FILE = HERE.parent / '참조통계_익명요약/shared_basis_v51_ref_anon.json'
REF_SETS = {'44': ['그룹_전체44'], '38': ['그룹_하위38']}
DEFAULT_SET = '44'
FLOOR_OFF_KEYS = ('end_question_pct', 'comma_per1k', 'clean_frag_pct', 'np_frag_mod_10k')

# =================================================================== 루프 10에서 옮긴 정의
# 출처: 작업실/안티그래비티_48루프2/loop10_style_and_body_check.py(2026-11-19). 정의 그대로.
WEATHER_SUBJ = (
    r'(?:바람|찬바람|해풍|밤바람|바닷바람|공기|밤공기|밤\s*공기|추위|한기|온기|'
    r'안개|해무|비|빗물|빗줄기|빗발|눈|눈발|밤|어둠|새벽|하늘|창밖|방안|방\s*안|'
    r'복도|길|절벽|바위|굴|바다|물결|풀밭|돌길|마당|물소리|숨결|숨|침|말문|땀|'
    r'몸|속|가슴|돌밭|문설주|자갈|풀)'
)
WEATHER_PRED = (
    r'(?:찼다|차가웠다|매웠다|매서웠다|거셌다|거칠었다|깊었다|어두웠다|캄캄했다|'
    r'고요했다|조용했다|적막했다|싸늘했다|서늘했다|식었다|멀었다|짙었다|짙어졌다|'
    r'낮았다|굵었다|굵어졌다|셌다|멎었다|불었다|왔다|몰렸다|스몄다|흘렀다|떨어졌다|'
    r'쏟아졌다|미끄러웠다|흔들렸다|꺾였다|무거웠다|가빴다|막혔다|말랐다|탔다|돌았다|'
    r'떨렸다|구른다|굴렀다|일렁거렸다|내렸다|비어\s*갔다|잠잠했다|어지러웠다|'
    r'돌밭이었다|겨울이었다|추웠다|어지러운\s*밤이었다|내리기\s*시작했다|'
    r'오고\s*있었다|차고\s*있었다|보이지\s*않았다)'
)
MICRO_ATMOS_RE = re.compile(
    r'^(?:' + WEATHER_SUBJ + r'(?:이|가|은|는|만)?(?:\s+[가-힣]{1,5})?\s*' + WEATHER_PRED
    + r'|(?:적막했다|추웠다|싸늘했다|겨울이었다|돌밭이었다|어두운\s*복도였다|'
    r'축축한\s*보자기였다|두툼한\s*꾸러미였다|어지러운\s*밤이었다|식은땀이었다|'
    r'얼어붙었다|멈춰\s*있었다))\.$'
)
L10_QUANT = {
    'teum_spatial': re.compile(r'(?:틈으로|틈새로|틈새에|틈새에서|문틈으로|창틈으로)'),
    'mareun': re.compile(r'(?<![가-힣])마른(?:\s|[가-힣])'),
    'cold_cluster': re.compile(
        r'(?:차갑|차가운|차가웠|싸늘|서늘|시렸|시린|시리|한기|매서|'
        r'찬바람|찬\s*바람|찬\s*공기|찬\s*기운|'
        r'(?:바람|공기|밤|물|손|눈|숨결|날|방|바닥|바람\s*소리|물소리)(?:이|가|은|는)\s*찼다)'
    ),
    'breath_cliche': re.compile(
        r'(?:가쁜\s*숨|숨을\s*(?:몰아쉬|참|멈추|고르|들이마시)|'
        r'숨이\s*(?:찼|막혔|가빴)|마른\s*숨|헛숨)'
    ),
    'saeeo_baeeo': re.compile(
        r'(?:새어\s*(?:나오|나왔|나온|들)|배어\s*(?:나오|나왔|나온|있|미끈|눅진|거친|어))'
    ),
}
AIR_FREEZE = re.compile(r'공기(?:가|를)[^.?!]{0,12}(?:얼어붙|얼려|식었)')
ALLEGORY_EQ = re.compile(r'(?:크게\s*다르지\s*않았|조금도\s*다를\s*것이\s*없었)')
CLICHE_METAPHOR = re.compile(r'(?:박제됐|박제되|마지막\s*방아쇠|잔인한\s*매질|칼날을\s*들이민)')
SOMAE_GRAB = re.compile(
    r'(?:옷?소매|소맷자락)(?:를|끝을)\s*(?:[가-힣]{1,5}\s+)?(?:잡|당기|당겼|붙들|잡아끌|뿌리치|부축)'
)
QUOTED_ID_FRAG = re.compile(r"^[‘'\"][가-힣]{2,4}[.,]\s*(?:\d+|[가-힣]{1,5})[.,]?[’'\"][.]?$")
KKOL_GYEOK = re.compile(r'(?<![가-힣])(?:꼴|격)이었다\.')


def is_pure_np_sent(s: str) -> bool:
    return bool(
        s.endswith('.')
        and not re.search(
            r'(?:다|요|죠|까|나|네|지|어|아|야|라|세|군|구먼|더라|거든|잖아|는데|지만)\.$',
            s,
        )
    )


# =================================================================== 루프 11에서 옮긴 정의
# 출처: 작업실/안티그래비티_48루프3/loop11_style_and_syntax_check.py(2026-11-19). 정의 그대로(목록을 돌려주게만 했다).
def has_batchim(ch: str, code_idx: int) -> bool:
    c = ord(ch)
    return 0xAC00 <= c <= 0xD7A3 and (c - 0xAC00) % 28 == code_idx


def has_rieul(ch: str) -> bool:
    return has_batchim(ch, 8)


def has_nieun(ch: str) -> bool:
    return has_batchim(ch, 4)


TRUE_NOUN_WHITELIST = re.compile(
    r"(?:(?:\s|^)고요|숫자|문자|의자|상자|남자|여자|환자|글자|순자|모자|사자|탁자|기자|독자|저자|화자|"
    r"과자|휴지|편지|봉지|벽지|장지|표지|가지|바지|돼지|강아지|고양이|나라|카메라|빌라|소라|영어|국어|"
    r"단어|보일러|커터|포터|미터|모터|전화기|승강기|커터기|종이|아이|사이|나이|차이|곰팡이|손잡이|"
    r"걸레받이|가위|바위|더위|추위|소리|자리|머리|허리|다리|우리|무리|유리|서리|거리|꼬리|고리|뿌리|"
    r"덩어리|목소리|발소리|물소리|바람소리|빗소리)\.$"
)
VERB_CONN_END = re.compile(
    r"(?:다|요|죠|구나|로구나|려나|거나|으나|나|네|는지|던지|을지|지|야지|거지|겠지|었지|았지|였지|"
    r"이지|하지|렇지|텐데|건데|인데|던데|는데|은데|ㄴ데|지만|면서|니까|으니까|라고|다고|자고|냐고|"
    r"래|대|게|으려|렴|소서|노라|더라니|거니|거늘|더라|거든|잖아|어서|아서|해서|여서|줘서|봐서|"
    r"와서|가서|돼서|재서|서|고|거고|면|다면|라면|려면|보면|듯|이듯|하듯|시오|으랴|랴|거야|이야|"
    r"어야|아야|해야|야|어|아|해|돼|봐|와|줘|써|쳐|둬|켜|펴|져|셔|이겨|냐|니|라|자|마|세|군|"
    r"구먼|구려|노|꼬|제|걸|껄|든|채|뿐|처럼|만큼|보다|에서|에게|으로|부터|까지|하고|조차|마저|"
    r"밖에|한테|더러|에도|에는|에만|로도|로는|로만|과의|와의|에|로|와|과|랑|도|만|은|는|이|가|을|를|"
    r"의|쯤|씩|께|뭐|훅|딱)\.$"
)
QUOTE_END_RE = re.compile(r"['\"’”」』\)\]\…!\?]$")
OPEN_VERB_1CHAR = frozenset(
    "타가와봐줘써해돼둬서져쳐켜펴내대빼깨재채매개세네베데레메게케테페헤오보소고노도모조초코토포호"
)


def is_strict_np(s: str) -> bool:
    if not s.endswith(".") or s.endswith("..") or QUOTE_END_RE.search(s[:-1]):
        return False
    core = s[:-1].strip()
    if len(core) < 2 or not re.search(r"[가-힣]$", core):
        return False
    if core.endswith("까") and len(core) >= 2 and has_rieul(core[-2]):
        return False
    if re.search(r"(?:는가|은가|인가|던가|건가|말인가|겠는가)$", core):
        return False
    if re.search(r"(?:아임시로|모릴\s*일이따|그럴\s*리|아닐\s*것|어디든|언제든|누구든)$", core):
        return False
    if TRUE_NOUN_WHITELIST.search(s):
        return True
    if VERB_CONN_END.search(s):
        return False
    last_w = core.split()[-1]
    if len(last_w) == 1 and last_w in OPEN_VERB_1CHAR:
        return False
    return True


def classify_np(d: Doc) -> dict:
    narr_sents, strict_np, mod_np, para_end_np, para_start_np, unanchored, pairs = [], [], [], [], [], [], []
    for pi, p in enumerate(d.P, 1):
        if p["is_dial"] or not p["narr"]:
            continue
        ns = [s.strip() for s in p["narr"] if s.strip()]
        prev_is_np = False
        for idx, s in enumerate(ns):
            narr_sents.append(s)
            if is_strict_np(s):
                pos = "END" if idx == len(ns) - 1 and len(ns) >= 2 else ("START" if idx == 0 and len(ns) >= 2 else ("SOLO" if len(ns) == 1 else "MID"))
                strict_np.append((pi, pos, s))
                if idx == len(ns) - 1 and len(ns) >= 2:
                    para_end_np.append((pi, "END", s))
                if idx == 0 and len(ns) >= 2:
                    para_start_np.append((pi, "START", s))
                if prev_is_np:
                    pairs.append((pi, "잇단", ns[idx - 1] + " / " + s))
                words = s[:-1].split()
                has_mod = bool(re.search(r"[가-힣]+(?:은|는|던|을|할|될|인|된|한|의)\s", s)) or any(
                    len(w) >= 2 and (has_rieul(w[-1]) or has_nieun(w[-1])) for w in words[:-1]
                )
                if has_mod and len(s) >= 12 and len(words) >= 3:
                    mod_np.append((pi, pos, s))
                if len(s) > 10:
                    toks = set(re.findall(r"[가-힣]{2,}", s))
                    nbr = (ns[idx - 1] if idx > 0 else "") + " " + (ns[idx + 1] if idx + 1 < len(ns) else "")
                    ntoks = set(re.findall(r"[가-힣]{2,}", nbr))
                    if not (toks & ntoks) and not re.match(r"^(?:그|이|저|그런|이런|저런|그것|이것)", s):
                        unanchored.append((pi, pos, s))
                prev_is_np = True
            else:
                prev_is_np = False
    nn = max(1, len(narr_sents))
    nc = max(1, d.narr_chars)
    return {
        "strict_np_pct": round(100.0 * len(strict_np) / nn, 3),
        "strict_np_10k": round(10000.0 * len(strict_np) / nc, 3),
        "mod_np_10k": round(10000.0 * len(mod_np) / nc, 3),
        "para_end_np_10k": round(10000.0 * len(para_end_np) / nc, 3),
        "para_start_np_10k": round(10000.0 * len(para_start_np) / nc, 3),
        "unanchored_10k": round(10000.0 * len(unanchored) / nc, 3),
        "np_consec_pairs": len(pairs),
        "lists": {"strict_np": strict_np, "mod_np": mod_np, "para_end_np": para_end_np,
                  "unanchored": unanchored, "np_pairs": pairs},
    }


def is_unquoted_dialog_sent(s: str) -> bool:
    t = s.strip()
    if t.startswith(("—", "―", "-", "–")):
        return True
    if re.search(r"(?:요|세요|십니까|습니까|합니까|니까|어요|아요|해요|나요|까요|죠|지요|군요|네요|오|소|게)\?$", t):
        return True
    if re.search(
        r"(?<![가-힣])(?:당신|너|네가|니가|자네|어머니|아버지|언니|오빠|형|누나|선생님|사장님|"
        r"아저씨|아주머니|여보|선배|교수님|아빠|엄마)(?:이|가|은|는|도|야|아)?[\s,]",
        t,
    ):
        return True
    return False


def classify_q_syn(s: str) -> str:
    t = s.strip().rstrip("’'")
    body = t[:-1].strip()
    if not body:
        return "Q7_noun_adv_ellip"
    if body.endswith("까") and len(body) >= 2 and has_rieul(body[-2]):
        if re.search(r"(?:것일까|걸까|말일까|뿐일까|뿐이었을까)$", body):
            return "Q1b_geoseulkka"
        return "Q1a_eulkka"
    if re.search(r"(?:단\s*말인가|말인가|겠는가|않는가|아닌가|었는가|았는가|였는가|는가|은가|인가|던가|건가)$", body):
        if re.search(r"(?:던가|건가)$", body):
            return "Q2b_deonga_geonga"
        return "Q2a_neunga_inga"
    if re.search(r"(?:었나|았나|였나|겠나|있나|없나|하나|되나|오나|가나|보나|주나|나)$", body) and len(body) >= 3:
        return "Q3_na"
    if re.search(r"(?:거지|는지|던지|을지|ㄹ지|겠지|었지|았지|였지|이지|지)$", body) and len(body) >= 3:
        return "Q4_ji_neunji"
    if re.search(r"(?:거야|야|어|아|해|돼|래|대|니|냐|잖아|거든|걸|껄)$", body):
        return "Q5_colloq_hae"
    if re.search(r"(?:라고|다고|자고|냐고|는데|은데|ㄴ데|면서|니까|라면|다면|려면)$", body):
        return "Q6_conn_echo"
    return "Q7_noun_adv_ellip"


def classify_q_prag(s: str, syn: str) -> str:
    t = s.strip().strip("‘’'")
    body = t[:-1].strip()
    if re.search(
        r"(?:,\s*아니면|\s+아니면\s+|,\s*혹은\s+|무엇\s*때문에|누구(?:를\s*위해|\s*좋자고)|"
        r"어느\s*쪽을|무엇이\s*남는가|어째서\s|아니,\s*그보다\s*왜)",
        body,
    ):
        return "P5_binary_rhet_theme"
    if re.search(r"(?:겠는가|말인가|않는가|아닌가|뿐이었을까|뿐일까|했던가|다녔던가|바랐던가|옳은가)$", body) and len(body) >= 14:
        return "P5_binary_rhet_theme"
    if syn.startswith("Q1") and re.search(r"(?:이번에는|또\s+.*어느|과연|도대체)", body):
        return "P4_plot_hook_specul"
    if syn in ("Q6_conn_echo", "Q7_noun_adv_ellip") or len(body) <= 12:
        return "P3_short_ellip_echo"
    if syn in ("Q3_na", "Q4_ji_neunji", "Q5_colloq_hae"):
        return "P1_free_indirect_voice"
    return "P2_epistemic_probe"


def measure_q11(d: Doc) -> dict:
    qs, dot_q = [], Counter()
    for pi, p in enumerate(d.P, 1):
        if p["is_dial"]:
            continue
        for k, s in p["all"]:
            if k != "n":
                continue
            st = s.strip()
            if not st:
                continue
            if st.endswith(("?", "?’", "?'")):
                if is_unquoted_dialog_sent(st):
                    continue
                syn = classify_q_syn(st)
                qs.append((pi, syn, classify_q_prag(st, syn), st))
            elif st.endswith("."):
                b = st[:-1]
                if len(b) >= 2 and b.endswith("까") and has_rieul(b[-2]):
                    dot_q["dot_eulkka"] += 1
                elif re.search(r"(?:던가|는가|은가|인가|건가)$", b):
                    dot_q["dot_nga"] += 1
                elif re.search(r"(?:는지|던지|거지)$", b):
                    dot_q["dot_ji"] += 1
                elif re.search(r"(?:었나|았나|였나|있나|없나|하나|되나)$", b):
                    dot_q["dot_na"] += 1
    return {"qs": qs, "dot_q": dict(dot_q), "dot_q_cnt": sum(dot_q.values())}


BINARY_WONDER_EXT = re.compile(
    r"(?:을까|ㄹ까|던가|는가|은가|인가|건가|나|지|어|아|해|야)\s*,\s*(?:아니면|혹은)\s+[^.?]{3,45}\?"
)
BINARY_WONDER_EXT_ALT = re.compile(r"[가-힣]까\s*,\s*(?:아니면|혹은)\s+[^.?]{3,45}\?")
CLICHE_L11 = re.compile(
    r"(?:참혹한\s*성적표|기묘한\s*정적|확실한\s*살길|거울처럼\s*맑게\s*비쳤|"
    r"지친\s*짐승처럼|살아\s*움직이듯|우렁차게\s*돌았|둑\s*무너지듯|생채기)"
)
HYEOGA = re.compile(r"혀가\s*찼")
HILKKEUT = re.compile(r"(?:힐끗|슬쩍|곁눈질로?)\s*보지\s*않")
YEONSIN = re.compile(r"(?<![가-힣])연신(?![가-힣])")
PSEUDO_RE = re.compile(r"(?:묻지는\s*않았|말하지는\s*않았|입\s*밖으로\s*내지는\s*않았|소리\s*내어\s*묻지)")
DAEDAP = re.compile(r"대답\s*대신")

# =================================================================== 이 도구가 더한 정의(2026-11-19)
KIN = ['노모', '노부', '모친', '부친', '선친', '노친', '자당', '가친', '망모', '망부', '춘부장', '엄친', '자친']
KIN_RE = re.compile(r'(?<![가-힣])(' + '|'.join(KIN) + r')(?!부|인|상|님|회|들)')
BUCHIN_VERB_AFTER = re.compile(r'^\s*(?:것|지|뒤|다음|게|후|적|대로)')
OBJ_BEFORE = re.compile(r'[을를]\s*$')
GASI = re.compile(r'가시처럼')
SOGEURO_AFTER_QUOTE = re.compile(
    r'’\s*(?:[가-힣]{1,6}(?:은|는|이|가)\s*)?속으로\s*(?:셈|계산|따지|되뇌|중얼|읊조리|생각|되새기|다짐)'
)
EXPL_PATS = {'air_freeze': AIR_FREEZE, 'allegory_eq': ALLEGORY_EQ, 'cliche_metaphor': CLICHE_METAPHOR,
             'cliche_l11': CLICHE_L11, 'gasi': GASI}

# =================================================================== 루프 12 정의(행동 뒤 동기 해부 연쇄 차단)
MORAL_RELABEL_NEG_RE = re.compile(
    r'(?:돌아보니|돌이켜\s*보니|생각해\s*보니|따져\s*보니|알고\s*보니|실은|결국|사실은)[^.?!]{0,40}(?:그것은|그건)\s+[가-힣]{2,6}(?:이|가)\s+아니었다\.'
    r'|(?:그것은|그건)\s+(?:효심|선의|동정|사랑|배려|연민|용기|충심|우정|호의|예의|진심|정성|의리|믿음|자비|관용|책임감|사명감|정의감|양심|희생|헌신)(?:이|가)\s+아니었다\.'
)
CAUSAL_DISSECT_END_RE = re.compile(r'(?:기\s*때문이었다|기\s*때문이다|까닭이었다|탓이었다)\.$')
VERDICT_DISSECT_END_RE = re.compile(r'(?:셈이다|셈이었다|노릇이었다|판이었다|격이었다|꼴이었다)\.$')
MODAL_DISSECT_END_RE = re.compile(r'(?:터였다|리가\s*없었다|리\s*없었다|법이었다|마련이었다)\.$')
REDEF_NEG_END_RE = re.compile(r'(?:그것은|그건|속내는|속내까지|이유는|까닭은|목적은)[^.?!]{0,45}(?:이|가)\s+아니었다\.$')
INSTR_META_SAMA_RE = re.compile(r'(?:방패|무기|도구|발판|구실|방패막이|가면|면죄부|볼모|담보)(?:처럼|로)\s*삼')

# =================================================================== 루프 13 정의(2026-11-28, v45 과잉 명료화·교실 문답·층위 등호·복선 자막 차단)
QA_SUMMARY_DIAL_RE = re.compile(
    r'^“(?:그래서|그러니까|결국|그렇다면)\s+[^”]{4,80}'
    r'(?:거군요|군요|거네요|셈이군요|뜻이군요|말이군요)[.?!]'
    r'(?=[^”]{0,80}(?:하니까요|때문이니까요|없으니까요|거니까요|이니까요)[.!])'
)
QA_SUMMARY_TAIL_RE = re.compile(r'(?:거군요|군요|거네요|셈이군요|뜻이군요|말이군요)[.?!]”$')
QA_CONFIRM_NEXT_RE = re.compile(
    r'^“(?:맞아|맞아요|그래|그래요|그렇지|그렇습니다|바로\s*그거)[.,\s][^”]{4,90}'
    r'(?:하니까|때문이니까|없으니까|거니까|때문이야)[.!]'
)
LAYER_EQ_STAMP_RE = re.compile(
    r'(?:수기|기록|사본|원본|뒷부분|앞부분|옛글|전설|신화)[가-힣\s]{0,16}에서도\s*마찬가지였'
    r'|(?:두|양쪽)\s*(?:시간|시대|역사|세계|사건|삶|인생)[가-힣\s]{0,14}(?:한\s*줄기\s*선|하나의\s*선|같은\s*선)[에위로]\s*(?:포개|겹쳐|맞닿)'
    r'|혼자서는\s+누구도\s+[^.?!]{4,50}수\s+없었다\.'
)
DIAL_SELF_DIAG_RE = re.compile(
    r'(?:독백의\s*감옥|자기\s*감시|(?:순환|굴레|미로)에\s*갇혀'
    r'|(?:머릿속|내\s*안의?)\s*[가-힣\s]{0,8}(?:곱자|계측기|감시자|저울|눈금)'
    r'|내\s*눈이라는\s*[가-힣\s]{1,12}(?:계측기|곱자|감시|도구)'
    r'|절대\s*안\s*꺼진다는\s*걸\s*깨달았)'
)
PROP_REMINDER_CAP_RE = re.compile(
    r'(?:지난|그날|아까|유월|칠월|팔월|구월|시월|봄|여름|가을|겨울)(?:의)?\s+[가-힣\s]{1,18}에서\s+'
    r'(?:[가-힣]{1,6}\s+){0,2}(?:꺾어|주워|나누어|챙겨|들고\s*나온)\s*[가-힣\s]{0,18}(?:가지|나뭇가지|돌|조각|메모|쪽지|봉투)'
)

# =================================================================== 루프 14 정의(2026-11-28, v46 문장 탄성·종속 호흡 하한·액자 요약 단조 문단·대사 느낌표 차단)
EXPL_COP_L14_RE = re.compile(
    r'(?:것이었다|셈이었다|까닭이었다|때문이었다|일이었다|대목이었다|구절이었다|뜻이었다|판정이었다|자리였다|모양이었다|터였다|리였다)\.$'
)
TOPIC_OPEN_L14_RE = re.compile(r'^(?:[가-힣]{1,12}\s+){0,2}[가-힣]{1,12}[은는]\s')
SUB_BRIDGE_L14_RE = re.compile(r'(?:는데|은데|던데|면서|자\s|더니\s|다가\s)')
POLITE_EXCL_L14_RE = re.compile(
    r'(?:입니다|됩니다|겁니다|습니다|봅니다|랍니다|잖아요|거든요|다고요|라고요|어요|아요|해요|네요|군요)!'
)
LEN_CV_SOFT_READ_L14 = 0.500  # v58: 무생물 단문 절단 역유인 방지를 위해 소프트 읽기 경고로 완화
CONN_NEUNDE_FLOOR_L14 = 2.70
CONN_MYEONSEO_FLOOR_L14 = 1.60
CONN_NM_SUM_FLOOR_L14 = 8.00

# =================================================================== 루프 15 정의(2026-11-29, v47 클로드 베타 원고 3편 대 기성 44편 실증: 경구·대구·양자 판별 불능·부정 종결 과밀 차단)
# L15-R1 문단 끝 짧은 단정·경구 종결: 3문장 이상 서술 문단의 마지막 문장이 26자 이하이면서 비동작 코퓰러/단정·부정 종결
VERB_YEOTDA_EXCL_L15 = re.compile(
    r'(?:보였다|덧붙였다|붙였다|남겼다|열렸다|울렸다|걸렸다|돌렸다|흘렸다|올렸다|내렸다|밀렸다|쓸렸다|풀렸다|'
    r'들렸다|불렸다|말렸다|살렸다|눌렸다|찔렸다|잘렸다|팔렸다|달렸다|떨렸다|갈렸다|쌓였다|놓였다|쓰였다|꼬였다|'
    r'바뀌었다|섞였다|잠겼다|감겼다|담겼다|챙겼다|숨겼다|넘겼다|당겼다|꺾였다|깎였다|묶였다|찍혔다|막혔다|'
    r'잡혔다|뽑혔다|읽혔다|밟혔다|앉혔다|세웠다|채웠다|비웠다|지웠다|키웠다|피웠다|씌웠다|태웠다|띄웠다)\.$'
)
PARA_EPI_END_L15_RE = re.compile(
    r'(?:이었다|였다|뿐이었다|없었다|아니었다|지\s*않았다|지\s*못했다|몰랐다|비슷했다|같았다|달랐다|비었다)\.$'
)
# L15-R1b (Rev 3) 문단 끝 인지 자가봉인·포기 종결(길이 무관, 2문장+ 서술 문단)
PARA_ABORT_END_L15B_RE = re.compile(
    r'(?:그만두었다|'
    r'(?:따지지|묻지|생각하지|더는\s*생각하지|꺼내지|열지|세지|보지|읽지|캐묻지|추궁하지|따져\s*보지)\s*않기로\s*했다|'
    r'할\s*(?:계산|생각|질문|말|일|자리|노릇|처지)(?:은|는)\s*아니었다|'
    r'(?:순간이|생각이|마음이|기회가|타이밍이)\s*(?:그냥\s*|슬쩍\s*)?지나갔다|'
    r'알\s*(?:수|길이)\s*없었다|지우지는\s*않았다|소용(?:없는\s*일이었다|없었다))\.$'
)
ABORT_CAP_L15B = 5.00
ABORT_READ_L15B = 3.00
# L15-R2 대칭 대구·배분 경구
SYM_COP_PAIR_L15_RE = re.compile(
    r'(?:의\s*것이었(?:고|으며)|사람은\s+[^.?!]{1,24}(?:였|이었)(?:고|으며)|'
    r'에게는?\s+[^.?!]{1,24}(?:였|이었|했)(?:고|으며)|쪽은\s+[^.?!]{1,24}(?:였|이었)(?:고|으며))'
    r'[^.?!]{2,60}(?:의\s*것이었다|사람도\s+[^.?!]{1,24}(?:였|이었)다|'
    r'에게는?\s+[^.?!]{1,24}(?:였|이었|했)다|쪽(?:은|도)\s+[^.?!]{1,24}(?:였|이었)다)\.'
)
SYM_NEG_DO_L15_RE = re.compile(
    r'(?:지\s*않았고|지\s*못했고),?\s+[가-힣]{1,10}(?:도|는)\s+[^.?!]{0,28}(?:지\s*않았다|지\s*못했다)\.'
)
GEN_ANTITHESIS_L15_RE = re.compile(
    r'(?:죽은\s*[가-힣]{1,6}의[^.?!]{2,35}산\s*[가-힣]{1,6}의|'
    r'그때는[^.?!]{2,35}(?:지금은|이제는)|'
    r'있었다면[^.?!]{2,35}없었다면|'
    r'한쪽은[^.?!]{2,35}(?:다른\s*쪽은|반대쪽은)|'
    r'([가-힣]{1,4})(?:이|가)\s+\1이기를\s*그치|'
    r'([가-힣]{1,4})(?:이|가)\s*한\s*일을\s*\2(?:은|는))'
)
# L15-R3 평서형 양자 판별 불능·이분 관망
GARIL_SU_EOP_L15_RE = re.compile(r'(?:가릴|가를)\s*수\s*없')
EONEU_JJOK_L15_RE = re.compile(r'어느\s*쪽(?:이든|도|이|을|에|으로|은|의|\s+[가-힣]{1,5}(?:이|가|을|를|은|는|도))|(?:는|은|던)\s*쪽이었다\.')
# L15-R4 서술 문말 '~지 않았다.' 과밀과 분열문·'그것은' 단정
ANHATDA_END_L15_RE = re.compile(r'지\s*않았다\.$')
CLEFT_GEU_L15_RE = re.compile(
    r'[가-힣]+(?:은|는|던)\s+(?:것은|사람은|이는|이유는|까닭은|자리는|목적은|쪽은)\s+[^.?!]{2,35}(?:이었다|였다|뿐이었다)\.'
    r'|(?<![가-힣])그것은\s+[^.?!]{2,40}(?:이었다|였다|아니었다)\.'
)
EPI_CAP_L15 = 3.80        # 기성 44편 최대 3.64(서술 1만 자당), P90 2.45
EPI_READ_L15 = 2.45
ANTI_CAP_L15 = 1.00       # 기성 44편 최대 0.66, df 7/44
EONEU_CAP_L15 = 1.70      # 기성 44편 최대(어느 쪽+~쪽이었다) — verify_v47가 재확인
ANHATDA_CAP_L15 = 4.50    # 서술 문장 중 %, 기성 44편 최대 3.98, P90 3.38
ANHATDA_READ_L15 = 3.38
CLEFT_GEU_READ_L15 = 4.80  # 기성 44편 최대 4.80(서술 1만 자당)
# L15-R5 무따옴표 ', 하고' 인라인 발화·간접화법 압축 읽기 감시
UNQUOTED_HAGO_L15_RE = re.compile(
    r'[가-힣요다네야지까],\s*하고\s*(?:[가-힣]{1,5}\s+)?(?:말했|대답했|덧붙였|물었|들었|불렀|웃었|중얼|속삭|했|읊조|내뱉|던졌)'
    r'|[가-힣요다네야지까],\s*하는\s*(?:말|시늉|표정|얼굴|눈빛|목소리)'
)
INDIRECT_END_L15_RE = re.compile(
    r'(?:다고|라고|냐고|자고|으라고|달라고|보라고)(?:만|도|는)?\s*'
    r'(?:[가-힣]+\s+){0,2}?(?:했다|말했다|물었다|대답했다|대꾸했다|덧붙였다|전했다|적었다|썼다)\.$'
)
# L22-R2 다턴 의사대사 간접화법 문단 탐지 (대사 문단 상한 회피 Goodharting 방지)
IND_Q_L22_RE = re.compile(r'(?:냐고|자고|으라고|달라고|보라고|는지를?)\s*(?:[가-힣]+\s+){0,2}?(?:물었|건넸|채근했|따졌)')
IND_A_L22_RE = re.compile(
    r'(?:다고|라고|냐고|자고|라며|이라며)(?:만|도|는)?\s*'
    r'(?:[가-힣]+\s+){0,3}?(?:대답했|대꾸했|덧붙였|말했|전했|받았|얼버무렸|끄덕였|저었|중얼거렸|쏘아붙였)'
)
UNQUOTED_HAGO_READ_L15 = 1.38   # 기성 44편 P90 1.38(최대 5.36) -> 읽기 전용
INDIRECT_END_READ_L15 = 9.11    # 기성 44편 P90 9.11(최대 15.90), 인용대사 < 12%와 결합 시 읽기 전용

# =================================================================== 루프 16 (2026-11-29, v48)
# L16-R1 단일 발화 내 이종 화계(하오/합쇼/하게/해체) 충돌 탐지 (기성 44편 0/44)
DIAL_HAO_L16_RE = re.compile(
    r'(?:았소|었소|겠소|이오|하오|없소|있소|되오|마시오|보시오|주시오|쓰시오|믿소|말이오|뿐이오|때문이오|받으쇼|지르쇼|마쇼|보쇼|그리쇼)[.?!]'
)
DIAL_HAPSYO_L16_RE = re.compile(r'(?:습니다|습니까|십시오|입니다|입니까)[.?!]')
DIAL_HAGE_L16_RE = re.compile(
    r'(?:았네|었네|겠네|하네|이네|있네|없네|아닐세|걸세|일세|마시게|다스리게|남기게|멈추게|보세|주게|했나|봤나|왔나)[.?!]'
)
DIAL_HAGE_STRICT_L16_RE = re.compile(
    r'(?:아닐세|걸세|일세|마시게|다스리게|남기게|멈추게|보세|주게)[.?!]'
)
DIAL_HAE_L16_RE = re.compile(r'(?:았어|었어|했어|졌어|필요해|미안해|고마워|거야|잖아)[.?!]')
DIAL_HAE_WITH_HAO_L16_RE = re.compile(
    r'(?:았어|었어|했어|졌어|필요해|미안해|고마워|거야|잖아|거든|못\s*해|안\s*해|깨져|죽어|다쳐|알아|몰라|없어|있어)[.?!]'
)

# L16-R2 '손' 관용 환유·잉여 도구격·심리 술어 의인화 및 신체어 3,000자 국소 밀집 (기성 44편 최대 1.22/10k, 3k창 최대 12회)
SON_IDIOM_L16_RE = re.compile(
    r'(?:내|제|자기|자네|당신|그의|그녀의)\s*손(?:에|으로|에서|을\s*떠나)'
    r'|(?:내|제|자기|그의|그녀의)\s*손(?:이|은|도)\s*(?:더\s*|유난히\s*|괜히\s*)?(?:찝찝|부끄러|민망|죄스러|께름칙|꺼림칙)'
    r'|깨끗해질\s*손'
    r'|손으로\s*(?:직접\s*)?(?:짚|쥐|붙잡|틀어쥐)'
)
SON_IDIOM_CAP_L16 = 1.35
SON_IDIOM_READ_L16 = 0.80
BODY_WIN_WORDS_L16 = (
    '손', '눈', '얼굴', '고개', '어깨', '입', '입술', '숨', '가슴', '등',
    '무릎', '팔', '발', '다리', '머리', '목', '목덜미', '허리', '눈빛', '눈길',
)
BODY_WIN_FIX_L16 = 13     # 3,000자 슬라이딩 윈도우 내 동일 신체어 (기성 44편 최대 12, '손' 최대 9)
BODY_WIN_READ_L16 = 7

# L16-R3 퉁침 명사 4종 ('자리' · '쓰임' · '값' · '셈') 남용 상한 (기성 44편 실측 기반 0/44 FP)
JARI_ALL_L16_RE = re.compile(r'(?<![가-힣])자리(?=[가-힣]{0,3}(?:\s|[.,?!\u201d\u2019]|$))')
JARI_ABS_L16_RE = re.compile(
    r'(?:할|될|없는|있던|남은|비운|지킨|돌아갈|물러설|설|선|엎드린|닿은|빠진|끊긴|자른|지운|멈춘|떠난|비어\s*있는)\s*자리'
)
SSEUIM_L16_RE = re.compile(r'쓰임(?:새)?(?=[을를이가은는의에도만]|\s|[.,?!\u201d\u2019]|$)')
GAP_BARE_L16_RE = re.compile(r'(?<![가-힣])값(?=[을를이가은는의에도만]|\s|[.,?!\u201d\u2019]|$)')
SEM_IDIOM_L16_RE = re.compile(r'(?<![가-힣])셈(?:이|이었|인|이다|인가|이지|치고|으로)')
JARI_ALL_CAP_L16, JARI_ALL_READ_L16 = 7.00, 4.30     # 기성 44편 P90 4.23, max 6.89 (클로드 9.49~14.30)
JARI_ABS_CAP_L16, JARI_ABS_READ_L16 = 1.10, 0.55     # 기성 44편 P90 0.48, max 0.97
SSEUIM_CAP_L16 = 0.65                                 # 기성 44편 0/44 (1회 [읽기], 2회+ [고침])
GAP_BARE_CAP_L16, GAP_BARE_READ_L16 = 1.65, 0.75      # 기성 44편 P90 0.69, max 1.55
SEM_IDIOM_CAP_L16, SEM_IDIOM_READ_L16 = 1.65, 1.00    # 기성 44편 P90 0.97, max 1.55

# L16-R4 [클로드 중점·전 모델 공통] 맥락 무시 어거지 순우리말 치환 밀도 (기성 44편 P90 2.18, max 3.34)
PURE_KO_HARD_L16_RE = re.compile(r'색[을도]?\s*만[졌지져진]|갈무리[하해했할한]')  # 기성 44편 0/44
PURE_KO_SUB_L16_RE = re.compile(
    r'(?<![가-힣])물음(?=[을를이가은는의에도만]|\s|[.,?!]|$)'
    r'|(?<![가-힣])손수(?=\s)'
    r'|색[을도]?\s*만[졌지져진]'
    r'|걷어\s*냈|걷어\s*내|덜어\s*냈|덜어\s*내|밀어\s*넣'
    r'|되짚|곱씹|가늠[하해했할]|갈무리|매무새|매만[졌지져]'
    r'|언저리|(?<![가-힣])어귀|[가-힣]{2}께에|[가-힣]+자락'
    r'|일렁[였여이]|다독[였여이]|추스[르러렀]|보듬'
    r'|글월|배움터|일터|길잡이|보탬|(?<![가-힣])셈속|입길|나들목|갈음하|시나브로|바투'
)
PURE_KO_CAP_L16, PURE_KO_READ_L16 = 3.50, 2.25

# =================================================================== 루프 18 (v53, 2026-12-01)
# L18-R1 무대사 종결 원칙(사용자 명시 지시 외 0건) · L9-R6 친족+성명 동격/P1 조립공식 · L18-R3/R4 GPT 굿하트 외곽 포락선
KIN_FULLNAME_L18_RE = re.compile(
    r'(?<![가-힣])(?:엄마|어머니|아빠|아버지|언니|누나|오빠|형|남동생|여동생|아내|남편|이모|고모|삼촌)\s+'
    r'([가-힣]{3})(?:은|는|이|가|을|를|의|에게|와|과)(?![가-힣])'
)
KIN_STOP_L18 = frozenset({
    '이야기', '이력서', '일기장', '사장님', '선생님', '원장님', '교수님', '팀장님', '과장님', '부장님',
    '대리님', '주임님', '기사님', '변호사', '법무사', '기자들이', '사람들', '아이들', '언니들', '오빠들',
    '아저씨', '아주머', '아가씨', '친구들', '동생들', '강아지', '고양이', '자동차', '전화기', '목소리',
})
DOC_CTX_L18_RE = re.compile(
    r'(?:서류|계약서|자기소개서|자소서|이력서|사원증|명찰|명함|신분증|등기|영수증|송장|소환장|판결문|'
    r'고지서|명단|출석부|차트|진단서|위임장|장부|우편|수취인|발송인|예금주|통장|표지|현판|비석|묘지|'
    r'도록|기사|부고|호명|직함|성명|이름란|서명|부른|불렀|적힌|적혀|쓰여|인쇄|타이핑|발령)'
)
COOK_WEATH_L18_RE = re.compile(r'(?:비|빗줄기|바람|안개|새벽|저녁|오후|아침|늦가을|겨울|여름|봄|형광등|가로등|구름|폭염|장마|눈)')
COOK_MONEY_L18_RE = re.compile(r'(?:\d+\s*만\s*원|[일이삼사오육칠팔구십백천]+만\s*원|보증금|월세|미수금|일당|위약금|수수료|체납|선금|잔금)')
INDIR_L18_RE = re.compile(r'(?:다|라|냐|자|으라|달라|보라)고\s*(?:말했|했|물었|덧붙였|대답했|전했|설명했|속삭였|중얼거렸|적었|썼)다')
COG_STAMP_L18_RE = re.compile(r'(?:생각했다|여겼다|느꼈다|판단했다|짐작했다|것\s*같았다)[.?!]*$')
SURNAMES_CLS_L18 = ''.join(sorted(l8.SURNAMES))
P1_FULLNAME_L18_RE = re.compile(rf'(?<![가-힣])([{SURNAMES_CLS_L18}][가-힣]{{2}})(?:은|는|이|가|의)')
NP_SCOUNT_CV_FLOOR_L18, NP_SCOUNT_CV_READ_L18 = 0.35, 0.40
NP_CHARS_CV_FLOOR_L18, NP_CHARS_CV_READ_L18 = 0.36, 0.47
L23_INIT_CONN_RE = re.compile(
    r'^(?:그러나|하지만|그런데|그래서|그러니|그러니까|그러자|그러다|그러다가|그리고|그래도|다만|물론|오히려|결국|게다가|더구나|대신|반면|한편|즉|곧|마침내|이내|문득)\b'
)
L23_BACKROOM_KIT_RE = re.compile(
    r'(?<![가-힣])(?:복도|지하실|지하|철문|선반|상자|모니터|밸브|시멘트|문턱|봉투|카디건)(?=[을를이가은는에의로도만과와\s.,?!“”"\']|$)'
)
C_CHOKE_CAP_L18, C_CHOKE_READ_L18 = 3.80, 2.80
INDIR_CAP_L18, INDIR_READ_L18 = 16.50, 11.00
COG_STAMP_CAP_L18, COG_STAMP_READ_L18 = 14.50, 9.50
UI_1P_FLOOR_L18, UI_1P_READ_L18 = 30.0, 55.0

# =================================================================== 루프 21 (v57 Rev 1, 2026-12-02)
# L21-R1 len_cv 역유인 무생물 주어 단문 절단 (기성 44편 0/44) · L21-R2 상투 신체 공포 캡션 (기성 44편 P90=0.00, max=0.59/10k)
INANIM_CHOP_L21_RE = re.compile(
    r'^(?:냄비(?:\s*뚜껑|\s*물)?|주전자(?:\s*물)?|행주|수건|걸레|가위질|칼질|바늘|실밥|호스|수도꼭지|현관문|방문|문짝|서랍|뚜껑|'
    r'불꽃|가스불|보일러|냉장고|시계|초침|수조|유리병|찻잔|물컵|컵|숟가락|젓가락|국자|접시|식탁|의자|커튼|갈잎|낙엽|먼지|연기)'
    r'(?:이|가|은|는)\s*(?:[가-힣\s]{0,13}\s+)?(?:열렸다|닫혔다|걸렸다|잠겼다|떨어졌다|굴러떨어졌다|멈췄다|끓어올랐다|끓었다|'
    r'꺼졌다|켜졌다|식었다|굳었다|덮었다|스쳤다|울렸다|흔들렸다|기울었다|미끄러졌다)\.$'
)
SOMATIC_CLICHE_L21_RE = re.compile(
    r'(?:등허리가\s*오싹|등줄기[가에]\s*(?:서늘|식은땀|소름)|소름이\s*돋았|식은땀이\s*(?:배어|흘렀|솟았)|'
    r'심장이\s*(?:갈비뼈|명치|가슴|목구멍)[^.?!]{0,16}(?:두드렸|쿵쾅|방망이질|치받)|'
    r'숨통을\s*조였|숨이\s*턱\s*막혔|뱃속이\s*(?:묵직하게\s*)?(?:가라앉았|차갑게\s*식었)|'
    r'조바심이\s*[^.?!]{0,12}때렸|머릿속이\s*하얗게|등\s*뒤가\s*뻣뻣해졌)'
)
CHOP_CAP_L21 = 0.65
SOMATIC_CAP_L21 = 0.65
SEQ_THEN_CHAIN_RE = re.compile(r'^(?:그런\s*뒤(?:로)?|그러고는|그\s*뒤로)(?=[,\s])')
SEQ_THEN_READ_10K = 3.00
SEQ_THEN_FIX_10K = 4.50

# =================================================================== loop9 main()의 표(그대로 옮김)
QUANT_METRICS = [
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
L9_CONTROLS = [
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


def zero_specs() -> list:
    return (
        [(k, f'L6:{k}', 'strict') for k in l8.L6_ZERO]
        + [('l7z_' + k, f'L7:{k}', 'strict') for k in l8.L7_ZERO]
        + [('l8z_' + k, f'L8:{k}', 'strict') for k in l8.L8_ZERO]
        + [(k, f'L6:{k}', 'strict') for k in l8.BODY_DEFECT_PATS]
        + [('l9z_' + k, f'L9:{k}', 'pov3_strict' if k == 'geujeya_cog' else 'strict') for k in l9.L9_ZERO]
        + [('l9w_' + k, f'L9w:{k}', 'warn1') for k in l9.L9_WARN_ZERO]
        + [('full_name_once_v2', 'L9:full_name_once_v2', 'warn_name')]
    )


# =================================================================== 윤문지침의 숫자(2026-11-19 판)
# 1-4 ⑳, 1-3 ⑧ 바, 1-1 ④, 1-3 ⑩ ㅂ의 상한: (1만 자당 또는 100문장당 값, (적중 목록 키, 편당 횟수) 또는 None)
GUIDE_CAPS = {
    'cleft_time_10k': (0.70, ('cleft_time', 1)),
    'sent_end_aratda_10k': (2.20, ('sent_end_aratda', 3)),
    'got_aratda_10k': (1.03, ('got_aratda', 2)),
    'sent_end_gieokhaetda_10k': (0.80, ('sent_end_gieokhaetda', 1)),
    'orae_boatda_10k': (0.80, None),
    'orae_hancham_gaze_think_10k': (1.18, ('orae_hancham_gaze_think', 1)),
    'sent_init_daman_100s': (0.62, ('sent_init_daman', 2)),
    'sent_init_geuraedo_100s': (0.55, ('sent_init_geuraedo', 2)),
    'daneun_geosida_10k': (2.50, ('daneun_geosida', 3)),
    'heori_suk_gup_10k': (1.14, ('heori_suk_gup', 1)),
    'know_evasion_10k': (0.46, None),
    'handongan_gaze_silence_10k': (0.93, ('handongan_gaze_silence', 1)),
    'orae_hancham_handongan_10k': (1.59, None),
    'expl_geos_ieotda_10k': (0.60, ('expl_geos_ieotda', 1)),
    'cheoreom_speech_tag_10k': (0.61, ('cheoreom_speech_tag', 1)),
    'postposed_frag_10k': (0.80, ('postposed_frag', 1)),
    'sent_init_gedaga_100s': (0.50, ('sent_init_gedaga', 2)),
    'sent_init_geureoda_100s': (0.50, ('sent_init_geureoda', 2)),
    'q_eulkka_10k': (2.80, ('q_eulkka', 4)),
    'q_wh_eulkka_10k': (1.40, ('q_wh_eulkka', 2)),
    'household_jip_10k': (0.45, None),
    'complex_hangul_num_10k': (0.81, ('complex_hangul_num', 1)),
    'saram_copula_10k': (0.88, ('saram_copula', 1)),
    'narr_ge_doenda_10k': (0.70, None),
    'seuda_full_10k': (2.50, None),
    'hal_suneun_eop_10k': (0.80, ('hal_suneun_eop', 1)),
    'k_hands_eyes_10k': (10.14, None),
    'clock_10k': (2.36, ('asc_clock', 3)),
    'top1_body_10k': (12.77, None),
    'top3_body_10k': (29.06, None),
    'all_body_10k': (64.78, None),
    'orae_hancham_handongan_l9_10k': (1.59, None),
    'ind_multi_10k': (2.38, ('ind_multi', 3)),
    'ledger_strict_10k': (12.0, None),
}
COMPANION = {
    'prop_action_10k', 'measure_verbs_10k', 'conj_hajiman_100s',
    'k_hands_eyes_10k', 'top1_body_10k', 'top3_body_10k', 'all_body_10k', 'heori_suk_gup_10k',
}  # 함께 보는 참고 지표: 읽기만(동의어 억지 치환 금지; pal_noun_10k는 '손->팔' 치환 풍선 방지를 위해 MAX 초과 시 실판정)
BODY_CAPS = {'엄지': (0.70, 1, False), '손끝': (0.70, None, False), '눈썹': (0.70, None, False), '주먹': (1.50, None, True)}  # (상한, 편당, 소재 예외 허용)
BARE_SON_FLOOR = 0.80
ZERO_READ = {'jari_neoh', 'eodiedo_eop', 'adj_pron_dup'}  # 1-4 ㉑: 범위 안이나 문맥상 직역·비문이면 고침
WARN1_BODY = {'body_know_obj', 'body_circumlocution'}  # 1-3 ⑧ 라 ③④: 0 지향(기성 최대 1)


# =================================================================== 측정
def narr_pairs(d: Doc) -> list:
    return [(pi, s.strip()) for pi, p in enumerate(d.P, 1) for k, s in p['all'] if k == 'n' and s.strip()]


def measure_lite(d: Doc, motifs=frozenset()):
    M, H, bcnt, q_sum, M_asc = l9.measure_doc_l9(d)
    X, HX = {}, {}
    nc = max(1, d.narr_chars)
    p10k = lambda c: round(10000.0 * c / nc, 3)  # noqa: E731
    nps = narr_pairs(d)
    for k in FLOOR_OFF_KEYS:
        X['asc_' + k] = M_asc[k]
    # 48-R1 물음 꼴 해설
    qs = [(pi, s) for pi, s in nps if s.rstrip('”’"\' ').endswith('?')]
    seol = [(pi, l8.narr_q_subtype(s)[:2], s) for pi, s in qs if l8.narr_q_subtype(s).startswith(('F4', 'F5', 'F6'))]
    HX['q_seol'] = seol
    X['q_seol_10k'] = p10k(len(seol))
    binq = []
    for pi, p in enumerate(d.P, 1):
        seq = [s.strip() for s in p['narr']]
        for i, s in enumerate(seq):
            if s.rstrip('”’"\' ').endswith('?') and ('아니면' in s or (i + 1 < len(seq) and seq[i + 1].startswith('아니면'))):
                binq.append((pi, '아니면', s))
    HX['q_binary'] = binq
    expl = [(pi, nm + ':' + m.group(0), s) for pi, s in nps for nm, pat in EXPL_PATS.items() for m in pat.finditer(s)]
    HX['expl_cliche'] = expl
    X['expl_cliche_cnt'] = len(expl)
    rq = measure_q11(d)
    q12 = sum(1 for _, syn, _, _ in rq['qs'] if syn[:2] in ('Q1', 'Q2'))
    X['q11_cnt'] = len(rq['qs'])
    X['q11_q12_cnt'] = q12
    X['q11_q12_share'] = round(100.0 * q12 / len(rq['qs']), 1) if rq['qs'] else 0.0
    X['q11_q12_10k'] = p10k(q12)
    p45 = [(pi, syn + '|' + prag, s) for pi, syn, prag, s in rq['qs'] if prag[:2] in ('P4', 'P5')]
    HX['q11_p45'] = p45
    HX['q11_all'] = [(pi, syn + '|' + prag, s) for pi, syn, prag, s in rq['qs']]
    X['q11_p45_10k'] = p10k(len(p45))
    X['q11_dot_q'] = rq['dot_q_cnt']
    selfans = []
    for pi, p in enumerate(d.P, 1):
        ns = [s.strip() for s in p['narr']]
        for a, b in zip(ns, ns[1:]):
            if a.rstrip("’'”").endswith('?') and re.match(r'아니(?:,|\s)', b):
                selfans.append((pi, '물음 뒤 아니', a + ' / ' + b))
    HX['self_answer'] = selfans
    # 48-R2 호칭의 거리
    kin = []
    for pi, p in enumerate(d.P, 1):
        for k, t in p['spans']:
            if k != 'n':
                continue
            for m in KIN_RE.finditer(t):
                w = m.group(1)
                if w == '부친' and (BUCHIN_VERB_AFTER.match(t[m.end():]) or OBJ_BEFORE.search(t[:m.start()])):
                    continue
                kin.append((pi, w, t[max(0, m.start() - 40): m.end() + 40]))
    HX['kin'] = kin
    X['kin_cnt'] = len(kin)
    # 48-R3 쉼표
    X['comma_per1k'] = M_asc['comma_per1k']
    longs = [s for _, s in nps if len(s) > 70]
    X['long_nocomma_pct'] = round(100.0 * sum(1 for s in longs if ',' not in s) / max(1, len(longs)), 2)
    X['long_n'] = len(longs)
    HX['commas'] = [(pi, '', s) for pi, s in nps if ',' in s]
    # 48-R4 명사 종결(루프 11의 strict_np v3)과 무동사 명사구 문단(루프 10)
    rn = classify_np(d)
    for k in ('strict_np_pct', 'strict_np_10k', 'mod_np_10k', 'para_end_np_10k', 'para_start_np_10k', 'unanchored_10k', 'np_consec_pairs'):
        X[k] = rn[k]
    for k, v in rn['lists'].items():
        HX[k] = v
    pnp = []
    for pi, p in enumerate(d.P, 1):
        if p['is_dial'] or not p['narr']:
            continue
        if all(is_pure_np_sent(s) for s in p['narr']) and sum(len(s) for s in p['narr']) >= 12:
            pnp.append((pi, '무동사 문단', p['text']))
    HX['pure_np_para'] = pnp
    X['pure_np_para_cnt'] = len(pnp)
    # 루프 10
    ma = [(pi, '초단문', s) for pi, s in nps if len(s) <= 18 and MICRO_ATMOS_RE.match(s)]
    HX['micro_atmos'] = ma
    X['micro_atmos_cnt'] = len(ma)
    X['micro_atmos_10k'] = p10k(len(ma))
    qid = []
    for pi, p in enumerate(d.P, 1):
        if p['is_dial']:
            continue
        t = p['text'].strip()
        if QUOTED_ID_FRAG.match(t):
            qid.append((pi, '따옴표 신분증', t))
    HX['quoted_id_frag'] = qid
    X['quoted_id_frag_cnt'] = len(qid)
    kg = []
    for pi, p in enumerate(d.P, 1):
        ns = [s.strip() for s in p['narr'] if s.strip()]
        for i, s in enumerate(ns):
            if KKOL_GYEOK.search(s):
                kg.append((pi, '문단 끝' if i == len(ns) - 1 else '문단 안', s))
    HX['kkol_gyeok'] = kg
    sg = [] if '소매' in motifs else [(pi, m.group(0), s) for pi, s in nps for m in SOMAE_GRAB.finditer(s)]
    HX['somae_grab'] = sg
    X['somae_grab_cnt'] = len(sg)
    for k, pat in L10_QUANT.items():
        hs = [(pi, m.group(0), s) for pi, s in nps for m in pat.finditer(s)]
        HX[k] = hs
        X[k + '_10k'] = p10k(len(hs))
    # 루프 11
    bwe = []
    for pi, s in nps:
        ms = list(BINARY_WONDER_EXT.finditer(s))
        if ms:
            bwe += [(pi, m.group(0)[:30], s) for m in ms]
        else:
            m2 = BINARY_WONDER_EXT_ALT.search(s)
            if m2 and has_rieul(s[m2.start()]):
                bwe.append((pi, m2.group(0)[:30], s))
    HX['binary_wonder_ext'] = bwe
    pq, dd = [], []
    for idx, p in enumerate(d.P):
        if idx > 0 and d.P[idx - 1]['is_dial'] and not p['is_dial']:
            t = p['text'].strip()
            if PSEUDO_RE.search(t[:60]):
                pq.append((idx + 1, '가짜 반전', t))
            if DAEDAP.search(t[:45]):
                dd.append((idx + 1, '대사 뒤 대답 대신', t))
    HX['pseudo_quote_fakeout'] = pq
    HX['daedap_after_dial'] = dd
    X['daedap_all_cnt'] = sum(len(DAEDAP.findall(s)) for _, s in nps)
    HX['sogeuro_after_quote'] = [(pi, m.group(0), t) for pi, p in enumerate(d.P, 1) for k, t in p['spans'] if k == 'n'
                                 for m in SOGEURO_AFTER_QUOTE.finditer(t)]
    HX['hyeoga_chatda'] = [(pi, m.group(0), s) for pi, s in nps for m in HYEOGA.finditer(s)]
    HX['hilkkeut_neg'] = [(pi, m.group(0), s) for pi, s in nps for m in HILKKEUT.finditer(s)]
    yh = [(pi, '연신', s) for pi, s in nps for _ in YEONSIN.finditer(s)]
    HX['yeonsin'] = yh
    X['yeonsin_cnt'] = len(yh)
    # 루프 12 (평서형 동기 해부·사후 덕목 재명명·수단 은유)
    mrn, ims, mds = [], [], []
    core_dissect = {'인과종결', '환산종결', '재규정부정', '수단은유'}
    for pi, p in enumerate(d.P, 1):
        if p['is_dial'] or not p['narr']:
            continue
        ns = [s.strip() for s in p['narr'] if s.strip()]
        coded = []
        for idx, s in enumerate(ns):
            if MORAL_RELABEL_NEG_RE.search(s):
                mrn.append((pi, '덕목재명명부정', s))
            for m in INSTR_META_SAMA_RE.finditer(s):
                ims.append((pi, m.group(0), s))
            cats = set()
            if CAUSAL_DISSECT_END_RE.search(s):
                cats.add('인과종결')
            if VERDICT_DISSECT_END_RE.search(s):
                cats.add('환산종결')
            if MODAL_DISSECT_END_RE.search(s):
                cats.add('추단종결')
            if MORAL_RELABEL_NEG_RE.search(s) or REDEF_NEG_END_RE.search(s):
                cats.add('재규정부정')
            if INSTR_META_SAMA_RE.search(s):
                cats.add('수단은유')
            if cats:
                coded.append((idx, cats, s))
        for start in range(len(ns)):
            win = [x for x in coded if start <= x[0] <= start + 4]
            ucats = set().union(*(x[1] for x in win)) if win else set()
            ccnt = sum(1 for x in win if x[1] & core_dissect)
            if len(win) >= 3 and len(ucats) >= 2 and ccnt >= 2:
                mds.append((pi, '+'.join(sorted(ucats)), ' / '.join(x[2] for x in win)))
                break
    HX['moral_relabel_neg'] = mrn
    HX['instr_metaphor_sama'] = ims
    HX['motive_dissect_stack'] = mds
    X['moral_relabel_neg_cnt'] = len(mrn)
    X['instr_metaphor_sama_cnt'] = len(ims)
    X['motive_dissect_stack_cnt'] = len(mds)
    # 루프 13 (과잉 명료화·교실 문답·층위 등호·복선 환기 자막 차단)
    qa_echo, eq_stamp, dial_diag, prop_cap = [], [], [], []
    dial_paras = [(pi, p['text'].strip()) for pi, p in enumerate(d.P, 1) if p['is_dial'] and p['text'].strip()]
    for idx, (pi, txt) in enumerate(dial_paras):
        if QA_SUMMARY_DIAL_RE.search(txt):
            qa_echo.append((pi, '교실문답요약', txt))
        elif QA_SUMMARY_TAIL_RE.search(txt):
            for npi, ntxt in dial_paras[idx + 1: idx + 3]:
                if npi - pi <= 3 and QA_CONFIRM_NEXT_RE.search(ntxt):
                    qa_echo.append((pi, '교실문답응수', txt + ' / ' + ntxt))
                    break
        m_dd = DIAL_SELF_DIAG_RE.search(txt)
        if m_dd:
            dial_diag.append((pi, m_dd.group(0), txt))
    for pi, s in nps:
        m_eq = LAYER_EQ_STAMP_RE.search(s)
        if m_eq:
            eq_stamp.append((pi, m_eq.group(0), s))
        m_pr = PROP_REMINDER_CAP_RE.search(s)
        if m_pr:
            prop_cap.append((pi, m_pr.group(0), s))
    HX['qa_confirm_echo'] = qa_echo
    HX['layer_eq_stamp'] = eq_stamp
    HX['dial_self_diag'] = dial_diag
    HX['prop_reminder_caption'] = prop_cap
    X['qa_confirm_echo_cnt'] = len(qa_echo)
    X['layer_eq_stamp_cnt'] = len(eq_stamp)
    X['dial_self_diag_cnt'] = len(dial_diag)
    X['prop_reminder_caption_cnt'] = len(prop_cap)
    # 루프 14 (문장 호흡 탄성·종속 연결어미 하한·장문단 요약 단조로움·대사 느낌표 차단)
    X['len_cv'] = float(M_asc['len_cv'])
    X['clause3_pct'] = float(M_asc['clause3_pct'])
    X['conn_neunde_10k'] = float(M_asc['conn_neunde_10k'])
    X['conn_myeonseo_10k'] = float(M_asc['conn_myeonseo_10k'])
    X['conn_nm_sum_10k'] = round(X['conn_neunde_10k'] + X['conn_myeonseo_10k'], 3)
    mono_paras = []
    for pi, p in enumerate(d.P, 1):
        if p['is_dial'] or any(k == 'd' for k, _ in p['spans']):
            continue
        ss = [s.strip() for s in p['narr'] if len(s.strip()) >= 4]
        if len(ss) >= 7:
            lens = [len(s) for s in ss]
            cv_p = statistics.pstdev(lens) / max(1.0, statistics.mean(lens))
            short_n = sum(1 for ln_s in lens if ln_s <= 18)
            top_r = sum(1 for s in ss if TOPIC_OPEN_L14_RE.match(s)) / len(ss)
            cop_n = sum(1 for s in ss if EXPL_COP_L14_RE.search(s))
            bridged_r = sum(1 for s in ss if SUB_BRIDGE_L14_RE.search(s)) / len(ss)
            if cv_p < 0.40 and short_n == 0 and bridged_r <= 0.12 and top_r >= 0.50 and (cop_n / len(ss)) >= 0.20:
                mono_paras.append((pi, f'{len(ss)}문장 cv={cv_p:.2f} 은/는={top_r:.0%} 해설={cop_n}', p['text'].strip()))
    HX['para_mono_report'] = mono_paras
    X['para_mono_report_cnt'] = len(mono_paras)
    pol_excl, dial_excl = [], []
    dial_sent_total = 0
    for pi, p in enumerate(d.P, 1):
        for k, s in p['all']:
            if k == 'd' and s.strip():
                dial_sent_total += 1
        for k, t in p['spans']:
            if k != 'd':
                continue
            for m_pe in POLITE_EXCL_L14_RE.finditer(t):
                pol_excl.append((pi, m_pe.group(0), t.strip()))
            if '!' in t:
                for _ in range(t.count('!')):
                    dial_excl.append((pi, '!', t.strip()))
    HX['polite_excl'] = pol_excl
    HX['dial_excl_all'] = dial_excl
    X['polite_excl_cnt'] = len(pol_excl)
    X['dial_excl_cnt'] = len(dial_excl)
    X['dial_sent_total'] = dial_sent_total
    X['dial_excl_pct'] = round(100.0 * len(dial_excl) / max(1, dial_sent_total), 2)
    # 루프 15 (경구·대구·양자 판별 불능·부정 종결 과밀 — 마지막 문단 P_last의 비대사 성찰 종결은 면책)
    epi = []
    abort_epi = []
    n_dp = len(d.P)
    for pi, p in enumerate(d.P, 1):
        if pi == n_dp or p['is_dial'] or not p['narr']:
            continue
        ss = [s.strip() for s in p['narr'] if s.strip()]
        if len(ss) >= 3:
            last = ss[-1]
            if len(last) <= 26 and not VERB_YEOTDA_EXCL_L15.search(last) and PARA_EPI_END_L15_RE.search(last):
                epi.append((pi, '문단 끝 단정', last))
        if len(ss) >= 2 and PARA_ABORT_END_L15B_RE.search(ss[-1]):
            abort_epi.append((pi, '인지 차단·포기 종결', ss[-1]))
    HX['para_epigram_end'] = epi
    X['para_epigram_end_10k'] = p10k(len(epi))
    HX['para_abort_end'] = abort_epi
    X['para_abort_end_10k'] = p10k(len(abort_epi))
    sym_cop = [(pi, '배분 대구', s) for pi, s in nps if SYM_COP_PAIR_L15_RE.search(s)]
    anti_map = {}
    for pi, s in nps:
        if SYM_COP_PAIR_L15_RE.search(s):
            anti_map[(pi, s)] = '배분 대구'
        elif SYM_NEG_DO_L15_RE.search(s):
            anti_map[(pi, s)] = '부정 대구'
        elif GEN_ANTITHESIS_L15_RE.search(s):
            anti_map[(pi, s)] = '반의 대조'
    anti = [(pi, tag, s) for (pi, s), tag in anti_map.items()]
    HX['sym_cop_pair'] = sym_cop
    HX['antithesis_pair'] = anti
    X['sym_cop_pair_cnt'] = len(sym_cop)
    X['antithesis_pair_cnt'] = len(anti)
    X['antithesis_pair_10k'] = p10k(len(anti))
    garil = [(pi, m.group(0), s) for pi, s in nps for m in GARIL_SU_EOP_L15_RE.finditer(s)]
    eoneu = [(pi, m.group(0), s) for pi, s in nps for m in EONEU_JJOK_L15_RE.finditer(s)]
    HX['garil_su_eop'] = garil
    HX['eoneu_jjok'] = eoneu
    X['garil_su_eop_cnt'] = len(garil)
    X['eoneu_jjok_10k'] = p10k(len(eoneu))
    anh = [(pi, '~지 않았다.', s) for pi, s in nps if ANHATDA_END_L15_RE.search(s)]
    HX['anhatda_end'] = anh
    X['anhatda_end_pct'] = round(100.0 * len(anh) / max(1, len(nps)), 2)
    cg = [(pi, m.group(0)[:20], s) for pi, s in nps for m in CLEFT_GEU_L15_RE.finditer(s)]
    HX['cleft_geu'] = cg
    X['cleft_geu_10k'] = p10k(len(cg))
    dial_chars = sum(len(t) for p in d.P for k, t in p['spans'] if k == 'd')
    X['dial_char_pct'] = round(100.0 * dial_chars / max(1, d.full_chars), 2)
    uh = [(pi, m.group(0), s) for pi, s in nps for m in UNQUOTED_HAGO_L15_RE.finditer(s)]
    ie = [(pi, m.group(0), s) for pi, s in nps for m in INDIRECT_END_L15_RE.finditer(s)]
    HX['unquoted_hago'] = uh
    X['unquoted_hago_10k'] = p10k(len(uh))
    HX['indirect_speech_end'] = ie
    X['indirect_speech_end_10k'] = p10k(len(ie))
    # 루프 16 (v48: 대사 화계 충돌 · 신체어 국소 밀집/'손' 환유 · '자리/쓰임/값/셈' 상한 · 어거지 순우리말 치환)
    fc = max(1, d.full_chars)
    f10k = lambda c: round(10000.0 * c / fc, 3)  # noqa: E731
    full_txt = '\n\n'.join(p['text'] for p in d.P)

    dial_mix = []
    for pi, p in enumerate(d.P, 1):
        for k, t in p['spans']:
            if k != 'd':
                continue
            q = t.strip().strip('“”"')
            if len(q) > 240 or '‘' in q or "'" in q:
                continue
            has_hao = bool(DIAL_HAO_L16_RE.search(q))
            has_hap = bool(DIAL_HAPSYO_L16_RE.search(q))
            has_hage = bool(DIAL_HAGE_L16_RE.search(q))
            has_hage_strict = bool(DIAL_HAGE_STRICT_L16_RE.search(q))
            has_hae = bool(DIAL_HAE_L16_RE.search(q))
            has_hae_vs_hao = has_hae or bool(DIAL_HAE_WITH_HAO_L16_RE.search(q))
            if (has_hao and has_hap) or (has_hao and has_hage) or (has_hao and has_hae_vs_hao) or (has_hap and has_hage) or (has_hage_strict and has_hae):
                tags = [nm for nm, flg in (('하오', has_hao), ('합쇼', has_hap), ('하게', has_hage), ('해', has_hae_vs_hao if has_hao else has_hae)) if flg]
                dial_mix.append((pi, '+'.join(tags), t.strip()))
    HX['dial_reg_mix'] = dial_mix
    X['dial_reg_mix_cnt'] = len(dial_mix)

    son_id = []
    for pi, p in enumerate(d.P, 1):
        for m_si in SON_IDIOM_L16_RE.finditer(p['text']):
            son_id.append((pi, m_si.group(0), p['text'].strip()))
    HX['son_idiom'] = son_id
    X['son_idiom_10k'] = f10k(len(son_id))

    body_win_hits = []
    for bw in BODY_WIN_WORDS_L16:
        if bw in motifs:
            continue
        rx_bw = re.compile(rf'(?<![가-힣]){re.escape(bw)}(?=(?:을|를|이|가|은|는|의|에|도|로|으로|만|부터|까지|조차|마저|에는|에서)(?![가-힣])|\s|[.,?!\u201d\u2019]|$)')
        pos = [m_bw.start() for m_bw in rx_bw.finditer(full_txt)]
        mx_w, mx_pos, j_w = 0, 0, 0
        for i_w in range(len(pos)):
            while pos[i_w] - pos[j_w] > 3000:
                j_w += 1
            if i_w - j_w + 1 > mx_w:
                mx_w = i_w - j_w + 1
                mx_pos = pos[j_w]
        if mx_w >= BODY_WIN_READ_L16:
            p_approx = full_txt[:mx_pos].count('\n\n') + 1
            body_win_hits.append((p_approx, f'{bw} 3k창={mx_w}회', full_txt[mx_pos:mx_pos + 120].replace('\n', ' ')))
    HX['body_win_cluster'] = body_win_hits
    X['body_win_max'] = max([int(re.search(r'=(\d+)회', x[1]).group(1)) for x in body_win_hits], default=0)

    def _collect_full(rx):
        out_l = []
        for pi, p in enumerate(d.P, 1):
            for mm in rx.finditer(p['text']):
                out_l.append((pi, mm.group(0), p['text'].strip()))
        return out_l

    jari_all_h = _collect_full(JARI_ALL_L16_RE)
    jari_abs_h = _collect_full(JARI_ABS_L16_RE)
    sseuim_h = _collect_full(SSEUIM_L16_RE)
    gap_bare_h = _collect_full(GAP_BARE_L16_RE)
    sem_id_h = _collect_full(SEM_IDIOM_L16_RE)
    pure_hard_h = _collect_full(PURE_KO_HARD_L16_RE)
    pure_sub_h = _collect_full(PURE_KO_SUB_L16_RE)

    HX['jari_all'] = jari_all_h
    HX['jari_abs'] = jari_abs_h
    HX['sseuim'] = sseuim_h
    HX['gap_bare'] = gap_bare_h
    HX['sem_idiom'] = sem_id_h
    HX['pure_ko_hard'] = pure_hard_h
    HX['pure_ko_sub'] = pure_sub_h

    X['jari_all_10k'] = f10k(len(jari_all_h))
    X['jari_abs_10k'] = f10k(len(jari_abs_h))
    X['sseuim_10k'] = f10k(len(sseuim_h))
    X['sseuim_cnt'] = len(sseuim_h)
    X['gap_bare_10k'] = f10k(len(gap_bare_h))
    X['sem_idiom_10k'] = f10k(len(sem_id_h))
    X['pure_ko_hard_cnt'] = len(pure_hard_h)
    X['pure_ko_sub_10k'] = f10k(len(pure_sub_h))

    # 루프 21 (v57 Rev 1: 무생물 주어 단문 절단 · 상투 신체 공포 캡션)
    inanim_chops = [(pi, '무생물단문', s) for pi, s in nps if len(s) <= 22 and INANIM_CHOP_L21_RE.match(s)]
    somatic_cliches = [(pi, m.group(0), s) for pi, s in nps for m in SOMATIC_CLICHE_L21_RE.finditer(s)]
    HX['inanim_chop'] = inanim_chops
    HX['somatic_cliche'] = somatic_cliches
    X['inanim_chop_cnt'] = len(inanim_chops)
    X['inanim_chop_10k'] = p10k(len(inanim_chops))
    X['somatic_cliche_cnt'] = len(somatic_cliches)
    X['somatic_cliche_10k'] = p10k(len(somatic_cliches))
    seq_then_hits = [(pi, m.group(0), s) for pi, s in nps for m in [SEQ_THEN_CHAIN_RE.match(s)] if m]
    HX['seq_then_chain'] = seq_then_hits
    X['seq_then_chain_cnt'] = len(seq_then_hits)
    X['seq_then_chain_10k'] = p10k(len(seq_then_hits))

    # 루프 22 (v62: 다턴 의사대사 간접화법 문단 탐지 — 따옴표 없는 6문장 창 내 질문>=1 + 응답/첨언>=2)
    pseudo_dial_fix: list[tuple] = []
    pseudo_dial_read: list[tuple] = []
    for pi, p_obj in enumerate(d.P, 1):
        ptxt = p_obj['text'].strip()
        if not ptxt or ptxt.startswith('* ') or '“' in ptxt or '"' in ptxt or len(ptxt) > 950:
            continue
        p_sents = [s.strip() for s in re.split(r'(?<=[.?!])\s+(?=[^\s])', ptxt) if s.strip()]
        best_tot = 0
        for wi in range(len(p_sents)):
            win = p_sents[wi:wi + 6]
            q_c = sum(1 for s in win if IND_Q_L22_RE.search(s))
            a_c = sum(1 for s in win if IND_A_L22_RE.search(s))
            t_c = sum(1 for s in win if (IND_Q_L22_RE.search(s) or IND_A_L22_RE.search(s)))
            if q_c >= 1 and a_c >= 2 and t_c >= 3 and t_c > best_tot:
                best_tot = t_c
        if best_tot >= 4:
            pseudo_dial_fix.append((pi, f'의사대사 {best_tot}턴', ptxt[:150]))
        elif best_tot == 3:
            pseudo_dial_read.append((pi, f'의사대사 {best_tot}턴', ptxt[:150]))
    if len(pseudo_dial_read) >= 2:
        pseudo_dial_fix.extend(pseudo_dial_read)
        pseudo_dial_read = []
    HX['pseudo_dial_fix'] = pseudo_dial_fix
    HX['pseudo_dial_read'] = pseudo_dial_read
    X['pseudo_dial_fix_cnt'] = len(pseudo_dial_fix)
    X['pseudo_dial_read_cnt'] = len(pseudo_dial_read)
    return M, H, bcnt, q_sum, M_asc, X, HX


# =================================================================== 기준 파일
def build_ref(ref_set: str) -> dict:
    authors = REF_SETS[ref_set]
    base = ROOT / '기성작가'
    rows, files = [], []
    for a in authors:
        for w in sorted((base / a).glob('*.md')):
            d = Doc(w)
            M, _, _, _, _, X, _ = measure_lite(d)
            vals = {k: v for k, v in list(M.items()) + list(X.items()) if isinstance(v, (int, float)) and not isinstance(v, bool)}
            rows.append({'work': f'{a}/{w.stem}', 'person': M['person'], 'V': vals})
            files.append(f'{a}/{w.name}')
    keys = sorted({k for r in rows for k in r['V']})
    stats = {}
    for k in keys:
        for grp, sel in (('all', rows), ('1p', [r for r in rows if r['person'] == 1]), ('3p', [r for r in rows if r['person'] == 3])):
            vals = [float(r['V'][k]) for r in sel if k in r['V']]
            if vals:
                stats.setdefault(k, {})[grp] = l8.summarize(vals)
    return {'tool': 'loop10_lite_check.py ' + TOOL_DATE, 'built': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'ref_set': ref_set, 'authors': authors, 'files': files, 'n_works': len(rows),
            'person_split': {'1p': sum(r['person'] == 1 for r in rows), '3p': sum(r['person'] == 3 for r in rows)},
            'stats': stats, 'works': rows}


# =================================================================== 판정과 출력
def fmt_hits(hs, limit, width=150):
    out = []
    for pi, tok, s in (hs if limit is None else hs[:limit]):
        out.append(f'    P{pi} [{tok}] {str(s)[:width]}')
    if limit is not None and len(hs) > limit:
        out.append(f'    … 외 {len(hs) - limit}건(--dump-hits로 모두 본다)')
    return out


def check(path: Path, ref: dict, motifs: set, args) -> list:
    st = ref['stats']
    nref = ref['n_works']
    d = Doc(path)
    M, H, bcnt, q_sum, M_asc, X, HX = measure_lite(d, frozenset(motifs))
    person = int(M['person'])
    pg = '1p' if person == 1 else '3p'
    limit = None if args.dump_hits else 5
    len_scale = max(1, round(M['full_chars'] / 18000.0))
    fix, read = [], []
    L = []
    L.append('=' * 72)
    L.append(f'## 원고: {path.name} ({person}인칭, 서술 {M["narr_chars"]}자, 전체 {M["full_chars"]}자, 문단 {M["n_paras"]}, 서술문장 {M["n_narr_sents"]})')

    def S(k, g='all'):
        return st.get(k, {}).get(g) or st.get(k, {}).get('all')

    body = []  # 본문 줄은 나중에 요약 뒤에 붙인다
    # ---------------------------------------------------- 48루프 네 결함
    body.append('')
    body.append('### [48루프 네 결함(후행 1-5 (16))]')
    s_seol = S('q_seol_10k')
    v = X['q_seol_10k']
    tag = '고침' if v > s_seol['max'] else ('읽기' if HX['q_seol'] else '')
    body.append(f'- 48-R1 설의형 물음(-는가?/-던가?/-건가?, loop8 F4·F5·F6): {len(HX["q_seol"])}건, {v:.2f}/1만 자 (기성 최대 {s_seol["max"]:.2f}) {("[" + tag + "]") if tag else ""}')
    if tag == '고침':
        fix.append(f'48-R1 설의형 물음 {v:.2f} > 기성 최대 {s_seol["max"]:.2f}')
    if HX['q_seol']:
        read.append(f'48-R1 설의형 물음 {len(HX["q_seol"])}건')
        body += fmt_hits(HX['q_seol'], limit)
    sh = X['q11_q12_share']
    t12 = '고침' if X['q11_cnt'] >= 3 and sh > 50.0 else ''
    body.append(f'- 48-R1·L8-R2 문어 자문 묶음(루프 11 Q1+Q2: -을까/-것일까/-는가/-던가/-건가?): 서술 물음표 {X["q11_cnt"]}문장 가운데 {X["q11_q12_cnt"]} ({sh:.1f}%), 마침표 자문 {X["q11_dot_q"]} {"[고침: 문어 자문 편중(셋 이상, 50% 초과)]" if t12 else ""}')
    if t12:
        fix.append(f'문어 자문 편중 {X["q11_q12_cnt"]}/{X["q11_cnt"]} ({sh:.1f}%)')
    for key, lbl in (('q11_p45', '물음 화용 P4·P5(전개 예고, 설의·양자택일·주제)'), ('q_binary', '양자택일 물음(아니면)'),
                     ('self_answer', '물음 뒤 자문자답(아니,)'), ('expl_cliche', '해설·상투 은유 후보')):
        hs = HX[key]
        body.append(f'- 48-R1 {lbl}: {len(hs)}건 {"[읽기]" if hs else ""}')
        if hs:
            read.append(f'48-R1 {lbl} {len(hs)}건')
            body += fmt_hits(hs, limit)
    body.append(f'- 48-R2 서술의 한자어 가족 호칭: {len(HX["kin"])}건 {"[읽기]" if HX["kin"] else ""}')
    if HX['kin']:
        read.append(f'48-R2 한자어 가족 호칭 {len(HX["kin"])}건')
        body += fmt_hits(HX['kin'], limit)
    sc = S('comma_per1k')
    sl = S('long_nocomma_pct')
    over = X['comma_per1k'] < sc['min'] or X['long_nocomma_pct'] > sl['max']
    body.append(f'- 48-R3 쉼표: 1천 자당 {X["comma_per1k"]:.2f}(기성 최솟값 {sc["min"]:.2f}), 쉼표 없는 70자 초과 서술 문장 {X["long_nocomma_pct"]:.1f}% / {X["long_n"]}문장(기성 최댓값 {sl["max"]:.1f}%) {"[읽기: 과삭제 점검]" if over else ""}. 쉼표 든 서술 문장 {len(HX["commas"])}개는 --commas 목록으로 하나씩 읽는다(하한 없음).')
    if over:
        read.append('48-R3 쉼표 과삭제 점검')
    sp = X['strict_np_pct']
    body.append(f'- 48-R4 순수 명사 종결(루프 11 strict_np v3): 서술 문장의 {sp:.2f}% / {X["strict_np_10k"]:.2f} per 1만 자 (기성 {pg} 중앙 {S("strict_np_pct", pg)["med"]:.2f}%, 읽는 선 3.0%) {"[읽기]" if sp > 3.0 else ""}')
    if sp > 3.0:
        read.append(f'48-R4 순수 명사 종결 {sp:.2f}% > 3.0%')
    for key, lst, lbl in (('mod_np_10k', 'mod_np', '관형절 캡션 명사구'), ('para_end_np_10k', 'para_end_np', '문단 끝 명사구')):
        s = S(key, pg)
        v = X[key]
        hit = v > s['p90']
        body.append(f'- 48-R4 {lbl}: {len(HX[lst])}건, {v:.2f}/1만 자 (기성 {pg} P90 {s["p90"]:.2f}) {"[읽기: P90 위]" if hit else ""}')
        if hit:
            read.append(f'48-R4 {lbl} {v:.2f} > P90 {s["p90"]:.2f}')
            body += fmt_hits(HX[lst], limit)
    s = S('pure_np_para_cnt')
    v = X['pure_np_para_cnt']
    tag = '고침' if v > s['max'] else ('읽기' if v else '')
    body.append(f'- 48-R4 무동사 명사구 문단(루프 10): {v}개 (기성 최대 {s["max"]:.0f}) {("[" + tag + "]") if tag else ""}')
    if tag == '고침':
        fix.append(f'무동사 명사구 문단 {v} > 기성 최대 {s["max"]:.0f}')
    if v:
        read.append(f'48-R4 무동사 명사구 문단 {v}개')
        body += fmt_hits(HX['pure_np_para'], limit)
    for key, lbl in (('np_pairs', '잇단 명사구(근사)'), ('unanchored', '앞뒤와 낱말을 나누지 않는 명사구(근사)')):
        hs = HX[key]
        body.append(f'- 48-R4 {lbl}: {len(hs)}건 {"[읽기]" if hs else ""}')
        if hs:
            read.append(f'48-R4 {lbl} {len(hs)}건')
            body += fmt_hits(hs, limit)
    if args.dump_hits and HX['strict_np']:
        body.append('- 48-R4 순수 명사 종결 전체(자리: START/MID/END/SOLO)')
        body += fmt_hits(HX['strict_np'], None)
    # ---------------------------------------------------- 루프 10
    body.append('')
    body.append('### [루프 10 채택·통합(후행 0-3, 1-4 ⑮ ㉑, 3-2)]')
    n = X['micro_atmos_cnt']
    tag = '고침' if n >= (2 if len_scale == 1 else 1 + len_scale) else ('읽기' if n == 1 else '')
    body.append(f'- 18자 이하 기온·날씨·기분 초단문: {n}개 {("[" + tag + "]") if tag else ""}')
    if tag == '고침':
        fix.append(f'기온·날씨 초단문 {n}개')
    elif tag:
        read.append('기온·날씨 초단문 1개')
    if n:
        body += fmt_hits(HX['micro_atmos'], limit)
    qn = X['quoted_id_frag_cnt'] + int(M['l9z_id_triad_frag_cnt'])
    body.append(f'- 신분증 적요 파편(따옴표 꼴 {X["quoted_id_frag_cnt"]} + id_triad_frag {int(M["l9z_id_triad_frag_cnt"])}. 뒤의 것은 아래 0건 표에서 센다): {qn}건 {"[고침: 0건]" if qn else ""}')
    if X['quoted_id_frag_cnt']:
        fix.append(f'따옴표 신분증 적요 파편 {X["quoted_id_frag_cnt"]}건')
    if qn:
        body += fmt_hits(HX['quoted_id_frag'] + H.get('l9z_id_triad_frag', []), limit)
    for key, lbl, rule in (('kkol_gyeok', "'~꼴이었다/~격이었다'", 1), ('somae_grab', '남의 소매 잡기', 2)):
        hs = HX[key]
        hit = len(hs) >= (rule if rule == 1 else rule * len_scale)
        body.append(f'- {lbl}: {len(hs)}건 {"[읽기]" if hit else ""}{" (--motif 소매로 뺌)" if key == "somae_grab" and "소매" in motifs else ""}')
        if hit:
            read.append(f'{lbl} {len(hs)}건')
            body += fmt_hits(hs, limit)
    for k in L10_QUANT:
        s = S(k + '_10k')
        v = X[k + '_10k']
        hit = v > s['max']
        body.append(f'- {k}: {len(HX[k])}건, {v:.2f}/1만 자 (기성 최대 {s["max"]:.2f}) {"[읽기]" if hit else ""}')
        if hit:
            read.append(f'{k} {v:.2f} > 기성 최대')
            body += fmt_hits(HX[k], limit)
    # ---------------------------------------------------- 루프 11
    body.append('')
    body.append('### [루프 11 통합(후행 1-4 ⑪ ㉑, 3-3 ③⑤⑭⑮)]')
    bw = {(pi, s) for pi, _, s in HX['binary_wonder_ext']} | {(pi, s) for pi, _, s in H.get('l7z_binary_wonder', [])}
    body.append(f'- 양자택일 물음(binary_wonder와 어미 확장 binary_wonder_ext 합침): {len(bw)}건 {"[고침: 0건]" if bw else ""}')
    if bw:
        fix.append(f'양자택일 물음 {len(bw)}건')
        body += fmt_hits([(pi, '양자택일', s) for pi, s in sorted(bw)], limit)
    for key, lbl in (('pseudo_quote_fakeout', '가짜 큰따옴표 반전(정독 ③ 0건)'), ('sogeuro_after_quote', "‘속말’ 직후 '속으로 ~' 중계(정독 ⑤)"),
                     ('daedap_after_dial', "대사 문단 바로 뒤의 '대답 대신'(정독 ⑭: 말로 대답한 뒤면 모순)"),
                     ('hyeoga_chatda', "'혀가 찼-'(정독 ⑤)"), ('hilkkeut_neg', "'힐끗/슬쩍 보지 않-'(정독 ⑤)")):
        hs = HX[key]
        body.append(f'- {lbl}: {len(hs)}건 {"[읽기]" if hs else ""}')
        if hs:
            read.append(f'{lbl.split("(")[0]} {len(hs)}건')
            body += fmt_hits(hs, limit)
    body.append(f"- '대답 대신' 서술 전체: {X['daedap_all_cnt']}회(기성 3/44, 최대 1. 참고)")
    yn = X['yeonsin_cnt']
    body.append(f"- '연신'(1-4 ⑪ 편당 한 번): {yn}회 {'[읽기]' if yn >= (1 + len_scale) else ''}")
    if yn >= (1 + len_scale):
        read.append(f"'연신' {yn}회")
        body += fmt_hits(HX['yeonsin'], limit)
    # ---------------------------------------------------- 루프 12
    body.append('')
    body.append('### [루프 12 통합: 평서형 동기 해부·덕목 재명명 차단(후행 1-4 ㉑, 1-5 (17) L12-R1)]')
    for key, lbl in (('moral_relabel_neg', '사후 덕목·감정 재명명 부정(기성 0/44)'),
                     ('motive_dissect_stack', '문단 5문장 내 평서형 동기 해부 사슬(기성 0/44)')):
        hs = HX[key]
        body.append(f'- L12 {lbl}: {len(hs)}건 {"[고침: 0건]" if hs else ""}')
        if hs:
            fix.append(f'L12 {lbl.split("(")[0]} {len(hs)}건')
            body += fmt_hits(hs, limit)
    ims = HX['instr_metaphor_sama']
    ims_cap = 1 * len_scale
    ims_tag = f'고침: 편당 {ims_cap}회 초과' if len(ims) > ims_cap else ('읽기' if len(ims) >= 1 else '')
    body.append(f'- L12 수단화 상투 은유(방패·무기·발판처럼 삼-, 기성 1/44 최대 1): {len(ims)}건 {("[" + ims_tag + "]") if ims_tag else ""}')
    if len(ims) > ims_cap:
        fix.append(f'L12 수단화 상투 은유 {len(ims)}건 > {ims_cap}')
        body += fmt_hits(ims, limit)
    elif len(ims) >= 1:
        read.append(f'L12 수단화 상투 은유 {len(ims)}건')
        body += fmt_hits(ims, limit)
    # ---------------------------------------------------- 루프 13
    body.append('')
    body.append('### [루프 13 통합: 과잉 명료화·교실 문답·층위 등호·복선 자막 차단(후행 1-4 ㉑, 1-5 (18) L13-R1~R3)]')
    for key, lbl in (('qa_confirm_echo', '교실 문답식 정답 복창 대사(기성 0/44)'),
                     ('layer_eq_stamp', '층위 등호(=)·명제 복창 해설(기성 0/44)')):
        hs = HX[key]
        body.append(f'- L13 {lbl}: {len(hs)}건 {"[고침: 0건]" if hs else ""}')
        if hs:
            fix.append(f'L13 {lbl.split("(")[0]} {len(hs)}건')
            body += fmt_hits(hs, limit)
    for key, lbl in (('dial_self_diag', '대사 속 자가 진단 은유·슬로건 후보'),
                     ('prop_reminder_caption', '소품 복선 환기 자막 후보')):
        hs = HX[key]
        body.append(f'- L13 {lbl}: {len(hs)}건 {"[읽기]" if hs else ""}')
        if hs:
            read.append(f'L13 {lbl} {len(hs)}건')
            body += fmt_hits(hs, limit)
    # ---------------------------------------------------- 루프 14
    body.append('')
    body.append('### [루프 14 통합: 문장 탄성·종속 호흡 하한·요약 단조 문단·대사 느낌표 차단(후행 1-4 ㉑, 1-5 (19) L14-R1~R4)]')
    lcv = X['len_cv']
    c3p = X['clause3_pct']
    lcv_warn = lcv < LEN_CV_SOFT_READ_L14
    body.append(
        f'- L14-R1 문장 길이 변동계수(len_cv): {lcv:.3f} (참고용 소프트 권고 >= {LEN_CV_SOFT_READ_L14:.3f}, 하한 고침 폐지), '
        f'3절 이상 복문 {c3p:.1f}% {"[읽기: 문장 길이 단조로움 점검 — 억지 초단문 삽입 금지]" if lcv_warn else ("[읽기: 3절 이상 복문 과소 점검]" if c3p < 6.5 else "")}'
    )
    if lcv_warn:
        read.append(f'L14-R1 문장 길이 탄성(len_cv) {lcv:.3f} < {LEN_CV_SOFT_READ_L14:.3f} (소프트 읽기)')
    elif c3p < 6.5:
        read.append(f'L14-R1 3절 이상 복문 {c3p:.1f}% < 6.5%')
    nd_v, ms_v, nm_v = X['conn_neunde_10k'], X['conn_myeonseo_10k'], X['conn_nm_sum_10k']
    nm_bad = nm_v < CONN_NM_SUM_FLOOR_L14 or nd_v < CONN_NEUNDE_FLOOR_L14 or ms_v < CONN_MYEONSEO_FLOOR_L14
    body.append(
        f'- L14-R2 종속 호흡 연결어미(-는데/-면서, 서술 1만 자당): -는데 {nd_v:.2f} (하한 {CONN_NEUNDE_FLOOR_L14:.2f}), '
        f'-면서 {ms_v:.2f} (하한 {CONN_MYEONSEO_FLOOR_L14:.2f}), 합계 {nm_v:.2f} (하한 {CONN_NM_SUM_FLOOR_L14:.2f}) '
        f'{"[고침: 종속 호흡 연결어미 과소 소거]" if nm_bad else ""}'
    )
    if nm_bad:
        fix.append(f'L14-R2 종속 호흡 연결어미(-는데 {nd_v:.2f}, -면서 {ms_v:.2f}, 합 {nm_v:.2f}) 하한 미달')
    pmr = HX['para_mono_report']
    body.append(f'- L14-R3 요약 보고서형 단조 장문단(액자·과거사 구문 획일화, 기성 0/44): {len(pmr)}건 {"[고침: 0건]" if pmr else ""}')
    if pmr:
        fix.append(f'L14-R3 요약 보고서형 단조 장문단 {len(pmr)}건')
        body += fmt_hits(pmr, limit)
    pe = HX['polite_excl']
    pe_cap = 1 * len_scale
    pe_tag = f'고침: 편당 {pe_cap}회 초과' if len(pe) > pe_cap else ('읽기' if len(pe) >= 1 else '')
    body.append(f'- L14-R4 대사 존대·평서형 느낌표(`~요!/~습니다!/~군요!`, 기성 41/44 0건, 최대 1): {len(pe)}건 {("[" + pe_tag + "]") if pe_tag else ""}')
    if len(pe) > pe_cap:
        fix.append(f'L14-R4 대사 존대·평서형 느낌표 {len(pe)}건 > {pe_cap}')
        body += fmt_hits(pe, limit)
    elif len(pe) >= 1:
        read.append(f'L14-R4 대사 존대·평서형 느낌표 {len(pe)}건')
        body += fmt_hits(pe, limit)
    de_cnt, de_pct, ds_tot = X['dial_excl_cnt'], X['dial_excl_pct'], X['dial_sent_total']
    de_warn = de_cnt >= 4 * len_scale or (ds_tot >= 10 and de_pct > 3.5)
    body.append(f'- L14-R4 대사 전체 느낌표(`!`): {de_cnt}개 / 대사 {ds_tot}문장 ({de_pct:.1f}%) {"[읽기: 대사 느낌표 과밀 점검]" if de_warn else ""}')
    if de_warn:
        read.append(f'L14-R4 대사 전체 느낌표 {de_cnt}개 ({de_pct:.1f}%)')
        body += fmt_hits(HX['dial_excl_all'], limit)
    # ---------------------------------------------------- 루프 15
    body.append('')
    body.append('### [루프 15 통합: 문단 끝 경구·대칭 대구·양자 판별 불능·부정 종결 과밀·무따옴표 발화 압축 차단(후행 1-4 ㉑, 1-5 (20) L15-R1~R5)]')
    ev = X['para_epigram_end_10k']
    e_tag = '고침' if ev > EPI_CAP_L15 else ('읽기' if ev > EPI_READ_L15 else '')
    body.append(f'- L15-R1 문단 끝 짧은 단정·경구 종결(3문장+ 서술 문단, 26자 이하): {len(HX["para_epigram_end"])}건, {ev:.2f}/1만 자 '
                f'(기성 44편 최대 3.64, 상한 {EPI_CAP_L15:.2f}) {("[" + e_tag + "]") if e_tag else ""}')
    if e_tag == '고침':
        fix.append(f'L15-R1 문단 끝 단정·경구 종결 {ev:.2f} > {EPI_CAP_L15:.2f}')
    elif e_tag:
        read.append(f'L15-R1 문단 끝 단정·경구 종결 {ev:.2f} > P90 {EPI_READ_L15:.2f}')
    if e_tag:
        body += fmt_hits(HX['para_epigram_end'], limit)
    ab_v = X['para_abort_end_10k']
    ab_tag = '고침' if ab_v > ABORT_CAP_L15B else ('읽기' if ab_v > ABORT_READ_L15B else '')
    body.append(f'- L15-R1b 문단 끝 인지 차단·포기 종결(2문장+ 서술 문단, 길이 무관): {len(HX["para_abort_end"])}건, {ab_v:.2f}/1만 자 '
                f'(주의 {ABORT_READ_L15B:.2f}, 상한 {ABORT_CAP_L15B:.2f}) {("[" + ab_tag + "]") if ab_tag else ""}')
    if ab_tag == '고침':
        fix.append(f'L15-R1b 문단 끝 인지 차단·포기 종결 {ab_v:.2f} > {ABORT_CAP_L15B:.2f}')
    elif ab_tag:
        read.append(f'L15-R1b 문단 끝 인지 차단·포기 종결 {ab_v:.2f} > {ABORT_READ_L15B:.2f}')
    if ab_tag:
        body += fmt_hits(HX['para_abort_end'], limit)
    sc_n = X['sym_cop_pair_cnt']
    av, an = X['antithesis_pair_10k'], X['antithesis_pair_cnt']
    a_fix = sc_n > 0 or (av > ANTI_CAP_L15 and an >= 2)
    body.append(f'- L15-R2 대칭 대구·배분 경구(배분 코퓰러 대구 {sc_n}건: 기성 0/44 / 부정·반의 대구 포함 {an}건, {av:.2f}/1만 자: '
                f'기성 최대 0.66, 상한 {ANTI_CAP_L15:.2f}) {"[고침]" if a_fix else ("[읽기]" if an else "")}')
    if a_fix:
        fix.append(f'L15-R2 대칭 대구·배분 경구 {an}건 ({av:.2f}/1만 자, 배분 대구 {sc_n})')
    elif an:
        read.append(f'L15-R2 대칭 대구 후보 {an}건')
    if an:
        body += fmt_hits(HX['antithesis_pair'], limit)
    g_n = X['garil_su_eop_cnt']
    eo = X['eoneu_jjok_10k']
    g_fix = g_n > 0 or eo > EONEU_CAP_L15
    body.append(f"- L15-R3 평서형 양자 판별 불능('가릴/가를 수 없-' {g_n}건: 기성 0/44) · 이분 관망('어느 쪽~/~쪽이었다' {eo:.2f}/1만 자, 상한 {EONEU_CAP_L15:.2f}) "
                f"{'[고침]' if g_fix else ('[읽기]' if HX['eoneu_jjok'] else '')}")
    if g_fix:
        fix.append(f'L15-R3 양자 판별 불능·이분 관망 (가릴 수 없 {g_n}, 어느 쪽 {eo:.2f})')
    elif HX['eoneu_jjok']:
        read.append(f"L15-R3 '어느 쪽' 후보 {len(HX['eoneu_jjok'])}건")
    if g_n or HX['eoneu_jjok']:
        body += fmt_hits(HX['garil_su_eop'] + HX['eoneu_jjok'], limit)
    ap = X['anhatda_end_pct']
    ap_tag = '고침' if ap > ANHATDA_CAP_L15 else ('읽기' if ap > ANHATDA_READ_L15 else '')
    body.append(f"- L15-R4 서술 문말 '~지 않았다.' 비율: {ap:.2f}% (기성 44편 최대 3.98%, 상한 {ANHATDA_CAP_L15:.2f}%) {('[' + ap_tag + ']') if ap_tag else ''}")
    if ap_tag == '고침':
        fix.append(f"L15-R4 서술 문말 '~지 않았다.' {ap:.2f}% > {ANHATDA_CAP_L15:.2f}%")
    elif ap_tag:
        read.append(f"L15-R4 서술 문말 '~지 않았다.' {ap:.2f}% > P90 {ANHATDA_READ_L15:.2f}%")
    if ap_tag:
        body += fmt_hits(HX['anhatda_end'], limit)
    cgv = X['cleft_geu_10k']
    body.append(f"- L15-R4 분열문·'그것은 ~이었다' 단정: {len(HX['cleft_geu'])}건, {cgv:.2f}/1만 자 (기성 최대 {CLEFT_GEU_READ_L15:.2f}) {'[읽기]' if cgv > CLEFT_GEU_READ_L15 else ''}")
    if cgv > CLEFT_GEU_READ_L15:
        read.append(f"L15-R4 분열문·'그것은' 단정 {cgv:.2f} > 기성 최대")
        body += fmt_hits(HX['cleft_geu'], limit)
    uh_v = X['unquoted_hago_10k']
    ie_v = X['indirect_speech_end_10k']
    dc_pct = X['dial_char_pct']
    uh_warn = uh_v > UNQUOTED_HAGO_READ_L15 or (ie_v > INDIRECT_END_READ_L15 and dc_pct < 12.0)
    body.append(
        f"- L15-R5 무따옴표 인라인 발화(', 하고 말했다/하는 말'): {len(HX['unquoted_hago'])}건, {uh_v:.2f}/1만 자 (P90 {UNQUOTED_HAGO_READ_L15:.2f}) · "
        f"간접화법 종결 {ie_v:.2f}/1만 자 (P90 {INDIRECT_END_READ_L15:.2f}) · 인용 대사 {dc_pct:.1f}% "
        f"{'[읽기: 대사 압축 점검]' if uh_warn else ''}"
    )
    if uh_warn:
        read.append(f'L15-R5 무따옴표 발화·간접화법 대사 압축 ({uh_v:.2f}/{ie_v:.2f}, 대사 {dc_pct:.1f}%)')
        body += fmt_hits(HX['unquoted_hago'] + HX['indirect_speech_end'][:3], limit)
    # ---------------------------------------------------- 루프 16 (v48)
    body.append('')
    body.append('### [루프 16 통합(v48): 대사 화계 일관성 · 신체어 국소 밀집/손 환유 · 자리·쓰임·값·셈 상한 · 어거지 순우리말 치환 차단(L16-R1~R4)]')
    dm_n = X['dial_reg_mix_cnt']
    body.append(f'- L16-R1 단일 발화 내 이종 화계 충돌(하오/합쇼/하게/해 혼용, 기성 0/44): {dm_n}건 {"[고침]" if dm_n > 0 else ""}')
    if dm_n > 0:
        fix.append(f'L16-R1 대사 화계 충돌 {dm_n}건')
        body += fmt_hits(HX['dial_reg_mix'], limit)

    si_v = X['son_idiom_10k']
    si_n = len(HX['son_idiom'])
    bw_mx = X['body_win_max']
    si_fix = (si_v > SON_IDIOM_CAP_L16 and si_n >= 3) or bw_mx >= BODY_WIN_FIX_L16
    si_read = (not si_fix) and ((si_v > SON_IDIOM_READ_L16 and si_n >= 2) or bw_mx >= BODY_WIN_READ_L16)
    body.append(
        f"- L16-R2 '손' 관용 환유·잉여수식: {si_n}건 ({si_v:.2f}/1만 자, 상한 {SON_IDIOM_CAP_L16:.2f}) · "
        f"3,000자 창 신체어 최대 밀집: {bw_mx}회 (경보 {BODY_WIN_READ_L16}/고침 {BODY_WIN_FIX_L16}) "
        f"{'[고침]' if si_fix else ('[읽기]' if si_read else '')}"
    )
    if si_fix:
        fix.append(f"L16-R2 신체어 국소 밀집/손 환유 과다 (손환유 {si_v:.2f}, 3k창 최대 {bw_mx}회)")
        body += fmt_hits(HX['son_idiom'] + HX['body_win_cluster'], limit)
    elif si_read:
        read.append(f"L16-R2 신체어 국소 밀집/손 환유 점검 (손환유 {si_v:.2f}, 3k창 최대 {bw_mx}회)")
        body += fmt_hits(HX['son_idiom'] + HX['body_win_cluster'], limit)

    ja_v, jabs_v = X['jari_all_10k'], X['jari_abs_10k']
    ss_v, ss_n = X['sseuim_10k'], X['sseuim_cnt']
    gb_v, sm_v = X['gap_bare_10k'], X['sem_idiom_10k']
    t4_fix_reasons, t4_read_reasons = [], []
    if ja_v > JARI_ALL_CAP_L16:
        t4_fix_reasons.append(f'자리 {ja_v:.2f}>{JARI_ALL_CAP_L16}')
    elif ja_v > JARI_ALL_READ_L16:
        t4_read_reasons.append(f'자리 {ja_v:.2f}>P90')
    if jabs_v > JARI_ABS_CAP_L16 and len(HX['jari_abs']) >= 3:
        t4_fix_reasons.append(f'추상자리 {jabs_v:.2f}>{JARI_ABS_CAP_L16}')
    elif jabs_v > JARI_ABS_READ_L16:
        t4_read_reasons.append(f'추상자리 {jabs_v:.2f}')
    if ss_n >= 2 and ss_v > SSEUIM_CAP_L16:
        t4_fix_reasons.append(f'쓰임 {ss_n}건({ss_v:.2f})')
    elif ss_n == 1:
        t4_read_reasons.append('쓰임 1건(기성 0/44)')
    if gb_v > GAP_BARE_CAP_L16:
        t4_fix_reasons.append(f'단독값 {gb_v:.2f}>{GAP_BARE_CAP_L16}')
    elif gb_v > GAP_BARE_READ_L16:
        t4_read_reasons.append(f'단독값 {gb_v:.2f}')
    if sm_v > SEM_IDIOM_CAP_L16:
        t4_fix_reasons.append(f'셈 {sm_v:.2f}>{SEM_IDIOM_CAP_L16}')
    elif sm_v > SEM_IDIOM_READ_L16:
        t4_read_reasons.append(f'셈 {sm_v:.2f}')
    t4_tag = '[고침]' if t4_fix_reasons else ('[읽기]' if t4_read_reasons else '')
    body.append(
        f"- L16-R3 퉁침 명사 4종(1만 자당): 자리 {ja_v:.2f}(상한 {JARI_ALL_CAP_L16})/추상자리 {jabs_v:.2f}, "
        f"쓰임 {ss_n}건({ss_v:.2f}), 단독값 {gb_v:.2f}(상한 {GAP_BARE_CAP_L16}), 셈 {sm_v:.2f}(상한 {SEM_IDIOM_CAP_L16}) {t4_tag}"
    )
    if t4_fix_reasons:
        fix.append('L16-R3 퉁침 명사 남용: ' + ', '.join(t4_fix_reasons))
        body += fmt_hits(HX['jari_abs'] + HX['sseuim'] + HX['gap_bare'] + HX['sem_idiom'] + HX['jari_all'][:4], limit)
    elif t4_read_reasons:
        read.append('L16-R3 퉁침 명사 점검: ' + ', '.join(t4_read_reasons))

    pk_v, pkh_n = X['pure_ko_sub_10k'], X['pure_ko_hard_cnt']
    pk_fix = pkh_n > 0 or pk_v > PURE_KO_CAP_L16
    pk_read = (not pk_fix) and pk_v > PURE_KO_READ_L16
    body.append(
        f"- L16-R4 맥락 무시 어거지 순우리말 치환 밀도: {len(HX['pure_ko_sub'])}건, {pk_v:.2f}/1만 자 "
        f"(기성 P90 {PURE_KO_READ_L16:.2f}, 상한 {PURE_KO_CAP_L16:.2f}, 0건금칙어 {pkh_n}건) "
        f"{'[고침]' if pk_fix else ('[읽기]' if pk_read else '')}"
    )
    if pk_fix:
        fix.append(f'L16-R4 어거지 순우리말 치환 과밀 ({pk_v:.2f}/1만 자, 0건항목 {pkh_n}건)')
        body += fmt_hits(HX['pure_ko_hard'] + HX['pure_ko_sub'], limit)
    elif pk_read:
        read.append(f'L16-R4 순우리말 치환 밀도 점검 ({pk_v:.2f}/1만 자 > P90)')
        body += fmt_hits(HX['pure_ko_sub'], limit)
    # ---------------------------------------------------- 루프 17 (v51 공용 텍스트 기저)
    v51_ref = json.loads(V51_REF_FILE.read_text(encoding='utf-8')) if V51_REF_FILE.is_file() else {}
    v51_th = v51_ref.get('thresholds', {})
    raw_src = ''
    if getattr(args, 'source_prompt', ''):
        sp_p = Path(args.source_prompt) if Path(args.source_prompt).is_absolute() else PKG_ROOT / args.source_prompt
        if sp_p.is_file():
            raw_src = sp_p.read_text(encoding='utf-8-sig')
    syn_p = None
    if getattr(args, 'syn', ''):
        syn_cand = Path(args.syn) if Path(args.syn).is_absolute() else PKG_ROOT / args.syn
        if syn_cand.is_file():
            syn_p = syn_cand
    p_terms = [x.strip() for x in getattr(args, 'premise_terms', '').split(',') if x.strip()]
    o_terms = [x.strip() for x in getattr(args, 'oper_terms', '').split(',') if x.strip()]
    seed_arg = getattr(args, 'seed', '')
    auto_intent_p = (
        (Path(seed_arg) if Path(seed_arg).is_absolute() else PKG_ROOT / seed_arg)
        if seed_arg else (path.parent / '00_의도명세.json')
    )
    auto_notes_p = auto_intent_p.parent / '자료정독' / '정독노트.md'
    if auto_intent_p.is_file():
        ap_terms, ao_terms, a_src = stb.auto_extract_seed_terms(
            seed_path=auto_intent_p,
            notes_path=auto_notes_p if auto_notes_p.is_file() else None,
        )
        if not p_terms:
            p_terms = ap_terms
        if not o_terms:
            o_terms = ao_terms
        if not raw_src and a_src:
            raw_src = a_src
    basis = stb.extract_shared_basis(path.read_text(encoding='utf-8-sig'), syn_json_path=syn_p)
    v51_res = stb.compute_problem_indices(basis, source_prompt_text=raw_src, premise_terms=p_terms or None, oper_terms=o_terms or None)
    vp1, vp2, vp3 = v51_res['problem1'], v51_res['problem2'], v51_res['problem3']

    body.append('')
    body.append('### [루프 17 통합(v51): 공용 기저 변인 — 태도 보증 해설(Phi_tell) · 설정 토스/복붙(Phi_exp) · 설정 명칭 노출(v_prem)]')

    # L17-R1
    t_cnt = int(vp1['tell_cnt'])
    t_10k = float(vp1['tell_10k'])
    t_fix = t_cnt > int(v51_th.get('phi_tell_cnt_hard_gt', 0))
    body.append(f"- L17-R1 인물 입체성/태도 서술 보증(Phi_tell, 기성 0/44·0/34): {t_cnt}건 ({t_10k:.2f}/1만 자) {'[고침]' if t_fix else ''}")
    if t_fix:
        fix.append(f'L17-R1 인물 태도·입체성 서술 보증 {t_cnt}건 ({t_10k:.2f}/1만 자)')
        body += fmt_hits([(h['pidx'], h['kind'], h['text']) for h in vp1['hits']], limit)

    # L17-R2
    q_cnt = int(vp2['exp_chain_cnt'])
    dl_cnt = int(vp2.get('direct_lecture_cnt', 0))
    w_exp = float(vp2['max_win_exp'])
    h_stp = int(vp2['hypo_stamp_cnt'])
    sl = vp2.get('source_prompt_leak')
    sl_sp = float(sl['max_1k_sp_recall']) if sl else 0.0
    e_fix_reasons = []
    if q_cnt > int(v51_th.get('exp_chain_cnt_hard_gt', 0)):
        e_fix_reasons.append(f'토스문답연쇄 {q_cnt}건(phi={vp2["max_phi_exp"]:.2f})')
    if dl_cnt >= 2:
        e_fix_reasons.append(f'직접토스강의문답 {dl_cnt}건(기성 0/44)')
    if w_exp > float(v51_th.get('max_win_exp_hard_gt', 0.45)):
        e_fix_reasons.append(f'창내법칙가설응집 {w_exp:.3f}>{v51_th.get("max_win_exp_hard_gt", 0.45)}')
    if h_stp > int(v51_th.get('hypo_stamp_cnt_hard_gt', 0)):
        e_fix_reasons.append(f'가설현실확증도장 {h_stp}건')
    if sl and sl_sp > float(v51_th.get('src_sp_recall_hard_gt', 0.70)):
        e_fix_reasons.append(f'원천대사쏠림 C_SP={sl_sp:.3f}>{v51_th.get("src_sp_recall_hard_gt", 0.70)}')
    e_read = (not e_fix_reasons) and (
        dl_cnt == 1
        or w_exp > float(v51_th.get('max_win_exp_read_gt', 0.25))
        or (sl is not None and sl_sp > float(v51_th.get('src_sp_recall_read_gt', 0.55)))
    )
    e_tag = '[고침]' if e_fix_reasons else ('[읽기]' if e_read else '')
    src_str = f' · 원천C_SP {sl_sp:.3f}' if sl else ''
    body.append(f'- L17-R2 설정 토스 문답·원리 강의 응집(Phi_exp, 기성 qna=0·win_max=0.356): qna {q_cnt}건, 직접강의 {dl_cnt}건, win {w_exp:.3f}, 확증도장 {h_stp}건{src_str} {e_tag}')
    if e_fix_reasons:
        fix.append('L17-R2 설정 강의·복붙 과밀: ' + ', '.join(e_fix_reasons))
        body += fmt_hits([(h['pidx'], h['kind'], h['text']) for h in vp2['hits']], limit)
    elif e_read:
        read.append(f'L17-R2 설정/가설 발화 응집 점검 (win={w_exp:.3f}{src_str})')
        body += fmt_hits([(h['pidx'], h['kind'], h['text']) for h in vp2['hits']], limit)

    # L17-R3
    ord_n = int(vp3['rule_ord_sp_in_cnt'])
    ord_10k = float(vp3['rule_ord_sp_in_10k'])
    p_fix_reasons, p_read_reasons = [], []
    if ord_n > int(v51_th.get('rule_ord_sp_in_cnt_hard_gt', 0)):
        p_fix_reasons.append(f'일상대사법칙서수 {ord_n}건(기성 0/78)')
    wiki_v = float(vp3.get('wiki_def_10k', 0.0))
    sp_in_sh = float(vp3.get('sp_in_share', 0.0))
    dens_v = float(vp3.get('density_10k', 0.0))
    max_q_v = float(vp3.get('max_quintile_density_10k', 0.0))
    b1k_v = int(vp3.get('max_1k_cnt', 0))
    b1k_nar_v = int(vp3.get('max_1k_nar_cnt', 0))
    rec1k_v = float(vp3.get('max_1k_win_recall', 0.0))
    eta_v = float(vp3.get('eta_oper', 0.5))
    if 'total' in vp3 and vp3['total'] > 0:
        if wiki_v > float(v51_th.get('wiki_def_10k_hard_gt', 0.40)):
            p_fix_reasons.append(f'정의코퓰러 {wiki_v:.2f}>{v51_th.get("wiki_def_10k_hard_gt", 0.40)}')
        if sp_in_sh > float(v51_th.get('prem_sp_in_share_hard_gt', 0.45)):
            p_fix_reasons.append(f'일상대사노출비 {sp_in_sh:.3f}>{v51_th.get("prem_sp_in_share_hard_gt", 0.45)}')
        elif sp_in_sh > float(v51_th.get('prem_sp_in_share_read_gt', 0.30)):
            p_read_reasons.append(f'일상대사노출비 {sp_in_sh:.3f}>P90')
        if dens_v > 50.0 or (max_q_v >= 55.0 and b1k_v >= 12):
            p_fix_reasons.append(f'전채널설정어폭주(전체 {dens_v:.1f}/최대분위 {max_q_v:.1f}/1k창 {b1k_v}건[서술 {b1k_nar_v}])')
        elif dens_v > float(v51_th.get('prem_density_10k_read_gt', 37.75)) or max_q_v >= 45.0 or b1k_v >= 11:
            p_read_reasons.append(f'전채널설정어밀집(전체 {dens_v:.1f}/최대분위 {max_q_v:.1f}/1k창 {b1k_v}건/rec1k {rec1k_v:.2f})')
        # Note: L17-R3 eta_oper floor disabled to prevent forced neologism/nickname coinage (oper_terms Goodhart)
    p_tag = '[고침]' if p_fix_reasons else ('[읽기]' if p_read_reasons else '')
    prem_info = (f', 정의코퓰러 {wiki_v:.2f}/10k, SP_in비 {sp_in_sh:.3f}, 밀도 {dens_v:.1f}/10k(최대분위 {max_q_v:.1f}, 1k창 {b1k_v}건[서술 {b1k_nar_v}], rec1k {rec1k_v:.2f})' if 'total' in vp3 else '')
    body.append(f'- L17-R3 설정·법칙 명칭 노출(N=34 실측): 일상대사 법칙서수 {ord_n}건({ord_10k:.2f}/10k){prem_info} {p_tag}')
    if p_fix_reasons:
        fix.append('L17-R3 설정·규칙 과잉 직호출: ' + ', '.join(p_fix_reasons))
        body += fmt_hits([(1, 'rule_ord_SP_in', s) for s in vp3.get('rule_ord_sp_in_samples', [])], limit)
    elif p_read_reasons:
        read.append('L17-R3 설정 명칭 노출 점검: ' + ', '.join(p_read_reasons))
    # ---------------------------------------------------- 루프 18 (v53)
    raw_lines_sec = path.read_text(encoding='utf-8-sig').replace('\r\n', '\n').split('\n')
    raw_body_lines = []
    for idx_rl, rln in enumerate(raw_lines_sec):
        if idx_rl > 0 and rln.startswith('* '):
            break
        raw_body_lines.append(rln)
    raw_sec_chunks = [[]]
    first_sec_seen = False
    for rln in raw_body_lines:
        rs = rln.strip()
        if not rs:
            continue
        if not first_sec_seen:
            first_sec_seen = True
            if rs.startswith('#') or (len(rs) <= 25 and not rs.endswith(('.', '?', '!', '”', '"', '’', '…'))):
                continue
        if rs in ('***', '＊', '*', '---') or re.fullmatch(r'\d{1,2}', rs) or re.fullmatch(r'\[\d{1,4}(?::[^\]]+)?\]', rs):
            if raw_sec_chunks[-1]:
                raw_sec_chunks.append([])
        else:
            raw_sec_chunks[-1].append(rs)
    sec_1p_flags = []
    for chk in raw_sec_chunks:
        c_txt = ' '.join(chk)
        c_n = max(1, len(c_txt))
        c_i = len(re.findall(r'(?<![가-힣])(?:나는|내가|나를|나의|나도|내\s)', c_txt))
        if len(c_txt) >= 800:
            sec_1p_flags.append((1000.0 * c_i / c_n) >= 2.2)
    is_mixed_pov_frame = len(sec_1p_flags) >= 2 and any(sec_1p_flags) and not all(sec_1p_flags)

    allow_dial_end = bool(getattr(args, 'allow_dialogue_ending', False))
    intent_p_chk = path.parent / '00_의도명세.json'
    if intent_p_chk.is_file():
        try:
            allow_dial_end = allow_dial_end or bool(json.loads(intent_p_chk.read_text(encoding='utf-8')).get('allow_dialogue_ending', False))
        except Exception:
            pass
    last_body_p = d.P[-1]['text'].strip() if d.P else ''
    dial_end_hit = bool(last_body_p and ((last_body_p.endswith(('”', '"')) and ('“' in last_body_p or '"' in last_body_p[:-1])) or last_body_p.startswith('―')))

    kin_fn_hits = []
    for pi_k, p_k in enumerate(d.P, 1):
        for s_k in p_k['narr']:
            for m_k in KIN_FULLNAME_L18_RE.finditer(s_k):
                nm_k = m_k.group(1)
                if nm_k[0] in l8.SURNAMES and not nm_k.endswith('들') and nm_k not in KIN_STOP_L18:
                    kin_fn_hits.append((pi_k, m_k.group(0), s_k))

    unanch_fn_hits = []
    for pi_f, tok_f, sent_f in H.get('full_name_once_v2', []):
        p_raw_f = d.P[pi_f - 1]['text'] if 1 <= pi_f <= len(d.P) else sent_f
        if not DOC_CTX_L18_RE.search(p_raw_f):
            unanch_fn_hits.append((pi_f, tok_f, sent_f))
    osc_fn_hits = []
    for pi_o, tok_o, sent_o in H.get('full_name_osc_v3', []):
        p_raw_o = d.P[pi_o - 1]['text'] if 1 <= pi_o <= len(d.P) else sent_o
        if not DOC_CTX_L18_RE.search(p_raw_o):
            osc_fn_hits.append((pi_o, tok_o, sent_o))

    body_p_start_idx = 1 if (len(d.P) >= 2 and len(d.P[0]['text'].strip()) < 40 and not d.P[0]['text'].strip().endswith(('.', '?', '!', '”', '’'))) else 0
    p1_obj = d.P[body_p_start_idx] if body_p_start_idx < len(d.P) else None
    p1_cook_hit = False
    if p1_obj and p1_obj['narr'] and len(p1_obj['narr']) <= 5:
        p1_raw = p1_obj['text']
        p1_s0 = p1_obj['narr'][0]
        has_fn_p1 = any(pi_f == body_p_start_idx + 1 for pi_f, _, _ in H.get('full_name_once_v2', [])) or bool(P1_FULLNAME_L18_RE.search(p1_raw))
        p1_cook_hit = bool(COOK_WEATH_L18_RE.search(p1_s0)) and has_fn_p1 and bool(COOK_MONEY_L18_RE.search(p1_raw))

    np_scounts_l18, np_clens_l18 = [], []
    for p_o in d.P[body_p_start_idx:]:
        if len(p_o['narr']) >= 1 and not p_o['text'].lstrip().startswith(('“', '"')):
            np_scounts_l18.append(len(p_o['narr']))
            np_clens_l18.append(len(p_o['text']))
    np_scount_cv = (statistics.pstdev(np_scounts_l18) / max(0.1, statistics.mean(np_scounts_l18))) if len(np_scounts_l18) >= 8 else 1.0
    np_chars_cv = (statistics.pstdev(np_clens_l18) / max(1.0, statistics.mean(np_clens_l18))) if len(np_clens_l18) >= 8 else 1.0
    c_choke = float(X['clause3_pct']) / max(0.5, float(X['asc_comma_per1k']))
    narr_txt_l18 = '\n'.join(s_l18 for _, s_l18 in narr_pairs(d))
    n_ch_l18 = max(1, d.narr_chars)
    indir_l18_10k = 10000.0 * len(INDIR_L18_RE.findall(narr_txt_l18)) / n_ch_l18
    cog_stamp_10k = 10000.0 * sum(1 for _, s_c in narr_pairs(d) if COG_STAMP_L18_RE.search(s_c.strip())) / n_ch_l18
    ui_l18_10k = 10000.0 * len(re.findall(r'[가-힣]의\s+[가-힣]', narr_txt_l18)) / n_ch_l18

    body.append('')
    body.append('### [루프 18 통합(v54): 무대사 종결 · 첫 등장 성명/P1 공식(L9-R6) · 다층 시점 호환 · 외곽 포락선 · 후반20% 장문설명대사(L18-R5)]')
    de_fix_flag = dial_end_hit and (not allow_dial_end)
    body.append(f'- L18-R1 결말 직접 대사 종결 금지(사용자 명시 지시 시 --allow-dialogue-ending 예외): {"적발 [고침]" if de_fix_flag else ("예외허용" if dial_end_hit else "안 [PASS]")}')
    if de_fix_flag:
        fix.append('L18-R1 결말 직접 대사 종결 금지(사용자 명시 지시 외 0건)')
    body.append(
        f'- L9-R6 친족+성명 동격(`엄마 김OO는`): {len(kin_fn_hits)}건 {"[고침: 0건]" if kin_fn_hits else "[PASS]"} · '
        f'무맥락 1회성 성명 {len(unanch_fn_hits)}건 {"[고침]" if len(unanch_fn_hits) >= 2 else ("[읽기]" if unanch_fn_hits else "")} · '
        f'성명↔이름 탈락·혼용 진동 {len(osc_fn_hits)}건 {"[읽기]" if osc_fn_hits else "[PASS]"}'
    )
    if kin_fn_hits:
        fix.append(f'L9-R6 친족+성명 동격 {len(kin_fn_hits)}건')
        body += fmt_hits(kin_fn_hits, limit)
    if osc_fn_hits:
        read.append(
            f'L9-R6/L18-R2 성+이름↔이름 호칭 진동 점검 {len(osc_fn_hits)}명 ({", ".join(t for _, t, _ in osc_fn_hits[:4])} — '
            '기성 46편 72.7%는 처음부터 이름 단독, 18.2%는 성+이름/직함 일관; 무맥락 첫등장 성명 후 탈락·동일문단 혼용 정리 권장)'
        )
        body += fmt_hits(osc_fn_hits, limit)
        body += fmt_hits(kin_fn_hits, limit)
    if len(unanch_fn_hits) >= 2:
        fix.append(f'L9-R6 무맥락 1회성 성명 {len(unanch_fn_hits)}건 >= 2')
        body += fmt_hits(unanch_fn_hits, limit)
    elif unanch_fn_hits:
        read.append(f'L9-R6 무맥락 1회성 성명 {len(unanch_fn_hits)}건(서류·명찰 밖이면 이름만 사용 권장)')
        body += fmt_hits(unanch_fn_hits, limit)
    body.append(f'- L18-R2 첫 문단 3문장 조립 공식(날씨/조명+풀네임+금전계약): {"적발 [고침: 0건]" if p1_cook_hit else "[PASS]"}')
    if p1_cook_hit:
        fix.append('L18-R2 첫 문단 조립식 공식(날씨+풀네임+금액브리핑)')
    l18_env_fix, l18_env_read = [], []
    if np_scount_cv < NP_SCOUNT_CV_FLOOR_L18:
        l18_env_fix.append(f'문단문장수CV {np_scount_cv:.3f}<{NP_SCOUNT_CV_FLOOR_L18}')
    elif np_scount_cv < NP_SCOUNT_CV_READ_L18:
        l18_env_read.append(f'문단문장수CV {np_scount_cv:.3f}<{NP_SCOUNT_CV_READ_L18}')
    if np_chars_cv < NP_CHARS_CV_FLOOR_L18:
        l18_env_fix.append(f'문단글자수CV {np_chars_cv:.3f}<{NP_CHARS_CV_FLOOR_L18}')
    elif np_chars_cv < NP_CHARS_CV_READ_L18:
        l18_env_read.append(f'문단글자수CV {np_chars_cv:.3f}<{NP_CHARS_CV_READ_L18}')
    if c_choke > C_CHOKE_CAP_L18:
        l18_env_fix.append(f'호흡질식C_choke {c_choke:.2f}>{C_CHOKE_CAP_L18}')
    elif c_choke > C_CHOKE_READ_L18:
        l18_env_read.append(f'호흡질식C_choke {c_choke:.2f}>{C_CHOKE_READ_L18}')
    if indir_l18_10k > INDIR_CAP_L18:
        l18_env_fix.append(f'간접화법 {indir_l18_10k:.2f}>{INDIR_CAP_L18}')
    elif indir_l18_10k > INDIR_READ_L18:
        l18_env_read.append(f'간접화법 {indir_l18_10k:.2f}>{INDIR_READ_L18}')
    if cog_stamp_10k > COG_STAMP_CAP_L18:
        l18_env_fix.append(f'인지종결도장 {cog_stamp_10k:.2f}>{COG_STAMP_CAP_L18}')
    elif cog_stamp_10k > COG_STAMP_READ_L18:
        l18_env_read.append(f'인지종결도장 {cog_stamp_10k:.2f}>{COG_STAMP_READ_L18}')
    if person == 1 and not is_mixed_pov_frame:
        if ui_l18_10k < UI_1P_FLOOR_L18:
            l18_env_fix.append(f'1인칭관형격의 {ui_l18_10k:.1f}<{UI_1P_FLOOR_L18}')
        elif ui_l18_10k < UI_1P_READ_L18:
            l18_env_read.append(f'1인칭관형격의 {ui_l18_10k:.1f}<{UI_1P_READ_L18}')
    env_tag = '[고침]' if l18_env_fix else ('[읽기]' if l18_env_read else '[PASS]')
    body.append(
        f'- L18-R3/R4 외곽 포락선(mixed_pov={is_mixed_pov_frame}): '
        f'scCV={np_scount_cv:.3f}, chCV={np_chars_cv:.3f}, C_choke={c_choke:.2f}, '
        f'indir={indir_l18_10k:.2f}, cog={cog_stamp_10k:.2f}, 의={ui_l18_10k:.1f} {env_tag}'
    )
    if l18_env_fix:
        fix.append('L18 외곽 포락선 붕괴: ' + ', '.join(l18_env_fix))
    elif l18_env_read:
        read.append('L18 외곽 포락선 경계 점검: ' + ', '.join(l18_env_read))
    bp_t20 = [p_o for p_o in d.P[body_p_start_idx:] if p_o['text'].strip() not in ('*', '＊', '***')]
    if len(bp_t20) >= 10:
        tail20_p = bp_t20[int(len(bp_t20) * 0.8):]
        sp_lens_t20 = [len(s.strip().strip('“”"\' ')) for p_o in tail20_p for s in p_o['dial'] if s.strip().strip('“”"\' ')]
        sp_chars_t20 = sum(len(s) for p_o in tail20_p for s in p_o['dial'] if s.strip().strip('“”"\' '))
        tot_chars_t20 = max(1, sum(len(p_o['text']) for p_o in tail20_p))
        t20_sp_mean = (sum(sp_lens_t20) / len(sp_lens_t20)) if sp_lens_t20 else 0.0
        t20_sp_ratio = sp_chars_t20 / tot_chars_t20
        t20_tag = '[PASS]'
        if len(sp_lens_t20) >= 12 and t20_sp_ratio >= 0.245 and t20_sp_mean > 29.5:
            t20_tag = '[고침]'
            fix.append(f'L18-R5 후반 20% 장문 설명·청문회 대사 과밀 (mean={t20_sp_mean:.2f}>29.5, ratio={t20_sp_ratio:.3f}>=0.245, n={len(sp_lens_t20)})')
        elif len(sp_lens_t20) >= 15 and t20_sp_mean > 31.0:
            t20_tag = '[읽기]'
            read.append(f'L18-R5 후반 20% 대사 평균길이 점검 (mean={t20_sp_mean:.2f}>31.0, ratio={t20_sp_ratio:.3f})')
        body.append(
            f'- L18-R5 후반 20% 대사 길이·밀도(v54): n={len(sp_lens_t20)}, mean={t20_sp_mean:.2f}자, '
            f'char_ratio={t20_sp_ratio:.3f} {t20_tag}'
        )
    # ---------------------------------------------------- 루프 21 (v57 Rev 1)
    body.append('')
    body.append('### [루프 21 통합(v57 Rev 1): len_cv 역유인 무생물 단문 절단(L21-R1) · 상투 신체 공포 캡션(L21-R2)]')
    ic_cnt, ic_10k = X['inanim_chop_cnt'], X['inanim_chop_10k']
    ic_fix = (ic_cnt >= 2 or ic_10k > CHOP_CAP_L21)
    ic_read = (not ic_fix) and ic_cnt == 1
    body.append(
        f'- L21-R1 무생물 주어 단문 절단(22자 이하, 기성 44편 0/44): {ic_cnt}건, {ic_10k:.2f}/1만 자 '
        f'{"[고침]" if ic_fix else ("[읽기]" if ic_read else "[PASS]")}'
    )
    if ic_fix:
        fix.append(f'L21-R1 무생물 주어 단문 절단 {ic_cnt}건 ({ic_10k:.2f}/1만 자 — 복문 호흡 대신 단문 삽입 의심)')
        body += fmt_hits(HX['inanim_chop'], limit)
    elif ic_read:
        read.append(f'L21-R1 무생물 주어 단문 절단 {ic_cnt}건')
        body += fmt_hits(HX['inanim_chop'], limit)

    sc_cnt, sc_10k = X['somatic_cliche_cnt'], X['somatic_cliche_10k']
    sc_fix = (sc_cnt >= 2 or sc_10k > SOMATIC_CAP_L21)
    sc_read = (not sc_fix) and sc_cnt == 1
    body.append(
        f'- L21-R2 상투 신체 공포·긴장 캡션(기성 44편 P90 0.00, 최대 0.59/10k): {sc_cnt}건, {sc_10k:.2f}/1만 자 '
        f'{"[고침]" if sc_fix else ("[읽기]" if sc_read else "[PASS]")}'
    )
    if sc_fix:
        fix.append(f'L21-R2 상투 신체 공포·긴장 캡션 {sc_cnt}건 ({sc_10k:.2f}/1만 자 — 감각·행동 대신 상투 신체 반응 번역)')
        body += fmt_hits(HX['somatic_cliche'], limit)
    elif sc_read:
        read.append(f'L21-R2 상투 신체 공포·긴장 캡션 {sc_cnt}건')
        body += fmt_hits(HX['somatic_cliche'], limit)

    st_cnt, st_10k = X['seq_then_chain_cnt'], X['seq_then_chain_10k']
    st_fix = st_10k > SEQ_THEN_FIX_10K
    st_read = (not st_fix) and st_10k > SEQ_THEN_READ_10K
    body.append(
        f'- L21-R3 기계적 시간 계기 연쇄(문두 그런 뒤/그러고는/그 뒤로): {st_cnt}건, {st_10k:.2f}/1만 자 '
        f'{"[고침]" if st_fix else ("[읽기]" if st_read else "[PASS]")}'
    )
    if st_fix:
        fix.append(f'L21-R3 기계적 시간 계기 연쇄 {st_cnt}건 ({st_10k:.2f}/1만 자 > {SEQ_THEN_FIX_10K:.2f})')
        body += fmt_hits(HX['seq_then_chain'], limit)
    elif st_read:
        read.append(f'L21-R3 기계적 시간 계기 연쇄 {st_cnt}건 ({st_10k:.2f}/1만 자 > {SEQ_THEN_READ_L10K if False else SEQ_THEN_READ_10K:.2f})')
        body += fmt_hits(HX['seq_then_chain'], limit)
    # ---------------------------------------------------- 루프 22 (v62)
    pd_fix_n, pd_read_n = X['pseudo_dial_fix_cnt'], X['pseudo_dial_read_cnt']
    body.append('')
    body.append('### [루프 22 통합(v62): 다턴 의사대사 간접화법 문단(비율 회피) 차단(L22-R2)]')
    pd_tag = '[고침]' if pd_fix_n > 0 else ('[읽기]' if pd_read_n > 0 else '[PASS]')
    body.append(f'- L22-R2 다턴 의사대사 간접화법 문단(고침>=4턴 또는 2문단+, 기성 인용대사작 0/44): 고침 {pd_fix_n}건, 읽기 {pd_read_n}건 {pd_tag}')
    if pd_fix_n > 0:
        fix.append(f'L22-R2 다턴 의사대사 간접화법 문단 {pd_fix_n}건 (직접 대사로 풀거나 1회성 잡담 문단 삭제 필요)')
        body += fmt_hits(HX['pseudo_dial_fix'], limit)
    if pd_read_n > 0:
        read.append(f'L22-R2 3턴 간접화법 문단 {pd_read_n}건 (직접 대사 복원/잡담 감산 검토)')
        body += fmt_hits(HX['pseudo_dial_read'], limit)
    # ---------------------------------------------------- 루프 23 (v69: ai_style_ref_anon 44편 공통 맹점 및 양면 포락선 복원)
    body.append('')
    body.append('### [루프 23 통합(v69): ai_style_ref_anon 기성 44편 공통 맹점 및 양면[하한·상한] 포락선 복원 (0/44 오탐 보정)]')
    l23_specs = [
        ('pretag_dial_pct', '대사 앞 마침표 무대지문([행동.] “대사.”, 기성 중앙 0%·max 15.2%)', 25.0, 42.0, len(d.dp) >= 12),
        ('time_open_para_pct', '문단 첫머리 시간어 개시(근무일지형 전환, 기성 중앙 0%·max 6.5%)', 7.0, 11.0, len(d.np) >= 25),
        ('conn_ja_10k', '~자 즉각 기계반응 연결어미(기성 P90 8.9·max 12.1)', 12.5, 16.5, d.narr_chars >= 4000),
        ('mech_verbs_10k', '기계 조작 동사군(고치/펴/접/덮/넘기/짚/물러나, 기성 max 8.3)', 9.5, 14.5, d.narr_chars >= 4000),
        ('spatial_10k', '무대 구획 명사군(모서리/구석/안쪽/바깥/맞은편, 기성 max 11.9)', 12.5, 16.5, d.narr_chars >= 4000),
        ('ai_adv_l4_10k', '반복 지시 부사군(곧장/도로/거꾸로/마주/끝내/거듭, 기성 max 3.1)', 3.5, 6.5, d.narr_chars >= 4000),
        ('two_num_det_10k', '수관형사+분류사 계량구(두 개의/세 권의, 기성 P90 2.0·max 3.6)', 3.7, 7.5, d.narr_chars >= 4000),
    ]
    for k23, lbl23, r_thr, f_thr, active23 in l23_specs:
        v23 = float(M_asc.get(k23, 0.0))
        if active23 and v23 > f_thr:
            tag23 = '[고침]'
            fix.append(f'L23:{k23} {v23:.2f} > 극단 상한 {f_thr:.1f} ({lbl23})')
        elif active23 and v23 > r_thr:
            tag23 = '[읽기]'
            read.append(f'L23:{k23} {v23:.2f} > 기성 MAX 참고선 {r_thr:.1f} ({lbl23})')
        else:
            tag23 = '[PASS]'
        body.append(f'- `L23:{k23}` ({lbl23}): {v23:.2f} {tag23}')

    # L23-B: 잠자는 양면 포락선 (무대배치 4종 합산, 동시용접 4종 ↔ 서술 문두 접속, 심층 서술 문단, 지속상·직유, 인칭 분리 주어/대명사)
    sb4_23 = float(M_asc.get('loc_prep_10k', 0.0)) + float(M_asc.get('spatial_10k', 0.0)) + float(M_asc.get('stative_passive_10k', 0.0)) + float(M_asc.get('prop_action_10k', 0.0))
    ss4_23 = float(M_asc.get('conn_myeo_10k', 0.0)) + float(M_asc.get('conn_myeonseo_10k', 0.0)) + float(M_asc.get('han_chae_10k', 0.0)) + float(M_asc.get('conn_ja_10k', 0.0))
    conn_narr_23 = (100.0 * sum(1 for s_n23 in d.narr_sents if L23_INIT_CONN_RE.search(s_n23.lstrip())) / max(1, len(d.narr_sents))) if d.narr_sents else 0.0
    max_np_23 = max((len(p23['text']) for p23 in d.np), default=0)
    prog_23 = float(M_asc.get('prog_go_iss_10k', 0.0))
    sim_23 = float(M_asc.get('simile_10k', 0.0))
    top3_23 = float(M_asc.get('top3_subj_noun_pct', 0.0))
    pron3_23 = float(M_asc.get('pron3_subj_pct', 0.0))

    if d.narr_chars >= 4000:
        if sb4_23 > 36.0:
            sb_tag = '[고침]'
            fix.append(f'L23:stage_block_4sum_10k {sb4_23:.2f} > 36.0 (기성 44편 [12.4~25.2], max 28.7 — 위치명사·정물수동·소품조작 무대배치 과밀; 시점 인물의 주관적 판단·연상으로 치환 필요)')
        elif sb4_23 > 29.0:
            sb_tag = '[읽기]'
            read.append(f'L23:stage_block_4sum_10k {sb4_23:.2f} > 기성 MAX 28.7 (소품 위치·정물·조작 중계 과밀 점검)')
        elif sb4_23 < 7.0:
            sb_tag = '[읽기]'
            read.append(f'L23:stage_block_4sum_10k {sb4_23:.2f} < 기성 MIN 7.6 (공간·물성 접지 과소 진공 점검)')
        else:
            sb_tag = '[PASS]'
        body.append(f'- `L23:stage_block_4sum_10k` (무대배치·소품동선 4종 합산, 기성 [12.4~25.2]·max 28.7): {sb4_23:.2f} {sb_tag}')

        if ss4_23 > 54.5:
            ss_tag = '[고침]'
            fix.append(f'L23:simul_stitch_10k {ss4_23:.2f} > 54.5 (기성 44편 [16.2~39.0], max 53.1 — ~며/~면서/~한 채/~자 동시용접 과밀; 문장을 분리하고 사유 담화접속으로 전환 필요)')
        elif ss4_23 > 45.0:
            ss_tag = '[읽기]'
            read.append(f'L23:simul_stitch_10k {ss4_23:.2f} > 45.0 (~며/~면서/~한 채/~자 동시동작 용접 과밀 점검)')
        elif ss4_23 < 10.0:
            ss_tag = '[읽기]'
            read.append(f'L23:simul_stitch_10k {ss4_23:.2f} < 기성 MIN 11.4 (복합절 연결 과소 단문 분절 점검)')
        else:
            ss_tag = '[PASS]'
        body.append(f'- `L23:simul_stitch_10k` (문장 내 동시·즉각 용접 ~며/~면서/~한 채/~자, 기성 [16.2~39.0]·max 53.1): {ss4_23:.2f} {ss_tag}')

        if conn_narr_23 < 2.8:
            cn_tag = '[읽기]'
            read.append(f'L23:conn_narr_100s {conn_narr_23:.2f} < 2.8 (기성 P10 3.7·중앙 6.9 — 사유·역접 문단 REF에서 잘려 나간 논리 관절 그러나/하지만/그러니/물론/다만 복원 검토; 행동 문단 억지 삽입 금지)')
        elif conn_narr_23 > 13.0:
            cn_tag = '[읽기]'
            read.append(f'L23:conn_narr_100s {conn_narr_23:.2f} > 13.0 (서술 문두 접속어 과밀 점검)')
        else:
            cn_tag = '[PASS]'
        body.append(f'- `L23:conn_narr_100s` (서술 문두 담화접속 양면 포락선, 기성 [3.7~10.9]·중앙 6.9): {conn_narr_23:.2f} {cn_tag}')

        if d.para_reliable and d.full_chars >= 12000 and max_np_23 < 400:
            mnp_tag = '[읽기]'
            read.append(f'L23:max_np_chars {max_np_23}자 < 400자 (기성 신뢰 38편 전원 >=403자·중앙 765자 — 전 문단 요약 상자화 주의; 핵심 감각·사유 국면 2~4곳은 450~850자 심층 문단 호흡 권장)')
        else:
            mnp_tag = '[PASS]'
        body.append(f'- `L23:max_np_chars` (최장 서술 문단 호흡 깊이, 기성 38편 min 403·중앙 765자): {max_np_23}자 {mnp_tag}')

        if prog_23 < 6.2:
            pr_tag = '[읽기]'
            read.append(f'L23:prog_go_iss_10k {prog_23:.2f} < 6.2 (기성 min 5.8·중앙 14.7 — ~고 있었다 지속상 과소 회피로 정물 수동태/한 채 풍선 유발 점검)')
        elif prog_23 > 28.0:
            pr_tag = '[읽기]'
            read.append(f'L23:prog_go_iss_10k {prog_23:.2f} > 28.0 (~고 있었다 지속상 과밀 점검)')
        else:
            pr_tag = '[PASS]'
        body.append(f'- `L23:prog_go_iss_10k` (~고 있었다 지속상 양면 포락선, 기성 [8.3~26.0]·중앙 14.7): {prog_23:.2f} {pr_tag}')

        if sim_23 < 7.0:
            sm_tag = '[읽기]'
            read.append(f'L23:simile_10k {sim_23:.2f} < 7.0 (기성 P10 8.3·중앙 13.6 — 직유 과소 위축 참고; 상투 비유 외 일상 감각 직유 정상 허용)')
        elif sim_23 > 25.0:
            sm_tag = '[읽기]'
            read.append(f'L23:simile_10k {sim_23:.2f} > 25.0 (직유 과밀 점검)')
        else:
            sm_tag = '[PASS]'
        body.append(f'- `L23:simile_10k` (직유 ~처럼/~듯 양면 포락선, 기성 [8.3~22.0]·중앙 13.6): {sim_23:.2f} {sm_tag}')

        t3_r, t3_f, t3_lbl = (10.0, 13.5, '1인칭 기성 [2.1~8.0]·max 10.6') if person == 1 else (23.0, 30.0, '3인칭 기성 [3.9~22.9]·max 29.0')
        if top3_23 > t3_f:
            t3_tag = '[고침]'
            fix.append(f'L23:top3_subj_noun_pct({person}p) {top3_23:.2f}% > {t3_f:.1f}% ({t3_lbl} — 문두 고유명사/별칭 주어 도배 감산 및 자연 주어 생략 필요)')
        elif top3_23 > t3_r:
            t3_tag = '[읽기]'
            read.append(f'L23:top3_subj_noun_pct({person}p) {top3_23:.2f}% > {t3_r:.1f}% ({t3_lbl})')
        elif person == 3 and not is_mixed_pov_frame and pron3_23 < 1.0 and top3_23 > 18.0:
            t3_tag = '[읽기]'
            read.append(f'L23:pron3_vs_name_3p 그/그녀 주어 {pron3_23:.2f}% vs 상위명사 주어 {top3_23:.2f}% (기성 3P 그/그녀 중앙 18.9% — 대명사 과도 회피 및 성명/별칭 돌려막기 점검)')
        else:
            t3_tag = '[PASS]'
        body.append(f'- `L23:top3_subj_noun_pct({person}p)` ({t3_lbl}, 3P 그/그녀={pron3_23:.2f}%): {top3_23:.2f}% {t3_tag}')

        bk_cnt_23 = len(L23_BACKROOM_KIT_RE.findall(d.narr))
        bk_10k_23 = 10000.0 * bk_cnt_23 / max(1, d.narr_chars)
        if bk_10k_23 > 16.5:
            bk_tag = '[고침]'
            fix.append(f'L23:backroom_kit_10k {bk_10k_23:.2f} > 16.5 (기성 44편 중앙 0.58·최대 6.88 — 회색 기관·지하실·소품 세트장 도배 감산 및 고유 생활 공간 확장 필요)')
        elif bk_10k_23 > 10.0:
            bk_tag = '[읽기]'
            read.append(f'L23:backroom_kit_10k {bk_10k_23:.2f} > 10.0 (기성 44편 최대 6.88 — 회색 기관·후면 작업실 세트 편중 점검)')
        else:
            bk_tag = '[PASS]'
        body.append(f'- `L23:backroom_kit_10k` (회색 기관·지하·소품 세트 밀도, 기성 44편 중앙 0.58·max 6.88): {bk_10k_23:.2f} {bk_tag}')
    # ---------------------------------------------------- 루프 6~9 (loop9와 같은 표시 + 이 도구의 판정)
    body.append('')
    body.append(f'### [루프 6~9 계량 지표 판정] (loop9와 같은 표시. 기준 {nref}편. 끝의 [ ]가 이 도구의 판정이다)')
    for k, lbl, mode in QUANT_METRICS + L9_CONTROLS:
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
        flag = ''
        if mode == 'control':
            flag = ''
        elif k == 'bare_son_10k':
            if val < BARE_SON_FLOOR:
                flag = f'고침: 맨 손 하한 {BARE_SON_FLOOR} 아래'
            elif verdict.startswith('과소소거'):
                flag = f'고침: 완료 기준 (2) 과소소거(P10 {s["p10"]:.2f} 아래)'
        elif k in COMPANION:
            ext_caps = {'prop_action_10k': 16.0, 'measure_verbs_10k': 4.5}
            if k in ext_caps and val > ext_caps[k]:
                flag = f'고침: 기성 44편 MAX 극단 초과(>{ext_caps[k]:.1f}, 중복 동작·계측 지문 감산 필요)'
            elif verdict != '안':
                flag = '읽기(참고·억지우회금지)'
        else:
            cap = GUIDE_CAPS.get(k)
            reasons = []
            if cap and val > cap[0]:
                reasons.append(f'상한 {cap[0]} 초과')
            if cap and cap[1]:
                hk, lim = cap[1]
                scaled_lim = lim * len_scale
                cnt = len(H.get(hk, []))
                if cnt > scaled_lim:
                    reasons.append(f'허용 {scaled_lim}회 초과({cnt}회)')
            if verdict.startswith(('초과', '금지')):
                reasons.append(verdict)
            if reasons:
                flag = '고침: ' + ', '.join(reasons)
            elif verdict != '안':
                flag = '읽기'
        if flag.startswith('고침'):
            fix.append(f'{k} {val:.2f} ({flag[4:]})')
        elif flag.startswith('읽기'):
            read.append(f'{k} {val:.2f} {verdict}')
        body.append(f'- `{k}` ({lbl}): {val:.2f} | H P10~P90={s["p10"]:.2f}~{s["p90"]:.2f} max={s["max"]:.2f} -> **{verdict}**{(" [" + flag + "]") if flag else ""}')
    # 0건
    body.append('')
    body.append('### [0건 지향 · 루프 6~9 ZERO · 신체 결함 · 성명 꼬리표] (loop9와 같은 표시 + 이 도구의 판정)')
    for mk, lbl, mode in zero_specs():
        cnt = int(M[mk + '_cnt'])
        hs = st[mk + '_cnt']['all']
        if mode == 'pov3_strict' and person == 3 and not is_mixed_pov_frame:
            s3 = st[mk + '_cnt']['3p']
            l9flag = 'PASS' if cnt == 0 else f'FIX(3p 0/{s3["n"]})'
        elif mode == 'pov3_strict' and is_mixed_pov_frame:
            l9flag = 'PASS' if cnt == 0 else 'WARN(혼합시점)'
        elif mode == 'warn1':
            l9flag = 'PASS' if cnt == 0 else ('WARN(1건지향)' if cnt <= hs['max'] * len_scale else 'FIX')
        elif mode == 'warn_name':
            l9flag = 'PASS' if cnt <= hs['max'] * len_scale else 'FIX'
            if cnt > 0:
                l9flag += '/정성확인'
        else:
            l9flag = 'PASS' if cnt <= hs['max'] and (hs['df'] > 0 or cnt == 0) else 'FIX'
        base = mk.split('_', 1)[1] if mk.startswith(('l7z_', 'l8z_', 'l9z_', 'l9w_')) else mk
        flag = ''
        if cnt:
            if mk == 'full_name_once_v2' or base in ZERO_READ:
                flag = '읽기'
            elif mk.startswith('l9w_') or base in WARN1_BODY or (mk == 'l9z_geujeya_cog' and (person == 1 or is_mixed_pov_frame)):
                flag = f'고침: 허용 {len_scale}회 초과' if cnt > len_scale else '읽기'
            elif mk == 'l7z_binary_wonder':
                flag = '고침: 0건(루프 11 확장과 합쳐 위에 셈)'
            else:
                flag = '고침: 0건'
        if flag.startswith('고침') and mk != 'l7z_binary_wonder':
            fix.append(f'{lbl} {cnt}건')
        elif flag.startswith('읽기'):
            read.append(f'{lbl} {cnt}건')
        body.append(f'- `{lbl}`: **{cnt}건** (H df={hs["df"]}/{hs["n"]} max={hs["max"]:.0f}) [{l9flag}]{(" [" + flag + "]") if flag else ""}')
        for pi, tok, sent in H.get(mk, [])[:15]:
            body.append(f'    P{pi} [{tok}] {sent[:90]}')
    for k, lbl in (('geujeya_aratda', "L6:geujeya_aratda('그제야 … 알았-')"), ('orae_saenggak', "L6:orae_saenggak('오래 … 생각했-')")):
        hs = H.get(k, [])
        body.append(f'- `{lbl}`: **{len(hs)}건** (loop9 출력에 없던 루프 6의 0건) {"[고침: 0건]" if hs else "[PASS]"}')
        if hs:
            fix.append(f'{lbl} {len(hs)}건')
            body += fmt_hits(hs, limit)
    # 의문문 분포(loop8)
    body.append('')
    body.append('### [루프 8 서술 의문문 어미·통사 유형 분포]')
    share_flag = '편중(60%↑)' if q_sum['total_pure_q'] >= 5 and q_sum['eulkka_share_pct'] > 60.0 else '분산'
    body.append(f'- 순수 서술/자유간접 `?` 문장: **{q_sum["total_pure_q"]}문장**, `-을까/-것일까` 점유율 **{q_sum["eulkka_share_pct"]}%** [{share_flag}]{" [고침: 완료 기준 (12)]" if share_flag.startswith("편중") else ""}')
    if share_flag.startswith('편중'):
        fix.append("'-을까/-것일까' 편중(60%↑)")
    body.append(f'- 어미 유형 분포: {q_sum["subtypes"]}')
    body.append(f'- 마침표(`.`) 내적 자문 (기성 46편 84.4% 표준 한국어 자유간접화법 — 정상 허용): {q_sum["decl_q"]}')
    if HX['q11_all']:
        body.append('- 루프 11 분류(형태|화용):')
        body += fmt_hits(HX['q11_all'], limit)
    # 신체어
    body.append('')
    body.append('### [신체어 출현 요약 (--motif 상한 감시 포함)]')
    t1, t3, al = st['top1_body_10k']['all']['max'], st['top3_body_10k']['all']['max'], st['all_body_10k']['all']['max']
    body.append(f'- 합계 요약: 최빈 1종 {M["top1_body_10k"]:.2f}/10k (H max {t1:.2f}), 상위 3종 합 {M["top3_body_10k"]:.2f}/10k (H max {t3:.2f}), 62종 총합 {M["all_body_10k"]:.2f}/10k (H max {al:.2f})')
    present = [(bcnt[w], w, float(M[f'body_{w}_10k'])) for w in l8.BODY_WORDS if bcnt[w] > 0]
    for c, w, r in sorted(present, reverse=True):
        s = st[f'body_{w}_10k']['all']
        status = '안'
        if w in motifs:
            status = '소재예외 과밀(--motif 상한↑)' if r > max(6.0, s['max'] * 2.0) else '소재예외(--motif)'
        elif r > s['max'] or (s['p90'] > 0 and r > max(2.0, s['p90'] * 1.5)) or (s['p90'] == 0 and c >= (1 + len_scale)):
            status = '과다점검'
        elif s['p90'] > 0 and r > max(1.50, s['p90'] * 1.05) and c >= 4:
            status = '주의(P90↑)'
        elif r < s['p10']:
            status = 'P10↓'
        flag = ''
        if status in ('과다점검', '주의(P90↑)', '소재예외 과밀'):
            read.append(f'신체어 `{w}` {c}회 ({r:.2f}/10k, 참고 — 동의어 억지치환 금지·중복문장 감산만 검토)')
            flag = '읽기(참고·억지치환금지)'
        body.append(f'- `{w}`: {c}회 ({r:.2f}/10k) | H P10~P90={s["p10"]:.2f}~{s["p90"]:.2f} max={s["max"]:.2f} [{status}]{(" [" + flag + "]") if flag else ""}')
    # 참고
    body.append('')
    body.append('### [참고: 하한을 없앤 넷(ai_style_census.py 정의, 2026-11-19)과 기각 대조]')
    for k in FLOOR_OFF_KEYS:
        s = S('asc_' + k, pg if k == 'np_frag_mod_10k' else 'all')
        body.append(f'- {k}: {X["asc_" + k]:.3f} (기성 P10~P90 {s["p10"]:.2f}~{s["p90"]:.2f}) [참고(하한 없음)]')
    body.append('- loop9의 기각 대조 열하나는 위 표의 참고(기각) 줄이다.')
    if args.commas:
        body.append('')
        body.append(f'### [쉼표 든 서술 문장 {len(HX["commas"])}개(48-R3: ①~④가 아니면 지운다. 지운 뒤 한 번에 읽히지 않으면 되살린다)]')
        for pi, _, s in HX['commas']:
            body.append(f'    P{pi} {s}')
    if args.dump_hits:
        body.append('')
        body.append('### [적중 문단 상세 덤프 (루프 9 신규 및 주요 초과, loop9와 같은 키)]')
        dump_keys = (['l9z_' + k for k in l9.L9_ZERO] + ['l9w_' + k for k in l9.L9_WARN_ZERO]
                     + ['ind_multi', 'ledger_strict', 'asc_k_hands_eyes', 'asc_clock'] + ['full_name_once_v2'])
        for k in dump_keys:
            if H.get(k):
                body.append(f'* {k} ({len(H[k])}건):')
                for pi, tok, sent in H[k]:
                    body.append(f'  - P{pi} [{tok}] {sent}')
    # ---------------------------------------------------- 요약을 앞에
    prof = getattr(args, 'profile', 'gemini')
    L.append(f'### 요약 (profile={prof}): 고침 {len(fix)}, 읽기 {len(read)}')
    L.append('### [고침] (완료 기준 (18): 0이어야 한다. 도구 오탐은 원인 c로 적는다)')
    L += [f'- {x}' for x in fix] or ['- 없음']
    L.append('### [읽기] (완료 기준 (19): 모두 읽고 판정을 적는다)')
    L += [f'- {x}' for x in read] or ['- 없음']
    return L + body


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description='윤문지침 7절 기본 점검(루프 6~9, 48루프, 루프 10·11)')
    ap.add_argument('files', nargs='*', help='점검할 원고(작업 루트 기준 경로 또는 절대 경로)')
    ap.add_argument('--motif', default='', help='소재 신체어 예외(쉼표 구분)')
    ap.add_argument('--body-table', action='store_true', help='기준의 신체어 62종 분포도 낸다')
    ap.add_argument('--dump-hits', action='store_true', help='적중 문장을 모두 낸다(없으면 목록마다 다섯까지)')
    ap.add_argument('--commas', action='store_true', help='쉼표 든 서술 문장 전부를 문단 번호와 함께 낸다(48-R3)')
    ap.add_argument('--out', default='', help='결과 파일(작업 루트 기준 경로 또는 절대 경로)')
    ap.add_argument('--ref', default=str(REF_FILE), help='기준 파일')
    ap.add_argument('--build-ref', action='store_true', help='기준 파일을 만든다(--ref-set의 작가 목록으로)')
    ap.add_argument('--ref-set', default=DEFAULT_SET, choices=sorted(REF_SETS), help='기준 작가 목록(44: 다섯 작가, 38: 기성작가 1차 비교군)')
    ap.add_argument('--seed', default='', help='00_의도명세.json 경로 (v69 L17 설정·전문용어 자동 연동)')
    ap.add_argument('--source-prompt', default='', help='원천 아이디어·설정 프롬프트 경로 (v51 L17-R2 원천 대사 집중도 C_SP 검사)')
    ap.add_argument('--premise-terms', default='', help='작품의 정식 설정·규칙 명칭 목록(쉼표 구분, v51 L17-R3)')
    ap.add_argument('--oper-terms', default='', help='현장 약칭·작동 환유 어휘 목록(쉼표 구분, v51 L17-R3)')
    ap.add_argument('--syn', default='', help='선택적 syn_annotated.json 경로 (v51 정보기능 기저 결합)')
    ap.add_argument('--allow-dialogue-ending', action='store_true', help='사용자 명시 지시로 결말 대사 종결을 허용할 때만 지정(v53 L18-R1)')
    ap.add_argument('--profile', default='gemini', choices=['default', 'gemini'], help='집필 프로필 (Gemini 전용 기본)')
    args = ap.parse_args()
    ref_path = Path(args.ref) if Path(args.ref).is_absolute() else PKG_ROOT / args.ref
    if args.build_ref:
        ref = build_ref(args.ref_set)
        ref_path.write_text(json.dumps(ref, ensure_ascii=False, indent=0), encoding='utf-8')
        print(f'wrote {ref_path.name}: {ref["n_works"]} works, {ref["person_split"]}, authors={ref["authors"]}')
        if not args.files:
            return
    ref = json.loads(ref_path.read_text(encoding='utf-8'))
    motifs = {m.strip() for m in args.motif.split(',') if m.strip()}
    lines = [f'# loop10_lite_check ({TOOL_DATE}) 기준: 익명 기준원고 {ref["n_works"]}편, '
             f'1인칭 {ref["person_split"]["1p"]} / 3인칭 {ref["person_split"]["3p"]}, 만든 날 {ref["built"]}, 파일 {ref_path.name}']
    if motifs:
        lines.append(f'- 소재 신체어 예외(--motif): {", ".join(sorted(motifs))} (단, 단일 6.0↑·기성 max 2배↑ 또는 top3/all 합 초과 시 경고)')
    if args.body_table:
        lines.append(f'### 기준 {ref["n_works"]}편 신체어 62종 분포 (10k full)')
        for w in l8.BODY_WORDS:
            lines.append(f'- `{w}`: {l8.fmt_stat(ref["stats"][f"body_{w}_10k"]["all"])}')
    for fp in args.files:
        p = Path(fp) if Path(fp).is_absolute() else PKG_ROOT / fp
        lines += check(p, ref, motifs, args)
        lines.append('')
    text = '\n'.join(lines)
    if args.out:
        op = Path(args.out) if Path(args.out).is_absolute() else PKG_ROOT / args.out
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(text + '\n', encoding='utf-8')
        print('\n'.join(l for l in lines if l.startswith(('#', '- 없음')) or l.startswith('- ') and len(l) < 200)[:4000])
    else:
        print(text)


if __name__ == '__main__':
    main()
