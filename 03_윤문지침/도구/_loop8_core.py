# -*- coding: utf-8 -*-
"""루프 8 계량 문체·신체어·의문문 유형 자체 점검 도구.

기성작가 38편(기성작가/*/*.md)을 기준으로 루프 6·7 지표·신체어 62종·4대 부작용에 더해,
루프 8(46-1 「출계」 사용자 평가·전수 정독)에서 발굴한:
- 설계 메타어('값/값을 치르다') 본문 유출
- 서술 의문문 어미·통사 다양성 (`-을까/-것일까?`, `의문사 + -을까?`, `~텐데 … -을까?` 외적 품평 자문)
- 가구 수('N 집'), 비어림 다자리 한글 수사, '일은 둘이었다'
- 인물 규정 코퓰러('~사람이었다'), 현재형 경구('~게 된다.'), '아무도 장담', '~할 수는 없었다', '세우다', 작업 개시 틀
을 함께 점검한다.

사용법:
  python -I 작업실/안티그래비티_46루프/loop8_style_and_body_check.py <원고.txt ...>
      [--ref 기성작가] [--motif 머리,무릎,어깨] [--body-table] [--dump-hits] [--out 결과.txt]
"""
from __future__ import annotations

import argparse
import math
import re
import statistics
import sys
sys.dont_write_bytecode = True
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
POST_DIR = HERE
if str(POST_DIR) not in sys.path:
    sys.path.insert(0, str(POST_DIR))

from ai_style_census import Doc, jong, person_of  # noqa: E402

PART = (
    r'(?:에서부터|에서도|에서는|에서만|에서|에게서|에게는|에게도|에게|'
    r'으로는|으로도|으로만|으로|에는|에도|에만|이나|부터|까지|조차|마저|마다|'
    r'처럼|같이|보다|하고|이|가|을|를|은|는|도|만|에|의|로|과|와)'
)
PART_COP = (
    r'(?:에서부터|에서도|에서는|에서만|에서|에게서|에게는|에게도|에게|'
    r'으로는|으로도|으로만|으로|에는|에도|에만|이나|부터|까지|조차|마저|마다|'
    r'처럼|같이|보다|하고|이었다|였다|이고|이든|이라|이|가|을|를|은|는|도|만|에|의|로|과|와)'
)
B = r'(?<![가-힣])'
E = r'(?![가-힣])'


def rx(p: str) -> re.Pattern:
    return re.compile(p)


# ------------------------------------------------------------------ 루프 6 정규식

TIME_TAIL = (
    r'(?:시(?:\s?(?:반|정각|\d{1,2}\s?분))?|분(?:\s?(?:전|후|뒤))?|'
    r'낮|밤|새벽(?:\s?녘)?|아침|점심|저녁|한낮|한밤중|해\s?질\s?녘|동틀\s?녘|'
    r'자정(?:\s?가까이)?|정오|봄|여름|가을|겨울|무렵|즈음|그날|이튿날|다음\s?날|'
    r'월요일|화요일|수요일|목요일|금요일|토요일|일요일|'
    r'(?:\d{1,4}\s?년(?:\s?(?:시월|구월|팔월|칠월|유월|오월|사월|삼월|이월|일월|\d{1,2}월))?(?:\s?의\s?[가-힣]{1,6})?)|'
    r'(?:일|이|삼|사|오|유|육|칠|팔|구|시|십)+월(?:\s?(?:첫|둘째|셋째|넷째|마지막)?\s?주)?|'
    r'(?:이틀|사흘|나흘|닷새|엿새|이레|열흘)\s?(?:째|뒤|후|전|만)|'
    r'하고\s*나서|겨울비|첫눈|장마|폭풍)'
)

CLEFT_TIME_RE = rx(
    r'(?:것은|건)\s+[^.?!]{0,65}?' + TIME_TAIL + r'(?:\s?(?:쯤|께|쯤에|무렵|가까이|전|후|뒤|만|도))?\s*(?:이었다|였다)[.”’]?$'
)
CLEFT_ALL_RE = rx(r'([가-힣]+)\s+(?:것은|건)\s+[^.?!]{1,65}?(?:이었다|였다)[.”’]?$')


def is_adnominal_cleft(s: str) -> re.Match | None:
    m = CLEFT_ALL_RE.search(s)
    if not m:
        return None
    pre = m.group(1)
    if pre in ('앞의', '뒤의', '그', '이', '저', '다른', '같은', '남의', '옛', '새', '그런', '이런', '저런'):
        return None
    if pre.endswith('던') or jong(pre[-1]) in (4, 8):
        return m
    return None


L6_LEX = {
    'cleft_time': CLEFT_TIME_RE,
    'sent_end_aratda': rx(r'알았다[.”’]?$'),
    'got_aratda': rx(
        r'(?:것을|줄을|까닭을|이유를|뜻을|내력을|모양을|사실을|말을|얼굴을|정도만)'
        r'(?:[^.?!]{0,22}?)\s*알았(?:다|고|으며|지만|는데|으니)[.”’]?'
    ),
    'geujeya_aratda': rx(r'그제야\s+[^.?!]{0,40}?알았'),
    'sent_end_gieokhaetda': rx(r'기억했다[.”’]?$'),
    'orae_boatda': rx(
        r'오래\s+(?:[가-힣]{1,8}\s+){0,2}'
        r'(?:보았다|봤다|바라보았|바라봤|쳐다보았|쳐다봤|지켜보았|지켜봤|내려다보았|내려다봤|올려다보았|올려다봤|건너다보았|건너다봤|들여다보았|들여다봤)'
    ),
    'orae_saenggak': rx(r'오래\s+(?:[가-힣]{1,8}\s+){0,3}생각했'),
    'orae_hancham_gaze_think': rx(
        r'(?:오래|한참)\s+(?:[가-힣]{1,8}\s+){0,2}'
        r'(?:보았다|봤다|보다가|바라보았|바라봤|바라보다가|쳐다보았|쳐다봤|지켜보았|지켜봤|'
        r'내려다보|올려다보|건너다보|들여다보|앉아\s?있었|서\s?있었|생각했)'
    ),
    'daneun_geosida': rx(r'(?:다는|라는|냐는|자는)\s+(?:것이다|것이었다)[.”’]?$'),
    'heori_suk_gup': rx(r'허리를?\s*(?:반쯤\s*)?(?:굽히|굽혀|굽혔|숙이|숙여|숙였)'),
    # 기각 대조용
    'pron_geunyeo': rx(B + r'그녀' + PART + r'?' + E),
    'pron_geu_subj': rx(B + r'그(?:가|는|도|만|조차)' + E),
}

