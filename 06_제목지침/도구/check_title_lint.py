#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
06_제목지침/도구/check_title_lint.py
완고 후행 제목 명명 프로토콜(06_제목지침/00_제목지침_미학분석_및_생성규칙.md)의
기설치 정형 기호성 · 형태·통사·표기 및 14대 하드 린트(Hard Lint) 정량 검증기
(Python 3.10+ 표준 라이브러리 전용 · 100% Zero-Example 무예시 구조 검증).

사용 예:
  python -X utf8 -I -B check_title_lint.py "<후보1>" "<후보2>" "<후보3>" "<후보4>" --body 최종원고.txt --json
  python -X utf8 -I -B check_title_lint.py --self-test
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any


HANGUL_SYL_RE = re.compile(r"[가-힣]")
HANJA_CHAR_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]")
ONE_SYL_HANJA_OK_RE = re.compile(r"^[가-힣]\([\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]+\)$")
PURE_FOREIGN_SENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9 ,']+?[A-Za-z]$")

FORBIDDEN_PUNCT_COMMON_RE = re.compile(r"""[?!;:—―~…“”‘’"'「」『』《》〈〉\[\]{}/\\|@#$%^&*+=_]|\.{2,}""")
FORBIDDEN_HYPHEN_RE = re.compile(r"-")

# §Ⅳ.1 & 하드린트 #11: 성상·감정·온도·시간·분사형 수식어 금지
BANNED_MODIFIER_RE = re.compile(
    r"(?:^|\s)(?:"
    r"푸른|붉은|검은|하얀|노란|잿빛|창백한|"
    r"차가운|뜨거운|따뜻한|미지근한|시린|서늘한|"
    r"슬픈|외로운|쓸쓸한|아픈|조용한|고요한|적막한|"
    r"오래된|낡은|작은|머나먼|아득한|마지막|"
    r"기울어진|부서진|무너진|깨어진|깨진|갈라진|찢어진|얼어붙은|식어버린|식어\s*버린|"
    r"닫힌|열린|잊힌|잊혀진|버려진|숨겨진|감춰진|남겨진|사라진|지워진"
    r")(?=\s|$)"
)

# §Ⅳ.1 & 하드린트 #11: 등위 병렬 'A와/과 B' 금지
COORD_WA_GWA_RE = re.compile(r"[가-힣0-9]+(?:와|과)\s+[가-힣0-9]+")

# §Ⅳ.1 & 하드린트 #11: 습관적 'X의 Y' (경로 A 근대 학술 정전 패러디만 예외 옵션 허용)
GENITIVE_UI_RE = re.compile(r"^(.+)의\s+([가-힣A-Za-z0-9]+)$")
ACADEMIC_PARODY_HEAD_RE = re.compile(
    r"^(?:기원|계보|구조|원리|법칙|증명|해석|비판|탄생|발견|조건|역사|분류|정의)$"
)
AI_CLICHE_GENITIVE_HEAD_RE = re.compile(
    r"^(?:온도|무게|밀도|농도|속도|거리|각도|깊이|높이|시간|계절|기억|흔적|잔상|여백|빈칸|침묵|그림자|조각|파편|자리|얼굴|목소리|냄새|빛깔)$"
)

# 하드린트 #9: 단층 추상 상투어 및 거대·통속 서정 추상어 단독/중심어 금지
ABSTRACT_CLICHE_EXACT = {
    "균열",
    "경계",
    "침묵",
    "여백",
    "잔상",
    "심연",
    "부재",
    "구실",
    "파편",
    "흔적",
    "온도",
    "투영",
    "간극",
    "단절",
    "체온",
    "임계점",
    "특이점",
    "소실점",
    "영원",
    "운명",
    "숙명",
    "기적",
    "구원",
    "진심",
    "영혼",
}
ROMANTIC_GENERIC_ABSTRACT_WARN = {
    "사랑",
    "약속",
    "행복",
    "희망",
    "인연",
    "기억",
    "시간",
    "순간",
}

# 하드린트 #8: 부정어('~ 없다') 의존 반쪽짜리 명사 단독 표제 금지
HALF_DEPENDENT_EXACT = {
    "하릴",
    "어처구니",
    "느닷",
    "턱",
    "위아래",
    "두말",
    "아랑곳",
    "온데간데",
}

# 하드린트 #5: AI 창작 경구·역설 퀴즈 문장
SHALLOW_QUIZ_SENT_RE = re.compile(
    r"(?:"
    r"^([가-힣]{1,6})[은는]\s*\1의\s+[가-힣]+(?:이다|다)$|"
    r"(?:지\s*않는다|지\s*못한다|법이\s*없다)$"
    r")"
)

# 하드린트 #5 (기설치 정형 기호성 게이트):
# 동형 두 동사 어간 중첩이 없는 일반 부정·완료·진행 설명 관형구(Ad-hoc Descriptive Caption) 원천 차단
AD_HOC_DESCRIPTIVE_MODIFIER_RE = re.compile(
    r"(?:"
    r"[가-힣]+지\s*(?:않는|않은|않을|못한|못하는|못할)\s+[가-힣]+|"
    r"(?:^|\s)(?:않는|않은|없는|못한|남아\s*있는|놓여\s*있는|열려\s*있는|닫혀\s*있는|걸려\s*있는|비어\s*있는|잠겨\s*있는|남겨\s*둔)\s+[가-힣]+|"
    r"[가-힣]+(?:어|아)\s*(?:버린|있는|둔|놓은)\s+[가-힣]+|"
    r"[가-힣]+고\s*있는\s+[가-힣]+"
    r")$"
)

# 한국어 비문 수사 (상위 지침 공통)
BAD_NUMERAL_TITLE_RE = re.compile(
    r"(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔|한|두|세|네|다섯|여섯|일곱|여덟|아홉|스무)\s*"
    r"(?:초|분|퍼센트|센티|미터|킬로|그램|원|층|호|년|월|주일)(?![가-힣])"
)

# 한국어 완결 서술문 어미 (서사 소설에서는 --allow-external-prompt 실재 발문 전유 외 창작 평서문 차단!)
COMPLETE_KO_PREDICATE_RE = re.compile(
    r"(?:한다|된다|이다|있다|없다|온다|간다|본다|준다|받는다|남는다|열린다|닫힌다|"
    r"합니다|됩니다|입니다|있습니다|없습니다|옵니다|갑니다|봅니다|줍니다|받습니다|남습니다|"
    r"[가-힣]+는다|[가-힣]+았다|[가-힣]+었다|[가-힣]+였다|[가-힣]+겠다|[가-힣]+니다)$"
)
COMPLETE_KO_POLITE_CLAUSE_RE = re.compile(
    r"\s[가-힣]+(?:아요|어요|해요|예요|에요|세요|군요|네요|래요|나요|까요|지요|죠)$"
)
COMPLETE_KO_ADJ_CLAUSE_RE = re.compile(
    r"\s[가-힣]*(?:롭다|스럽다|답다|같다|싶다|맞다|크다|작다|길다|짧다|멀다|깊다|높다|낮다|좋다|싫다|밝다|어둡다|뜨겁다|차갑다|무겁다|가볍다|많다|적다|빠르다|느리다|다르다)$"
)
LOANWORD_NDA_NOUNS = {
    "베란다", "판다", "아젠다", "어젠다", "르완다", "우간다", "아나콘다",
    "프로파간다", "라벤다", "미란다", "아만다", "완다", "브렌다", "린다",
}


def _is_complete_korean_predicate(pure_ko: str) -> bool:
    if not pure_ko:
        return False
    if COMPLETE_KO_PREDICATE_RE.search(pure_ko):
        return True
    if COMPLETE_KO_POLITE_CLAUSE_RE.search(pure_ko):
        return True
    if COMPLETE_KO_ADJ_CLAUSE_RE.search(pure_ko):
        return True
    if len(pure_ko) >= 2 and pure_ko[-1] == "다":
        penult = pure_ko[-2]
        if 0xAC00 <= ord(penult) <= 0xD7A3:
            jong = (ord(penult) - 0xAC00) % 28
            # 종성 ㅆ(20): 과거/추정 평서문('-았/었/였/갔/왔/했/됐/졌/쳤/겠+다') — 명사 예외 0건
            if jong == 20:
                return True
            # 종성 ㄴ(4): 현재 평서문('-ㄴ다': 마친다/보낸다/논한다/간다 등) — 외래어 명사 제외
            if jong == 4:
                last_word = pure_ko.split()[-1]
                if last_word not in LOANWORD_NDA_NOUNS:
                    return True
    return False