L6_INIT = {
    'sent_init_daman': rx(r'^다만(?:\s|,|$)'),
    'sent_init_geuraedo': rx(r'^그래도(?:\s|,|$)'),
    # 기각 대조용
    'sent_init_geuraeseo': rx(r'^그래서(?:\s|,|$)'),
    'sent_init_geureonikka': rx(r'^그러니까(?:\s|,|$)'),
    'sent_init_geureona': rx(r'^그러나(?:\s|,|$)'),
    'sent_init_deoguna': rx(r'^더구나(?:\s|,|$)'),
}

L6_ZERO = {
    'geosu': rx(B + r'거수' + PART_COP + r'?' + E),
    'heori_jeop': rx(r'허리를?\s*(?:반으로\s*)?접(?:고|어|었|은|는|으며)'),
    'jari_neoh': rx(r'자리(?:에|로)?\s*넣(?:는|었|어|고)'),
    'deulgo_danida_time': rx(
        r'(?:년|해|세월|시간|겨울|여름|밤|날|기억|이름|짐|세|달|살|것)'
        r'(?:가까이|동안|넘게|내내|을|를|이나|치고는)?\s*들고\s*(?:다니|다녔|다닌|다녀)'
    ),
    'neun_ireun_got': rx(r'(?:는|은)\s+일은\s+곧\s+[^.?!]{1,38}(?:는|은)\s+일'),
    'geotdo_machangaji': rx(r'것도\s+마찬가지(?:였다|다)'),
    'dareuge_mod': rx(r'다르게\s+(?:무거웠|가벼웠|들렸|보였|느껴졌|차가웠|뜨거웠)'),
    'i_modeun_geot': rx(r'이\s*모든\s*것' + PART + r'?' + E),
    'ppuninji_mollatda': rx(r'뿐인지\s*몰랐다'),
    'eodiedo_eop': rx(r'(?:그\s*)?어디에도\s+[^.?!]{0,18}없(?:었|다)'),
    'adj_pron_dup': rx(
        B + r'(?:그녀(?:는|가|도|만)\s+그녀(?:만|의|에게|를|가|도|조차|스스로)|'
        r'그(?:는|가|도|만)\s+그(?:만|의|에게|를|가|도|조차|스스로))' + E
    ),
}

# ------------------------------------------------------------------ 루프 7 정규식

L7_LEX = {
    'know_evasion': rx(
        r'(?:'
        r'모르는\s+사람(?:은|이)\s+[^.?!]{0,18}없었|'
        r'몰라볼\s+수가?\s+없었|'
        r'짐작할\s+수(?:는|도|가)?\s+있었|'
        r'알아차린\s+듯'
        r')'
    ),
    'handongan_gaze_silence': rx(
        r'한동안\s+(?:[가-힣]{1,8}\s+){0,2}'
        r'(?:보았다|봤다|보다가|바라보|내려다보|올려다보|들여다보|쳐다보|지켜보|말이\s*없|말없이|아무\s*말)'
    ),
    'orae_hancham_handongan': rx(
        r'(?:오래|한참|한동안)\s+(?:[가-힣]{1,8}\s+){0,2}'
        r'(?:보았다|봤다|보다가|바라보|쳐다보|지켜보|내려다보|올려다보|건너다보|들여다보|앉아\s?있었|서\s?있었|생각했|말이\s*없|말없이|아무\s*말)'
    ),
    'neg_gaze_avoid': rx(
        r'(?:쪽(?:은|을|도)|얼굴(?:은|을|도)|눈(?:은|을|도)|할아버지도|어머니도|엄마도)\s+'
        r'(?:다시는\s+|한\s+번도\s+)?(?:보지|쳐다보지|바라보지|맞추지|마주치지)\s+(?:않|못)'
    ),
    'expl_geos_ieotda': rx(r'(?:만든|된|한|산|준|온|간|둔|세운|남긴)\s+것이었다[.”’]?$'),
    'cheoreom_speech_tag': rx(
        r'(?:혼잣말|농담|남의\s*말|노래|독백)처럼(?:,\s*|\s+)(?:[^.?!]{0,40}?\s+)?(?:말했|중얼거렸|덧붙였|물었|했)'
    ),
    'binary_wonder': rx(
        r'(?:'
        r'것일까,\s*아니면\s+[^?]+\?|'
        r'[가-힣]+일까,\s*[^?]+일까\?|'
        r'인지\s+[가-힣\s]{2,18}인지\s+[가-힣]+(?:은|는)\s+묻지\s+않았다'
        r')'
    ),
    'postposed_frag': rx(r'(?:속에서|위에서|앞에서|뒤에서|밑에서|사람처럼|에서처럼|것까지|것이든)\.$'),
    # 기각 대조용
    'handongan_all': rx(B + r'한동안' + E),
    'machangaji_all': rx(r'마찬가지(?:였다|다)[.”’]?$'),
}

L7_INIT = {
    'sent_init_gedaga': rx(r'^게다가(?:\s|,|$)'),
    'sent_init_geureoda': rx(r'^그러다(?:가)?(?:\s|,|$)'),
    # 기각 대조용
    'sent_init_mullon': rx(r'^물론(?:\s|,|$)'),
    'sent_init_geureoni': rx(r'^그러니(?:\s|,|$)'),
}