ENDING_SELF_EXPLAIN_RE = re.compile(
    r"(?:라는\s*뜻이었다|라는\s*의미였다|인\s*셈이었다|이라는\s*것을\s*깨달았다|그것이\s*바로)"
)

ADMIN_STAMP_4SYL_RE = re.compile(
    r"^(?:[가-힣]{2}\s*(?:없음|통과|보류|불가|미달|완료|종료|대기|불허|제외|정상)|(?:무사|정상|이상|문제)\s*[가-힣]{2})$"
)

NON_VERBAL_GI_NOUN_TAIL_RE = re.compile(
    r"(?:수기|일기|후기|전기|초기|말기|중기|세기|연대기|이야기|기울기|줄기|열기|냉기|온기|습기|향기|연기|공기|무기|악기|식기|용기|계기|위기|호기|장기|단기|집기|표기|복기|수신기|발신기|계산기|비행기|환절기|개화기|성수기|비수기)$"
)
VERBAL_GERUND_TITLE_RE = re.compile(
    r"^(?:[가-힣]+\s+[가-힣]+기|[가-힣]{2,}(?:하기|되기|치기|내기|두기|떼기|쓰기|보기|찾기|잡기|맞추기|거두기|바꾸기|지우기|버리기|만들기|세우기|지키기|열기|닫기|풀기|묶기|읽기|듣기|걷기|살기|먹기|입기|벗기|타기|밀기|끌기|막기|받기|나누기|모으기|버티기|기다리기|떠나기))$"
)

# 2~3음절 고유어/일상 복합어에서 본문 접지 인정할 자립 내용 형태소
NATIVE_FREE_CONTENT_ROOTS = {
    "값", "삯", "품", "몫", "맛", "밤", "낮", "집", "방", "문", "길", "벽",
    "물", "불", "밥", "술", "옷", "몸", "발", "눈", "귀", "입", "숨", "잠",
    "꿈", "빚", "돈", "선", "칸", "줄", "결", "빛", "땅", "돌", "꽃", "씨",
}
# 보조 국면 금전·정산·요금 명사 과대대표 점검용 (자격 2: 전 구간 무게중심)
FEE_SETTLEMENT_TITLE_RE = re.compile(
    r"^(?:(?:수업|수강|입장|대여|임대|사용|수수|관람|통행|진료|치료|위자|보관|연체|취소|배송|중개|소개)료|"
    r"(?:작업|인건|재료|수리|유지|관리|교습|강습|학|생활|체류|교통|식|실)비|"
    r"(?:제|품|몸|밥|술|집|방|땅|차|책|약|입|이름|얼굴|자리)값|"
    r"(?:위약|보증|상환|합의|위로|계약|해약|선|잔|원|대|지원|보조|장학|퇴직)금|"
    r"수당|품삯|학자금|정산|환불|실비)$"
)
BODY_PAYMENT_TX_RE = re.compile(
    r"(?:정산|환불|결제|송금|입금|계좌|수수료|위약금|보증금|원금|상환|청구서|견적서|영수증|할부|일시불)"
)
MANUAL_MODE_COMPOUND_RE = re.compile(
    r"^(단독|야간|동계|하계|비상|무인|원격|수동|자동|교대|합동|밀착|긴급)\s*"
    r"(산행|등반|비행|항해|운행|주행|보행|잠수|순찰|근무|훈련|작전|관측|탐사|출동|수색|기동)$"
)