L7_ZERO = {
    'neg_gaze_avoid': L7_LEX['neg_gaze_avoid'],
    'binary_wonder': L7_LEX['binary_wonder'],
    'metric_drop_colloc': rx(
        r'(?:'
        r'(?:돌|바위|물건|상)(?:로|으로)\s+모여들|'
        r'돌에\s+(?:엎어졌|바투\s+대어|대고\s+말했)|'
        r'(?:에|로)\s+바투\s+대어|'
        r'손을\s+무릎으로\s+내렸|'
        r'(?:에게|앞에)\s+손을\s+벌렸|'
        r'제자리에\s+(?:있었다|있었으며|있었고)'
        r')'
    ),
    'tense_agr_error': rx(
        r'(?:'
        r'(?:잡혀도|걸려도|들켜도)\s+[^.?!]{0,30}?일이\s+되었다|'
        r'그\s+밤에도\s+[^.?!]{0,18}?혼자였다|'
        r'(?:말이|소문이|댓글이|글이|생각이)\s+[^.?!]{0,35}?저희끼리|'
        r'빗장은\s+[^.?!]{0,40}?쇠막대였고\s+[^.?!]{0,20}?일이\s+되었는데|'
        r'사람으로서\s+말하건대|'
        r'라는\s+데에는\s+[^.?!]{0,20}?토를\s+달지'
        r')'
    ),
}

# ------------------------------------------------------------------ 루프 8 신규 정규식

WH_WORDS_RE = rx(r'(?:무엇|무슨|어떻게|얼마나|어떤|어느|누가|누구|어디)')

L8_LEX = {
    # 서술 의문문 어미 편중
    'q_eulkka': rx(
        r'(?<!는\s)(?<!던\s)(?<!인\s)(?<!은\s)(?<!ㄴ\s)'
        r'(?:것일까|말일까|탓일까|때문일까|셈일까|터일까|일일까|줄까|소릴까|을까|ㄹ까|[할될볼갈올줄낼실쓸칠둘살날걸일말울풀물열돌알]까)'
        r'\?[”’\'\s]*$'
    ),
    'q_wh_eulkka': rx(
        r'(?:무엇|무슨|어떻게|얼마나|어떤|어느|누가|누구|어디)[^?]{1,65}?'
        r'(?:것일까|말일까|을까|ㄹ까|[할될볼갈올줄낼실쓸칠둘살날걸일말울풀물열돌알]까)'
        r'\?[”’\'\s]*$'
    ),
    # 가구 수·수사·인물 코퓰러·경구·세우다·가능 부정
    'household_jip': rx(
        r'(?<![가-힣])(?:두|세|네|다섯|여섯|일곱|여덟|아홉|열[가-힣]*|스무|스물[가-힣]*|서른[가-힣]*|마흔[가-힣]*|쉰[가-힣]*|'
        r'예순[가-힣]*|일흔[가-힣]*|여든[가-힣]*|아흔[가-힣]*|(?:일|이|삼|사|오|육|칠|팔|구)?(?:십|백|천)[가-힣]*)'
        r'\s*집(?:이|은|을|에|에서|의|도|이나|씩|마다|이었다|였다)'
    ),
    'complex_hangul_num': rx(
        r'(?<![가-힣])(?:일|이|삼|사|오|육|칠|팔|구)?(?:백|천)\s*(?:일|이|삼|사|오|육|칠|팔|구|십)+'
        r'\s*(?:년|쪽|권|집|명|번|살|세|칸|줄|질|장|호|개)?'
    ),
    'saram_copula': rx(r'[가-힣]+\s+사람(?:이었다|이었고|이었으나|이었지만|이라|이므로)(?![가-힣])'),
    'narr_ge_doenda': rx(r'게\s*된다[.”’]?$'),
    'seuda_full': rx(B + r'(?:세우|세웠|세운|세워|세울)[가-힣]*'),
    'hal_suneun_eop': rx(r'(?:할|줄|볼|될|갈|올|칠|낼|둘|웃을|말할|물을)\s+수는\s+없었다[.”’]?$'),
    # 기각 대조용
    'mothago_isseotda': rx(r'지\s+못하고\s+있었다[.”’]?$'),
    'age_title_subj': rx(r'(?:살|세)\s+[가-힣]{1,6}(?:이|가|은|는|의)'),
}

LITERAL_GAP_RETAIL = rx(r'(?:우유|거스름돈|매대|계산대|가게|시장|구두|고추|어묵|국밥|택시|기름값|물건)')

L8_ZERO = {
    'metaphor_gap': rx(
        r'(?:'
        r'(?<![가-힣])값(?:을|은|이|도|이었다|이다)\s*(?:[가-힣]+\s+){0,2}치(?:르|렀|른|를|르고|러야)|'
        r'(?:받은|되는|하는|한|할|삼키게\s*되는|치른|치를)\s+값(?:을|은|이|도|이었다|이다)'
        r')'
    ),
    'neun_deseo_work': rx(r'는\s+데(?:서|는)\s+(?:일이\s+시작|끝나야|이틀이|십\s*분이|두\s*시간이|자판\s*한\s*번)'),
    'ireun_num': rx(r'(?:일은|문제는|까닭은|이유는|길은)\s+(?:둘|셋|넷)(?:이었다|였다)'),
    'saram_ieotgo_geos': rx(
        r'사람이었고,\s*[^.?!]+?(?:것이었다|셈이었다|터였다|일이었다)[.”’]?$|'
        r'사람다운\s+[가-힣]+(?:이었다|였다)[.”’]?$'
    ),
    'amudo_jangdam': rx(r'아무도\s+(?:장담|단정)'),
    'tende_eulkka_q': rx(r'텐데,?\s+[^?]{10,80}?[가-힣]+(?:을까|ㄹ까|[할될볼갈올줄낼실쓸칠둘살날걸일말]까)\?$'),
}


def is_pure_narr_q(s: str) -> bool:
    sc = s.strip()
    if not sc.endswith('?'):
        return False
    if re.search(r'(?:어요|아요|해요|세요|지요|죠|니까|소|오|옵니까|ㅂ시다|니|냐|담|람|어|아|야|데|게|래|자)\?\s*$', sc):
        return False
    if re.search(r'\b(?:너|네가|니가|당신|아저씨|아줌마|언니|오빠|선배|형|엄마|아빠)\b', sc):
        return False
    return True


def narr_q_subtype(s: str) -> str:
    sc = re.sub(r'[?…”’\'\s]+$', '', s.strip())
    if re.search(r'(?:는\s*걸까|인\s*걸까|던\s*걸까|은\s*걸까|ㄴ\s*걸까|거였을까|것이었을까)$', sc):
        return 'F1_구어명사화(-는걸까)'
    if re.search(r'(?:것일까|말일까|탓일까|때문일까|셈일까|터일까|일일까|줄까|소릴까)$', sc):
        return 'F2_문어명사화(-것일까/말일까)'
    if re.search(r'(?:을까|ㄹ까|[할될볼갈올줄낼실쓸칠둘살날걸일말울풀물열돌알]까)$', sc):
        return 'F3_용언직결(-을까/ㄹ까)'
    if re.search(r'(?:던가|더란\s*말인가|단\s*말인가|란\s*말인가)$', sc):
        return 'F4_회상탄식(-던가/말인가)'
    if re.search(r'(?:는가|은가|ㄴ가|인가|겠는가|아닌가|않는가|련가|[한된난간온산본]가)$', sc):
        return 'F5_문어판정(-는가/인가)'
    if re.search(r'(?:건가|거지|셈인가|터인가|일인가|소린가|말인가)$', sc):
        return 'F6_구어자문(-건가/거지)'
    if re.search(r'(?:는지|은지|ㄴ지|던지|었는지|았는지|였는지|할지|될지|인지|지)$', sc):
        return 'F7_미결종결(-는지/지)'
    if re.search(r'(?:나)$', sc):
        return 'F8_독백(-나)'
    return 'F9_체언부사파편'


# ------------------------------------------------------------------ 신체어 62종 + 오탐 보정

BODY_WORDS = [
    '눈빛', '눈길', '눈가', '눈썹', '눈동자', '눈꺼풀', '눈초리', '눈치', '눈',
    '얼굴', '표정', '낯빛', '입술', '입가', '입꼬리', '입', '턱', '코끝', '코',
    '귓바퀴', '귀', '목덜미', '목구멍', '목', '어깨', '허리', '등허리', '등',
    '가슴', '배', '머리', '고개', '뒤통수', '이마', '뺨', '볼', '무릎', '다리',
    '발끝', '발목', '발가락', '발', '팔꿈치', '팔뚝', '팔목', '양팔', '팔',
    '손끝', '손가락', '손바닥', '손등', '손목', '손마디', '손아귀', '엄지', '주먹', '손',
    '몸', '살갗', '피부', '혀', '이빨',
]

BODY_FALSE_POS = {
    '등': rx(r'(?:그|이|저|무슨|어떤|물건|이름|서류)\s+등(?:이|에|을|의|은)|(?:켜\s*둔|어항[^.?!]{0,8}|불\s*켠)\s*등(?:이|에|을|의|은|처럼|불)?'),
    '배': rx(r'(?:제?\d+\s?배|배말호|두\s?배|세\s?배|네\s?배|열\s?배|몇\s?배|백\s?배|첫\s?배|어선|고기잡이\s?배|배\s?공장|배가\s?떠|배를\s?타|(?:그|이|저)\s?배(?:에|를|가|의|에서))'),
    '발': rx(r'(?:발을?\s?걷|대나무\s?발|창문\s?발)'),
    '눈': rx(r'(?:첫눈|눈이\s?(?:내리|내렸|오|쌓이|녹)|눈에\s?(?:띄|들어오|익|밟히|보이|선하))'),
    '볼': rx(r'(?:볼\s?(?:일|수|때|것|줄|만한))'),
    '다리': rx(r'(?:강\s?다리|징검다리|돌다리|철교|육교|외나무다리)'),
    '혀': rx(r'(?:구두\s?혀)'),
    '팔': rx(r'(?:팔\s*(?:년|개월|일|시|분|원|만\s?도|수|것|때|거|게|지|십|백|천|억)|[을를]\s*팔\s*(?:만|수|것|때|거|게|지))'),
    '입': rx(r'[을를]\s*입은'),
    '목': rx(r'화투\s*(?:한\s*)?목'),
    '귀': rx(r'(?:지붕돌|비석|상자|봉투|책|종이)[^.?!]{0,8}귀'),
    '머리': rx(r'(?:대나무|사진|침대|메모|첫\s*장)\s*머리|머리에\s*1=|첫머리|끝머리|말머리|글머리'),
}


def make_body_pat(word: str) -> re.Pattern:
    return re.compile(B + re.escape(word) + r'(?:' + PART_COP + r')?' + E)


BODY_PATS = {w: make_body_pat(w) for w in BODY_WORDS}

BODY_DEFECT_PATS = {
    'body_siseon_sub': rx(
        r'(?:'
        r'눈(?:들이|이)?\s+[^.?!]{0,55}?(?:옮겨\s*갔|옮겨\s*가|모였|바빴|머물렀|돌아갔|오갔)|'
        r'흘겨보는\s+눈\b'
        r')'
    ),
    'body_proxy_subj': rx(
        r'(?:'
        r'(?:눈|눈들|눈빛|얼굴|입|입술|턱|목|어깨|허리|등|가슴|손|손목|손끝|손가락|손바닥|엄지|주먹|발|발목|무릎|팔)'
        r'(?:들이|들|이|가|은|는)\s+(?:[가-힣]{1,8}\s+){0,4}'
        r'(?:기다리|기다렸|기다릴|물었|묻는지|대답했|알았|판단했|결정했|바빴|망설였|골랐|보내는\s*일은|내려질\s*것|저절로\s*움직였)|'
        r'(?:일|것)(?:은|을|이)\s+(?:[가-힣]{1,6}\s+){0,3}(?:손|엄지|손끝|손가락|손목|눈)(?:이|가)\s+했다'
        r')'
    ),
    'body_know_obj': rx(
        r'(?:'
        r'(?:그런|그|아이의|손자의|남자의|여자의)?\s*(?:얼굴|표정|눈|눈빛|입술|손끝|몸짓)(?:을|를)\s*(?:[가-힣]{1,6}\s+){0,2}(?:알았다|읽었다|그렇게\s*읽었)|'
        r'(?:눈|눈빛|표정)이\s+무엇을\s+(?:묻는지|말하는지)\s*(?:[가-힣]{1,6}\s+){0,2}알았'
        r')'
    ),
    'body_circumlocution': rx(
        r'(?:'
        r'(?:양\s*)?눈썹\s*사이|'
        r'허리를?\s*(?:반으로\s*)?접(?:고|어|었|은|는|으며)|'
        r'(?:팔|팔목|팔뚝|양팔)\s?(?:끝|마디|끄트머리)|'
        r'손가락\s*마디\s*사이|'
        r'(?<![가-힣])거수' + PART_COP + r'?' + E +
        r')'
    ),
}