def lint_title(
    title: str,
    *,
    body_text: str = "",
    allow_academic_parody: bool = False,
    allow_external_prompt: bool = False,
    allow_meta_frame: bool = False,
    non_narrative: bool = False,
) -> dict[str, Any]:
    raw = title.strip()
    issues: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    if not raw:
        issues.append({"code": "EMPTY_TITLE", "message": "제목이 비어 있습니다."})
        return {"title": raw, "status": "FAIL", "issues": issues, "warnings": warnings}

    if "\n" in raw or "\r" in raw:
        issues.append({"code": "MULTILINE_TITLE", "message": "제목은 단일 행이어야 합니다."})

    hangul_syls = HANGUL_SYL_RE.findall(raw)
    n_hangul = len(hangul_syls)
    has_hanja = bool(HANJA_CHAR_RE.search(raw))
    has_latin = bool(re.search(r"[A-Za-z]", raw))
    has_digits = bool(re.search(r"[0-9]", raw))
    words = raw.split()
    pure_ko = re.sub(r"\([\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]+\)$", "", raw).strip()

    # 1. 특수 문장부호 검사 (§Ⅳ.1 & 하드린트 #12)
    if FORBIDDEN_PUNCT_COMMON_RE.search(raw):
        issues.append(
            {
                "code": "HL12_FORBIDDEN_PUNCT",
                "message": "금지 문장부호(?, !, …, :, —, 따옴표·괄호 등)가 포함되어 있습니다.",
            }
        )
    if FORBIDDEN_HYPHEN_RE.search(raw) and not non_narrative:
        issues.append(
            {
                "code": "HL12_FORBIDDEN_HYPHEN",
                "message": "서사 소설 제목에는 하이픈(-)을 쓰지 않습니다(메타-서사 경로 C-3도 띄어쓰기 1칸 사용).",
            }
        )
    if "," in raw and n_hangul > 0:
        issues.append(
            {
                "code": "HL12_KOREAN_COMMA",
                "message": "한국어 제목에는 쉼표(,)로 구절을 쪼개지 않습니다.",
            }
        )
    if "." in raw:
        issues.append(
            {
                "code": "HL12_TRAILING_PERIOD",
                "message": "제목에는 마침표(.)를 찍지 않습니다.",
            }
        )

    # 2. 괄호·한자 표기 대원칙 (§Ⅳ.1 & 하드린트 #13)
    if "(" in raw or ")" in raw or has_hanja:
        if not ONE_SYL_HANJA_OK_RE.match(raw):
            issues.append(
                {
                    "code": "HL13_HANJA_OR_PAREN",
                    "message": "2음절 이상 제목의 괄호 한자 병기 및 일반 괄호는 금지됩니다(오직 1음절 동음 이중노출 'X(漢字)'만 허용).",
                }
            )

    # 3. 아라비아 숫자·영한 혼종·장식 외국어 (§Ⅳ.1 & 하드린트 #13)
    if has_digits:
        issues.append(
            {
                "code": "HL13_RAW_DIGITS",
                "message": "제목에 아라비아 숫자(0~9)를 직접 노출하지 않습니다(관용 성어 수치 변이는 한글 한자어 수사 사용).",
            }
        )
    if n_hangul > 0 and has_latin:
        issues.append(
            {
                "code": "HL13_MIXED_SCRIPT",
                "message": "한글과 영문 알파벳을 한 제목 안에 혼종 표기하지 않습니다.",
            }
        )
    if n_hangul == 0 and has_latin:
        if not PURE_FOREIGN_SENT_RE.match(raw) or len(words) < 4:
            issues.append(
                {
                    "code": "HL13_ORNAMENTAL_FOREIGN",
                    "message": "번역 가능한 단발 장식 외국어 명사구는 금지됩니다(외국어는 번역 불능 중의성을 지닌 4어절+ 실재 완결 발문·정전 구절 전유만 허용).",
                }
            )

    # 4. 한국어 음절 길이 양극단 법칙 & 즉석 창작 평서문/설명 관형구 원천 차단 (§Ⅲ~Ⅳ & 하드린트 #5, #12)
    is_complete_sent = bool(n_hangul > 0 and _is_complete_korean_predicate(pure_ko))
    if n_hangul > 0:
        if is_complete_sent:
            if (not non_narrative) and (not allow_external_prompt):
                issues.append(
                    {
                        "code": "HL05_AD_HOC_DECLARATIVE_SENT",
                        "message": (
                            f"서사 소설에서 즉석 창작한 한국어 완결 서술문('{raw}')은 기설치 정형 기호가 아닌 줄거리 요약문(Caption)이므로 탈락합니다. "
                            "비서사 산문(--non-narrative)이거나 실제 학문·고전에 원형이 실재하는 무편집 발문 전유(--allow-external-prompt)일 때만 허용됩니다."
                        ),
                    }
                )
            elif allow_external_prompt and not non_narrative:
                warnings.append(
                    {
                        "code": "PATH_D_EXTERNAL_PROMPT_CHECK",
                        "message": f"'{raw}': 경로 D 실재 외부 발문 전유 예외로 통과했으나, AI 창작 문장이 아니라 실제 외부 문헌/시험 발문 원형이며 모든 어휘가 이중 결속되는지 재확인하십시오.",
                    }
                )
        else:
            if n_hangul >= 8:
                issues.append(
                    {
                        "code": "HL12_AWKWARD_LENGTH_PHRASE",
                        "message": f"한국어 비문장 제목이 {n_hangul}음절입니다. 1~7음절(1~3어절) 초압축 기호로 깎거나 검증된 실재 외부 완결 발문만 허용됩니다.",
                    }
                )
            elif len(words) >= 4:
                issues.append(
                    {
                        "code": "HL12_TOO_MANY_WORDS",
                        "message": f"단형 제목의 어절 수({len(words)}어절)가 과다합니다(1~3어절 이내).",
                    }
                )

    if (not non_narrative) and n_hangul > 0 and AD_HOC_DESCRIPTIVE_MODIFIER_RE.search(pure_ko):
        issues.append(
            {
                "code": "HL05_AD_HOC_DESCRIPTIVE_MODIFIER",
                "message": (
                    f"동형 두 동사 어간 중첩이 없는 일반 부정·완료·진행 설명 관형구('{raw}')는 "
                    "기설치 단일 기호가 아니라 줄거리 상황 설명구(Caption)이므로 원천 탈락합니다."
                ),
            }
        )

    # 5. 성상·감정·분사 형용사 / '와·과' 병렬 / 습관적 'X의 Y' (§Ⅳ.1 & 하드린트 #11)
    m_mod = BANNED_MODIFIER_RE.search(raw)
    if m_mod:
        issues.append(
            {
                "code": "HL11_BANNED_ADJECTIVE",
                "message": f"금지된 성상·감정·시간·분사형 수식어('{m_mod.group(0).strip()}')가 포함되어 있습니다.",
            }
        )

    if COORD_WA_GWA_RE.search(raw):
        issues.append(
            {
                "code": "HL11_COORD_WA_GWA",
                "message": "양극을 게으르게 이어 붙인 등위 병렬('A와/과 B')은 전면 금지됩니다.",
            }
        )

    m_gen = GENITIVE_UI_RE.match(raw)
    if m_gen:
        left_part, head_noun = m_gen.group(1).strip(), m_gen.group(2).strip()
        if AI_CLICHE_GENITIVE_HEAD_RE.match(head_noun):
            issues.append(
                {
                    "code": "HL11_CLICHE_GENITIVE_UI",
                    "message": f"AI 상습 서정 소유격 구조('{left_part}의 {head_noun}')는 전면 금지됩니다.",
                }
            )
        elif allow_academic_parody and ACADEMIC_PARODY_HEAD_RE.match(head_noun) and len(left_part.split()) == 1:
            warnings.append(
                {
                    "code": "PATH_A_ACADEMIC_PARODY_CHECK",
                    "message": f"'{raw}': 경로 A 근대 학술 정전 패러디 예외로 통과했으나, 실재 학술 정전 구조의 180도 역전이 맞는지 재확인하십시오.",
                }
            )
        else:
            issues.append(
                {
                    "code": "HL11_HABITUAL_GENITIVE_UI",
                    "message": "학술 정전 패러디(--allow-academic-parody) 이외의 습관적 'X의 Y' 조합은 금지됩니다.",
                }
            )

    # 6. 단층·거대 추상 상투어 & 반쪽 의존 어휘 & 창작 경구 퀴즈문 & 비문 수사 & 비메타 '-기' (#3, #5, #8, #9)
    if pure_ko in ABSTRACT_CLICHE_EXACT:
        issues.append(
            {
                "code": "HL09_ABSTRACT_CLICHE",
                "message": f"범용 단층·거대 추상 상투어('{pure_ko}') 단독 제목은 금지됩니다(숫자·동음 말장난으로 거대 추상어를 합리화하는 우회 포함).",
            }
        )
    elif pure_ko in ROMANTIC_GENERIC_ABSTRACT_WARN:
        warnings.append(
            {
                "code": "GATE2_GENERIC_ABSTRACT_CHECK",
                "message": f"범용 서정 추상어('{pure_ko}') 단독 표제입니다. 생성 자격 2·3(전 구간 구체성·문자적 이중 실재)을 충족하는 기설치 구체 기호 후보를 우선 검토하십시오.",
            }
        )
    if pure_ko in HALF_DEPENDENT_EXACT:
        issues.append(
            {
                "code": "HL08_HALF_DEPENDENT_WORD",
                "message": f"부정어('~ 없다') 없이 단독 자립이 어색한 의존 어휘('{pure_ko}')입니다.",
            }
        )
    if SHALLOW_QUIZ_SENT_RE.search(raw):
        issues.append(
            {
                "code": "HL05_SHALLOW_QUIZ_SENTENCE",
                "message": "AI 창작 경구·역설 퀴즈형 문장('A는 A의 ~다' / '~지 않는다')은 금지됩니다.",
            }
        )
    if BAD_NUMERAL_TITLE_RE.search(raw):
        issues.append(
            {
                "code": "BAD_KOREAN_NUMERAL",
                "message": "한국어 수사+단위 결합 규범 위반(예: *서른 초, *스물한 퍼센트)이 포함되어 있습니다.",
            }
        )
    if n_hangul == 4 and ADMIN_STAMP_4SYL_RE.match(pure_ko) and not non_narrative:
        issues.append(
            {
                "code": "HL03_ADMIN_STAMP_4SYL",
                "message": f"메마른 현대 행정·점검·출입 판정 도장형 4음절 명사구('{pure_ko}')입니다(하드린트 #3 탈락).",
            }
        )
    if (
        (not non_narrative)
        and (not allow_meta_frame)
        and n_hangul >= 3
        and VERBAL_GERUND_TITLE_RE.match(pure_ko)
        and not NON_VERBAL_GI_NOUN_TAIL_RE.search(pure_ko)
    ):
        issues.append(
            {
                "code": "HL05_MANUAL_GERUND_WITHOUT_META",
                "message": (
                    f"실용서·동작 명사형('-기') 구문('{pure_ko}')은 작중 타인의 서사 텍스트를 모방·재연하는 "
                    "메타-서사 작품(경로 C-3, --allow-meta-frame) 외의 일반 소설에서는 탈락합니다."
                ),
            }
        )

    # 7. 생성 자격 2·3(전 구간 무게중심·문자적 실재·결말 자가해설) 본문 대조 점검
    if not non_narrative and FEE_SETTLEMENT_TITLE_RE.match(pure_ko):
        tx_ratio = 0.0
        if body_text.strip():
            _b_paras = [p.strip() for p in re.split(r"\n\s*\n", body_text.strip()) if p.strip()]
            if _b_paras:
                tx_ratio = sum(1 for p in _b_paras if BODY_PAYMENT_TX_RE.search(p)) / len(_b_paras)
        if (not body_text.strip()) or tx_ratio < 0.18:
            warnings.append(
                {
                    "code": "GATE2_SUBAXIS_FEE_NOUN_CHECK",
                    "message": (
                        f"금전·요금·정산 명사 표제('{pure_ko}')입니다. 돈·정산이 전 구간(70%+) 중심축이 아닌 보조 삽화라면 "
                        "생성 자격 2(전 구간 무게중심 대표성) 미달로 폐기하십시오."
                    ),
                }
            )

    if body_text.strip() and not non_narrative:
        _m_manual = MANUAL_MODE_COMPOUND_RE.match(pure_ko)
        if _m_manual and (_m_manual.group(1) not in body_text) and (pure_ko.replace(" ", "") not in body_text.replace(" ", "")):
            issues.append(
                {
                    "code": "HL07_UNGROUNDED_MANUAL_COMPOUND",
                    "message": (
                        f"작중 본문에 양태어('{_m_manual.group(1)}')가 문자적으로 실재하지 않는 반의 매뉴얼 복합명사('{pure_ko}')입니다 "
                        "(생성 자격 3 문자적 이중 실재 위반 — 하드린트 #7 탈락)."
                    ),
                }
            )
        paras = [p.strip() for p in re.split(r"\n\s*\n", body_text.strip()) if p.strip()]
        if len(words) >= 2 and n_hangul >= 5 and pure_ko in body_text:
            warnings.append(
                {
                    "code": "HL10_BODY_PHRASE_OVERLAP",
                    "message": f"2어절 이상 제목('{pure_ko}')이 본문 구절에 그대로 등장합니다. 단순 문장·대사 발췌가 아니라 외부 의미 전복 기호인지 점검하십시오.",
                }
            )
        if paras and pure_ko and pure_ko in paras[-1]:
            if ENDING_SELF_EXPLAIN_RE.search(paras[-1]):
                issues.append(
                    {
                        "code": "AXIOM1_ENDING_SELF_EXPLANATION",
                        "message": "마지막 문단에서 제목 어휘를 직접 풀이·자가 해설하는 구문이 감지되었습니다(공리 1.3 위반).",
                    }
                )
            else:
                warnings.append(
                    {
                        "code": "AXIOM1_ENDING_TITLE_ECHO",
                        "message": "마지막 문단에 제목 어휘가 직접 등장합니다. 제목 의미를 서술자가 친절히 대변·해설하고 있지 않은지 확인하십시오.",
                    }
                )
        if (
            n_hangul >= 2
            and len(words) == 1
            and not is_complete_sent
            and pure_ko not in body_text
        ):
            sub_stems = [pure_ko[i : i + 2] for i in range(len(pure_ko) - 1)]
            has_2syl_anchor = any(st in body_text for st in sub_stems)
            has_native_root_anchor = False
            if not has_2syl_anchor and n_hangul <= 3:
                for ch in (pure_ko[0], pure_ko[-1]):
                    if ch in NATIVE_FREE_CONTENT_ROOTS:
                        root_rx = re.compile(
                            r"(?:^|\s|[가-힣])" + re.escape(ch) + r"(?:이|가|을|를|은|는|도|만|에|으로|에서|\s|[.,])"
                        )
                        if len(root_rx.findall(body_text)) >= 2:
                            has_native_root_anchor = True
                            break
            if not has_2syl_anchor and not has_native_root_anchor:
                warnings.append(
                    {
                        "code": "GATE3_ZERO_BODY_ANCHOR_CHECK",
                        "message": (
                            f"단형 표제('{pure_ko}') 및 핵심 어근이 본문에 등장하지 않습니다. "
                            "작중에 없는 타 영역 민속 의례·전문 사물을 2단계 수수께끼로 끌어온 경우라면 생성 자격 3 미달로 폐기하십시오"
                            "(독자가 해설 없이 0.5초 만에 알아듣는 기설치 보편 관계·상태·고전 기호는 정상 통과)."
                        ),
                    }
                )

    return {
        "title": raw,
        "hangul_syllables": n_hangul,
        "word_count": len(words),
        "status": "PASS" if not issues else "FAIL",
        "issues": issues,
        "warnings": warnings,
    }