SURNAMES = set(
    '김이박최정강조윤장임한오서신권황안송전홍유고문양손배백허남심노하곽성차주우구신민류나진지엄채원천방공현함변염여추도소석선설마길주연위표명기반왕금옥육인맹제모탁국어은편용'
)

NON_PERSON_3SYL = {
    '방바닥', '길바닥', '손바닥', '발바닥', '물바닥', '강바닥', '마룻바닥', '신발바닥',
    '첫머리', '끝머리', '말머리', '글머리', '코끝머리', '끄트머리', '길모퉁이', '골목길',
    '안쪽에서', '바깥쪽', '위쪽에서', '아래쪽', '맞은편', '건너편', '이쪽에서', '저쪽에서',
    '백마디', '한마디', '두마디', '세마디', '나뭇가지', '손가락', '발가락', '어깨너머',
    '아랫길', '윗마을', '아랫마을', '앞마당', '뒷마당', '마당끝', '문지방', '창문틀',
    '손가방', '조사실', '한이름', '제정신', '기다리', '한순간', '이전에', '채마부', '제자리',
    '반닫이', '무명천', '서리태', '보리차', '동태전', '순절비', '지붕돌', '받침돌',
    '어촌계', '관리소', '경비실', '놀이터', '주차장', '현관문', '고무줄', '쇠막대',
    '아부지가', '종친회', '수단지', '교정쇄', '외장하드', '사랑채', '문간방', '농약사',
}


def full_name_once_hits(d: Doc) -> list[tuple[int, str, str]]:
    """3음절 '성+이름'이 문서 전체에서 1회만 등장하고 그 뒤 2음절 '이름'이 5회 이상 호명되는 경우."""
    text = d.full
    cands = re.findall(r'(?<![가-힣])([가-힣]{3})(?:은|는|이|가|을|를|의|와|과|에게|한테|도)(?![가-힣])', text)
    cnt3 = Counter(cands)
    hits = []
    for fn, c in cnt3.items():
        if c != 1 or fn[0] not in SURNAMES or fn in NON_PERSON_3SYL:
            continue
        given = fn[1:]
        gc = len(re.findall(r'(?<![가-힣])' + re.escape(given) + PART + r'(?![가-힣])', text))
        if gc >= 5:
            for pi, p in enumerate(d.P, 1):
                if re.search(r'(?<![가-힣])' + re.escape(fn) + PART_COP + r'?(?![가-힣])', p['text']):
                    hits.append((pi, f'{fn}({given}:{gc}회)', p['text'][:80]))
                    break
    return hits


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    return xs[f] if f == c else xs[f] + (xs[c] - xs[f]) * (k - f)


def summarize(vals: list[float]) -> dict:
    return {
        'n': len(vals),
        'min': round(min(vals), 3),
        'p10': round(pct(vals, 0.1), 3),
        'med': round(pct(vals, 0.5), 3),
        'p90': round(pct(vals, 0.9), 3),
        'max': round(max(vals), 3),
        'mean': round(statistics.mean(vals), 3),
        'df': sum(1 for v in vals if v > 0),
    }


def measure_doc(d: Doc) -> tuple[dict, dict, dict, dict]:
    nc = max(1, d.narr_chars)
    fc = max(1, d.full_chars)
    ns_list = d.narr_sents
    nn = max(1, len(ns_list))
    p10k_n = lambda c: round(10000 * c / nc, 3)
    p10k_f = lambda c: round(10000 * c / fc, 3)

    M: dict[str, float | int] = {}
    H: dict[str, list[tuple[int, str, str]]] = {}

    M['person'] = person_of(d)
    M['narr_chars'] = d.narr_chars
    M['full_chars'] = d.full_chars
    M['n_paras'] = len(d.P)
    M['n_narr_sents'] = len(ns_list)

    narr_ps: list[tuple[int, str]] = []
    all_ps: list[tuple[int, str]] = []
    for pi, p in enumerate(d.P, 1):
        for k, s in p['all']:
            all_ps.append((pi, s))
            if k == 'n':
                narr_ps.append((pi, s))

    for k, pat in L6_LEX.items():
        hits = []
        for pi, s in narr_ps:
            for m in pat.finditer(s):
                hits.append((pi, m.group(0), s))
        H[k] = hits
        M[k + '_10k'] = p10k_n(len(hits))

    for k, pat in L7_LEX.items():
        hits = []
        for pi, s in narr_ps:
            if k == 'expl_geos_ieotda' and ('것은 ' in s or '건 ' in s):
                continue
            for m in pat.finditer(s):
                hits.append((pi, m.group(0), s))
        H[k] = hits
        M[k + '_10k'] = p10k_n(len(hits))

    # 루프 8 정량 지표
    L8_ALL_SCOPE = {'household_jip', 'complex_hangul_num', 'seuda_full'}
    for k, pat in L8_LEX.items():
        src = all_ps if k in L8_ALL_SCOPE else narr_ps
        p10k_fn = p10k_f if k in L8_ALL_SCOPE else p10k_n
        hits = []
        for pi, s in src:
            if k == 'household_jip' and re.search(r'네\s*집', s):
                continue
            for m in pat.finditer(s):
                hits.append((pi, m.group(0), s))
        H[k] = hits
        M[k + '_10k'] = p10k_fn(len(hits))

    # 서술 의문문 어미 유형 집계 (루프 8)
    q_subtypes: Counter = Counter()
    pure_qs = []
    for _, s in narr_ps:
        if is_pure_narr_q(s):
            st_name = narr_q_subtype(s)
            q_subtypes[st_name] += 1
            pure_qs.append((s, st_name))
    decl_q = Counter()
    for _, s in narr_ps:
        sc = s.strip()
        if sc.endswith('.'):
            if re.search(r'(?:을까|ㄹ까|[할될볼갈올줄낼실쓸칠둘살날걸일말]까)\.$', sc):
                decl_q['마침표_-을까/ㄹ까.'] += 1
            elif re.search(r'(?:던가|는가|은가|ㄴ가|인가)\.$', sc):
                decl_q['마침표_-던가/는가.'] += 1
            elif re.search(r'(?:거지|는지|던지)\.$', sc):
                decl_q['마침표_-거지/는지.'] += 1
    q_summary = {
        'total_pure_q': len(pure_qs),
        'subtypes': dict(q_subtypes),
        'decl_q': dict(decl_q),
        'eulkka_share_pct': round(100 * len(H['q_eulkka']) / max(1, len(pure_qs)), 1),
    }

    # para_end_q (서술 전용 문단 끝 의문문)
    np_cnt = 0
    peq_hits = []
    for pi, p in enumerate(d.P, 1):
        ns_p = [s.strip() for kind, s in p['all'] if kind == 'n']
        ds_p = [s.strip() for kind, s in p['all'] if kind == 'd']
        if ns_p and not ds_p:
            np_cnt += 1
            if ns_p[-1].endswith('?'):
                peq_hits.append((pi, '?', ns_p[-1]))
    H['para_end_q'] = peq_hits
    M['para_end_q_pct_np'] = round(100 * len(peq_hits) / max(1, np_cnt), 3)

    # cleft_all
    ca_hits = []
    for pi, s in narr_ps:
        m = is_adnominal_cleft(s)
        if m:
            ca_hits.append((pi, m.group(0), s))
    H['cleft_all'] = ca_hits
    M['cleft_all_10k'] = p10k_n(len(ca_hits))

    # 그녀 1문장 2회 이상 중복
    dup_g = []
    for pi, s in narr_ps:
        ms = L6_LEX['pron_geunyeo'].findall(s)
        if len(ms) >= 2:
            dup_g.append((pi, f'그녀x{len(ms)}', s))
    H['geunyeo_dup_sent'] = dup_g
    M['geunyeo_dup_sent_10k'] = p10k_n(len(dup_g))

    for k, pat in list(L6_INIT.items()) + list(L7_INIT.items()):
        hits = []
        for pi, s in narr_ps:
            clean = s.lstrip('“‘"\' ')
            m = pat.match(clean)
            if m:
                hits.append((pi, m.group(0).strip(), s))
        H[k] = hits
        M[k + '_100s'] = round(100 * len(hits) / nn, 3)

    for k, pat in L6_ZERO.items():
        src = all_ps if k in ('geosu', 'jari_neoh', 'deulgo_danida_time', 'i_modeun_geot') else narr_ps
        hits = []
        for pi, s in src:
            for m in pat.finditer(s):
                hits.append((pi, m.group(0), s))
        H[k] = hits
        M[k + '_cnt'] = len(hits)

    for k, pat in L7_ZERO.items():
        hits = []
        for pi, s in narr_ps:
            for m in pat.finditer(s):
                hits.append((pi, m.group(0), s))
        H['l7z_' + k] = hits
        M['l7z_' + k + '_cnt'] = len(hits)

    for k, pat in L8_ZERO.items():
        src = all_ps if k == 'metaphor_gap' else narr_ps
        hits = []
        for pi, s in src:
            if k == 'metaphor_gap' and LITERAL_GAP_RETAIL.search(s):
                continue
            for m in pat.finditer(s):
                hits.append((pi, m.group(0), s))
        H['l8z_' + k] = hits
        M['l8z_' + k + '_cnt'] = len(hits)

    fn_hits = full_name_once_hits(d)
    H['full_name_once'] = fn_hits
    M['full_name_once_cnt'] = len(fn_hits)

    for k, pat in BODY_DEFECT_PATS.items():
        src = all_ps if k == 'body_circumlocution' else narr_ps
        hits = []
        for pi, s in src:
            for m in pat.finditer(s):
                hits.append((pi, m.group(0), s))
        H[k] = hits
        M[k + '_cnt'] = len(hits)
        M[k + '_10k'] = p10k_f(len(hits))

    body_counts: dict[str, int] = {}
    body_hits: dict[str, list[tuple[int, str, str]]] = {}
    for w, pat in BODY_PATS.items():
        fp_pat = BODY_FALSE_POS.get(w)
        whits = []
        for pi, s in all_ps:
            for m in pat.finditer(s):
                ctx = s[max(0, m.start() - 10):min(len(s), m.end() + 10)]
                if fp_pat and fp_pat.search(ctx):
                    continue
                whits.append((pi, m.group(0), s))
        body_counts[w] = len(whits)
        body_hits[w] = whits
        M[f'body_{w}_10k'] = p10k_f(len(whits))
        M[f'body_{w}_cnt'] = len(whits)

    H['bare_son'] = body_hits['손']
    M['bare_son_10k'] = M['body_손_10k']
    M['bare_son_cnt'] = M['body_손_cnt']
    return M, H, body_counts, q_summary


def build_reference(ref_dir: Path) -> dict:
    works = sorted(ref_dir.rglob('*.md'))
    rows = []
    for w in works:
        d = Doc(w)
        M, _, _, _ = measure_doc(d)
        rows.append({'work': f'{w.parent.name}/{w.stem}', 'person': M['person'], 'M': M})
    keys = sorted({k for r in rows for k in r['M'] if isinstance(r['M'][k], (int, float))})
    stats = {}
    for k in keys:
        for grp, sel in (('all', rows), ('1p', [r for r in rows if r['person'] == 1]), ('3p', [r for r in rows if r['person'] == 3])):
            vals = [float(r['M'][k]) for r in sel if k in r['M']]
            if vals:
                stats.setdefault(k, {})[grp] = summarize(vals)
    return {'n_works': len(rows), 'person_split': {'1p': sum(r['person'] == 1 for r in rows), '3p': sum(r['person'] == 3 for r in rows)}, 'works': rows, 'stats': stats}