def _run_self_test() -> int:
    # 100% 무예시(Zero-Example) 구조 검증용 중립 합성 토큰 자가 테스트
    must_pass_fiction = [
        "단일기호",
        "Verify Or Falsify That Every Node Remains Finite",
        "열에 아홉 칸",
        "무명",
        "걷는 선",
        "사면오가",
        "가(假)",
        "직무 평",
    ]
    for t in must_pass_fiction:
        res = lint_title(t)
        assert res["status"] == "PASS", f"Expected PASS for fiction structural token '{t}', got: {res}"

    res_acad = lint_title("측량의 계보", allow_academic_parody=True)
    assert res_acad["status"] == "PASS", f"Expected PASS for academic parody token, got: {res_acad}"

    res_prompt = lint_title("기록은 남는다", allow_external_prompt=True)
    assert res_prompt["status"] == "PASS", f"Expected PASS for verified external prompt token, got: {res_prompt}"

    res_meta = lint_title("문서 따라쓰기", allow_meta_frame=True)
    assert res_meta["status"] == "PASS", f"Expected PASS for meta-narrative mimetic gerund, got: {res_meta}"

    for t in ("형식-따라쓰기", "기록은 남는다", "표준절차는준수되어야한다", "Notes on Quiet Systems"):
        res_nn = lint_title(t, non_narrative=True)
        assert res_nn["status"] == "PASS", f"Expected PASS for non-narrative token '{t}', got: {res_nn}"

    must_fail_fiction = [
        "식어버린 도형",
        "철판의 밀도",
        "서른 분의 구역",
        "적발 0건의 구역",
        "푸른 새벽과 침묵",
        "균열",
        "경계",
        "침묵",
        "운명",
        "숙명",
        "무명(無名)",
        "기록은 거짓말을 하지 않는다",
        "규칙은 규칙의 그림자다",
        "새벽 세 시 반의 식어 버린 복도 공기",
        "중간 점검: 두 번째 밤",
        "누구의 자리인가?",
        "하릴",
        "Silence",
        # 기설치 기호성 게이트(즉석 창작 평서문 / 일반 부정·완료 관형구 / 비메타 '-기' / 행정 도장어)
        "창문이 먼저 닫혔다",
        "점검을 마친다",
        "기록은 남는다",
        "적히지 않은 칸",
        "열지 않은 서랍",
        "남아 있는 자리",
        "선 긋기",
        "점검 완료",
    ]
    for t in must_fail_fiction:
        res = lint_title(t)
        assert res["status"] == "FAIL", f"Expected FAIL for bad fiction title '{t}', got: {res}"

    res_end_explain = lint_title(
        "단일기호",
        body_text="첫 문단이다.\n\n그들의 관계는 결국 단일기호라는 뜻이었다.",
    )
    assert res_end_explain["status"] == "FAIL", f"Expected FAIL on ending self-explanation, got: {res_end_explain}"

    res_manual_fail = lint_title(
        "원격 관측",
        body_text="첫 문단이다.\n\n그는 방안에서 관측 일지만 조용히 덮었다.",
    )
    assert res_manual_fail["status"] == "FAIL" and any(
        i["code"] == "HL07_UNGROUNDED_MANUAL_COMPOUND" for i in res_manual_fail["issues"]
    ), f"Expected HL07_UNGROUNDED_MANUAL_COMPOUND FAIL, got: {res_manual_fail}"

    print("[SELF-TEST PASS] check_title_lint.py verified (Pre-existing Signhood · Zero-Example structural tokens).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="06_제목지침 기설치 기호성 & 14대 하드 린트 정량 검증기")
    ap.add_argument("titles", nargs="*", help="검증할 제목 후보(1개 이상)")
    ap.add_argument("--body", default="", help="완고 본문 텍스트 파일 경로(선택)")
    ap.add_argument(
        "--allow-academic-parody",
        action="store_true",
        help="경로 A 근대 학술 정전 패러디('X의 기원/계보' 등) 예외 허용",
    )
    ap.add_argument(
        "--allow-external-prompt",
        action="store_true",
        help="경로 D 실재 외부 학술·시험·고전 완결 발문 무편집 전유 예외 허용",
    )
    ap.add_argument(
        "--allow-meta-frame",
        action="store_true",
        help="경로 C-3 메타-서사 액자 모방 한정 '[서사매체어 + 모방 명사형(-기)]' 예외 허용",
    )
    ap.add_argument(
        "--non-narrative",
        action="store_true",
        help="비서사 산문(비평·에세이) 분기 허용",
    )
    ap.add_argument("--json", action="store_true", help="JSON 출력")
    ap.add_argument("--self-test", action="store_true", help="내장 자가 테스트 실행")
    args = ap.parse_args()

    if args.self_test:
        return _run_self_test()

    if not args.titles:
        ap.error("검증할 제목을 1개 이상 입력하거나 --self-test를 사용하십시오.")

    body_text = ""
    if args.body:
        body_text = pathlib.Path(args.body).read_text(encoding="utf-8")

    results = [
        lint_title(
            t,
            body_text=body_text,
            allow_academic_parody=args.allow_academic_parody,
            allow_external_prompt=args.allow_external_prompt,
            allow_meta_frame=args.allow_meta_frame,
            non_narrative=args.non_narrative,
        )
        for t in args.titles
    ]
    batch_warnings: list[dict[str, str]] = []
    passed = [r for r in results if r["status"] == "PASS"]
    if len(passed) >= 3:
        n_short_core = sum(1 for r in passed if 1 <= r["hangul_syllables"] <= 3)
        if n_short_core == 0:
            batch_warnings.append(
                {
                    "code": "STEP2_CORE_SIGN_MISSING_WARN",
                    "message": (
                        "통과 후보군에 1~3음절 기설치 단형 기호(경로 A·B)가 0개입니다. "
                        "Step 2 규율에 따라 경로 A·B의 자립 단형어/호칭/정전 기호 후보를 최소 2개 이상 함께 비교하십시오."
                    ),
                }
            )
    any_fail = any(r["status"] != "PASS" for r in results)

    if args.json:
        print(
            json.dumps(
                {
                    "overall": "PASS" if not any_fail else "FAIL",
                    "checked": len(results),
                    "batch_warnings": batch_warnings,
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for bw in batch_warnings:
            print(f"[BATCH-WARN:{bw['code']}] {bw['message']}")
        for r in results:
            print(f"[{r['status']}] {r['title']} ({r['hangul_syllables']}음절, {r['word_count']}어절)")
            for iss in r["issues"]:
                print(f"  - [FAIL:{iss['code']}] {iss['message']}")
            for w in r["warnings"]:
                print(f"  - [WARN:{w['code']}] {w['message']}")

    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main())