def fmt_stat(s: dict) -> str:
    return f"df={s['df']}/{s['n']} mean={s['mean']:.2f} P10~P90={s['p10']:.2f}~{s['p90']:.2f} [min~max {s['min']:.2f}~{s['max']:.2f}]"


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description='루프 8 계량 문체·신체어·의문문 유형 자체 점검')
    ap.add_argument('files', nargs='*', help='점검할 원고 파일(.txt/.md)')
    ap.add_argument('--ref', default=str(ROOT / '기성작가'), help='기성작가 38편 폴더 경로')
    ap.add_argument('--motif', default='', help='소재/소품 신체어 예외 목록(쉼표 구분, 예: 머리,무릎,어깨)')
    ap.add_argument('--body-table', action='store_true', help='신체어 62종 전체 분포표 출력')
    ap.add_argument('--dump-hits', action='store_true', help='모든 적중 문단·문장을 출력')
    ap.add_argument('--out', default='', help='결과 저장 파일 경로')
    args = ap.parse_args()

    motifs = {m.strip() for m in args.motif.split(',') if m.strip()}
    ref = build_reference(Path(args.ref))
    st = ref['stats']

    lines: list[str] = []
    lines.append(f"# 루프 8 계량 문체·신체어·의문문 유형 점검 결과 (기준: 기성작가 {ref['n_works']}편, 1인칭 {ref['person_split']['1p']} / 3인칭 {ref['person_split']['3p']})")
    if motifs:
        lines.append(f"- 소재 신체어 예외(--motif): {', '.join(sorted(motifs))}")
    lines.append('')

    l6_metrics = [
        ('cleft_time_10k', '시간 분열문 (~것은 … 시각/때였다)', 'excess'),
        ('cleft_all_10k', '[기각 대조] 분열문 전체 (관형형+것은 … 이었다)', 'control'),
        ('sent_end_aratda_10k', '문말 "알았다."', 'excess'),
        ('got_aratda_10k', '명사절+알았다 (것을/줄을/말을/얼굴을 알았다)', 'excess'),
        ('geujeya_aratda_10k', '그제야 … 알았-', 'zero_excess'),
        ('sent_end_gieokhaetda_10k', '문말 "기억했다."', 'excess'),
        ('orae_boatda_10k', '오래 + 시선동사', 'excess'),
        ('orae_saenggak_10k', '오래 + 생각했-', 'zero_excess'),
        ('orae_hancham_gaze_think_10k', '오래/한참 + 시선·생각·자세 통합', 'excess'),
        ('sent_init_daman_100s', '문두 "다만"', 'excess'),
        ('sent_init_geuraedo_100s', '문두 "그래도"', 'excess'),
        ('daneun_geosida_10k', '~다는/라는 것이다/이었다.', 'excess'),
        ('heori_suk_gup_10k', '허리를 굽히-/숙이-', 'excess'),
        ('bare_son_10k', '단독 "손"(+조사·서술격, 복합명사 제외)', 'floor'),
        ('body_주먹_10k', '대체 풍선효과 의심: 주먹', 'excess'),
        ('body_엄지_10k', '부분 신체어: 엄지', 'excess'),
        ('body_눈썹_10k', '미간 우회 의심: 눈썹', 'excess'),
    ]

    l7_metrics = [
        ('know_evasion_10k', '[L7] 인지 우회·이중부정 (모르는 사람 없/몰라볼 수 없/짐작할 수 있었/알아차린 듯)', 'excess'),
        ('handongan_gaze_silence_10k', '[L7] 한동안 + 시선·침묵', 'excess'),
        ('orae_hancham_handongan_10k', '[L7] 오래/한참/한동안 + 시선·생각·침묵 통합', 'excess'),
        ('neg_gaze_avoid_10k', '[L7] 부정 시선 회피 (~쪽은/을·얼굴·눈 보지/맞추지 않|못)', 'zero_excess'),
        ('expl_geos_ieotda_10k', '[L7] 설명형 문말 (~만든/된/한/산/준/온/둔 것이었다.)', 'excess'),
        ('cheoreom_speech_tag_10k', '[L7] 혼잣말처럼/농담처럼 + 발화동사', 'excess'),
        ('binary_wonder_10k', '[L7] 양자택일 자문 틀 (~것일까, 아니면 ~것일까? / ~인지 ~인지 묻지 않았다)', 'zero_excess'),
        ('postposed_frag_10k', '[L7] 후치 수식·보조사 파편 (~속에서. / ~사람처럼. / ~것까지. / ~것이든.)', 'excess'),
        ('sent_init_gedaga_100s', '[L7] 서술 문두 "게다가"', 'excess'),
        ('sent_init_geureoda_100s', '[L7] 서술 문두 "그러다/그러다가"', 'excess'),
        ('handongan_all_10k', '[L7 기각 대조] "한동안" 전체 빈도', 'control'),
        ('machangaji_all_10k', '[L7 기각 대조] "마찬가지였다" 문말 전체', 'control'),
        ('sent_init_mullon_100s', '[L7 기각 대조] 서술 문두 "물론"', 'control'),
        ('sent_init_geureoni_100s', '[L7 기각 대조] 서술 문두 "그러니"', 'control'),
        ('para_end_q_pct_np', '[L7 기각 대조] 서술 전용 문단 끝 의문문 비율(%)', 'control'),
    ]

    l8_metrics = [
        ('q_eulkka_10k', '[L8] 서술 의문문 -을까/-ㄹ까/-것일까/-말일까? (구어 -는 걸까 제외)', 'excess'),
        ('q_wh_eulkka_10k', '[L8] 의문사(무엇/어떻게/얼마나/어떤…) + ~ -을까/-것일까?', 'excess'),
        ('household_jip_10k', '[L8] 가구 수 "N 집" (두~천 + 집, 지시사 제외)', 'excess'),
        ('complex_hangul_num_10k', '[L8] 비어림 3~4자리 복합 한글 수사 (이백삼십칠 년, 이천사백 쪽 등)', 'excess'),
        ('saram_copula_10k', '[L8] 인물 규정 코퓰러 (~ㄴ/는/던 사람이었다/이었고/이라)', 'excess'),
        ('narr_ge_doenda_10k', '[L8] 서술 문말 현재형 일반화 경구 (~게 된다.)', 'excess'),
        ('seuda_full_10k', '[L8] "세우다" 전체 출현 (논항 탈락·과밀 감시)', 'excess'),
        ('hal_suneun_eop_10k', '[L8] 서술 문말 "~할/줄/볼/물을 수는 없었다."', 'excess'),
        ('mothago_isseotda_10k', '[L8 기각 대조] 문말 "~지 못하고 있었다."', 'control'),
        ('age_title_subj_10k', '[L8 기각 대조] "N살/N세 + 직함·명사"', 'control'),
    ]

    l6_controls = [
        ('pron_geunyeo_10k', '[L6 기각 대조] 대명사 "그녀"', 'control'),
        ('geunyeo_dup_sent_10k', '[L6 기각 대조] 한 문장 "그녀" 2회+', 'control'),
        ('pron_geu_subj_10k', '[L6 기각 대조] 3인칭 주어 "그"', 'control'),
        ('sent_init_geuraeseo_100s', '[L6 기각 대조] 문두 "그래서"', 'control'),
        ('sent_init_geureonikka_100s', '[L6 기각 대조] 문두 "그러니까"', 'control'),
        ('sent_init_geureona_100s', '[L6 기각 대조] 문두 "그러나"', 'control'),
        ('sent_init_deoguna_100s', '[L6 기각 대조] 문두 "더구나"', 'control'),
    ]

    all_metrics = l6_metrics + l7_metrics + l8_metrics + l6_controls

    lines.append('## 1. 기성작가 38편 기준 분포')
    for k, label, _ in all_metrics:
        lines.append(f'- `{k}` ({label}): {fmt_stat(st[k]["all"])}')
    lines.append('')

    zero_keys = (
        [(k, k) for k in L6_ZERO]
        + [('l7z_' + k, k) for k in L7_ZERO]
        + [('l8z_' + k, 'L8:' + k) for k in L8_ZERO]
        + [(k, k) for k in BODY_DEFECT_PATS]
        + [('full_name_once', 'full_name_once')]
    )
    lines.append('### 1-2. 기성작가 38편 ZERO / 신체 결함 / 1회성 성명 실측')
    for mk, lbl in zero_keys:
        s = st[mk + '_cnt']['all']
        lines.append(f'- `{lbl}`: df={s["df"]}/{s["n"]} mean={s["mean"]:.2f} max={s["max"]:.0f}')
    lines.append('')

    if args.body_table:
        lines.append('### 1-3. 기성작가 38편 신체어 62종 전수 분포 (1만 자당, 전체 본문 기준)')
        for w in BODY_WORDS:
            s = st[f'body_{w}_10k']['all']
            lines.append(f'- `{w}`: {fmt_stat(s)}')
        lines.append('')

    for fp in args.files:
        p = Path(fp)
        if not p.is_absolute():
            p = ROOT / fp
        d = Doc(p)
        M, H, bcnt, q_sum = measure_doc(d)
        lines.append('=' * 72)
        lines.append(
            f'## 원고: {p.name} ({M["person"]}인칭, 서술 {M["narr_chars"]}자, '
            f'전체 {M["full_chars"]}자, 문단 {M["n_paras"]}, 서술문장 {M["n_narr_sents"]})'
        )
        lines.append('### [루프 6·7·8 계량 지표 판정]')
        for k, label, mode in all_metrics:
            val = float(M[k])
            s = st[k]['all']
            if k == 'bare_son_10k':
                raw_cnt = bcnt['손']
            elif k.startswith('body_'):
                raw_cnt = bcnt[k.split('_')[1]]
            else:
                hk = k.replace('_10k', '').replace('_100s', '').replace('_pct_np', '')
                raw_cnt = len(H.get(hk, []))
            verdict = '참고(기각)' if mode == 'control' else '안'
            if mode == 'excess':
                if val > s['max']:
                    verdict = '초과(MAX↑)'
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
            lines.append(f'- `{k}` ({label}): {raw_cnt}건 ({val:.2f}) | H P10~P90={s["p10"]:.2f}~{s["p90"]:.2f} max={s["max"]:.2f} -> **{verdict}**')

        lines.append('')
        lines.append('### [0건 지향 · 루프 7~8 ZERO · 신체어 4대 결함 · 1회성 성명]')
        for mk, lbl in zero_keys:
            cnt = int(M[mk + '_cnt'])
            hs = st[mk + '_cnt']['all']
            flag = 'PASS' if cnt <= hs['max'] and (hs['df'] > 0 or cnt == 0) else 'FIX'
            lines.append(f'- `{lbl}`: **{cnt}건** (H df={hs["df"]}/38 max={hs["max"]:.0f}) [{flag}]')
            for pi, tok, sent in H[mk][:15]:
                lines.append(f'    P{pi} [{tok}] {sent[:90]}')

        lines.append('')
        lines.append('### [루프 8 서술 의문문 어미·통사 유형 분포]')
        share_flag = '편중(50%↑)' if q_sum['total_pure_q'] >= 3 and q_sum['eulkka_share_pct'] > 50.0 else '분산'
        lines.append(f'- 순수 서술/자유간접 `?` 문장: **{q_sum["total_pure_q"]}문장**, `-을까/-것일까` 점유율 **{q_sum["eulkka_share_pct"]}%** [{share_flag}]')
        lines.append(f'- 어미 유형 분포: {q_sum["subtypes"]}')
        lines.append(f'- 마침표(`.`) 내적 자문: {q_sum["decl_q"]}')

        lines.append('')
        lines.append('### [신체어 출현 전체 요약 (0회 제외, --motif 구분)]')
        present = [(bcnt[w], w, float(M[f'body_{w}_10k'])) for w in BODY_WORDS if bcnt[w] > 0]
        for c, w, r in sorted(present, reverse=True):
            s = st[f'body_{w}_10k']['all']
            status = '안'
            if r > s['max'] or (s['p90'] > 0 and r > max(2.0, s['p90'] * 1.5)) or (s['p90'] == 0 and c >= 2):
                status = '소재예외(--motif)' if w in motifs else '과다점검'
            elif r < s['p10']:
                status = 'P10↓'
            lines.append(f'- `{w}`: {c}회 ({r:.2f}/10k) | H P10~P90={s["p10"]:.2f}~{s["p90"]:.2f} max={s["max"]:.2f} [{status}]')

        if args.dump_hits:
            lines.append('')
            lines.append('### [적중 문단 상세 덤프]')
            dump_keys = (
                list(L6_LEX.keys())
                + ['cleft_all']
                + list(L6_INIT.keys())
                + list(L7_LEX.keys())
                + ['para_end_q']
                + list(L7_INIT.keys())
                + ['l7z_' + k for k in L7_ZERO]
                + list(L8_LEX.keys())
                + ['l8z_' + k for k in L8_ZERO]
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
        op = Path(args.out)
        if not op.is_absolute():
            op = ROOT / args.out
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(out_txt + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
