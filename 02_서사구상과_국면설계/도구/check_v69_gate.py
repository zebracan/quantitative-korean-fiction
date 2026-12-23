# -*- coding: utf-8 -*-
"""check_v69_gate.py: 계량소설론(Gemini) v69 Gemini 전용 · 입력모드(SEED_OPEN/PLOT_GIVEN) · 122편 비선형 분량 스케일링 & Part 모드 지원 귀납 게이트 검증기.
Usage:
  python -X utf8 -I -B check_v69_gate.py <body.txt> [--seed 00_의도명세.json] [--part-mode] [--json]
  python -X utf8 -I -B check_v69_gate.py --verify-corpus <dir> [--json]
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib
import re
import statistics
import sys

sys.dont_write_bytecode = True

_GATE_DIR = pathlib.Path(__file__).resolve().parent
if str(_GATE_DIR) not in sys.path:
    sys.path.insert(0, str(_GATE_DIR))
try:
    from check_complexity_budget import resolve_genre_profile as _resolve_genre_profile
except Exception:
    _resolve_genre_profile = None

HERE = pathlib.Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import check_complexity_budget as cb  # noqa: E402

DOUBLE_Q_RE = re.compile(r'[“"][^”"]*[”"]')
SINGLE_Q_RE = re.compile(r'‘[^’]*’')
SENT_SPLIT_NAR = re.compile(r'(?<=[.?!…])\s+')
SENT_SPLIT_ANY = re.compile(r'(?<=[.?!…])(?:[”"\'’)\]]+)?(?:\s+|$)')

INST_TERMS = re.compile(
    r'(?:진단|처방전|퇴원|외래|안내문|진료|소송|재판|판결|고소|조사|신고|진술서|'
    r'계약서|정산|서류|통화\s*내역|분\s*단위|인쇄|연동|프로토콜|규정|절차|신용불량|'
    r'연대보증|회원카드|유언장|법정|상속|행정|관리사무소|관리실|위자료|접근\s*기록)'
)

TELL_PATTERNS = [
    re.compile(r'(?:^|\s)사실(?:은)?\s+[^.?!]{4,45}(?:이었다|였다)\.'),
    re.compile(r'라는\s+사실(?:은|을|이)\s+[^.?!]{2,35}(?:알았다|몰랐|확인한|깨달)'),
    re.compile(r'(?:그제야|비로소)\s+[^.?!]{2,35}(?:깨달았다|알아차렸다|떠올렸을\s*뿐)'),
    re.compile(r'(?:해야|했어야|였어야)\s+했다\.'),
    re.compile(r'것이었을\s*뿐이었다\.|뿐이었다\.'),
]

INNER_CUES = re.compile(
    r'(?:생각|느낌|느꼈|기분|마음|불안|두려|무섭|무서웠|서운|억울|짜증|분노|증오|화[가나]|부끄러|'
    r'망설|후회|안도|당혹|당황|경계|의심|궁금|기대했|기대감|기대가|기대하|바랐|바라던|바람이었|원했|싫었|좋았|좋을|괜찮|이상하|기막히|'
    r'모르겠|몰랐|알았|알고\s*있었|알 수 없|알 것 같|것 같았|것 같|지도 모르|을지도|ㄹ지도|을까|ㄹ까|걸까|건가|'
    r'싶었|싶었다|싶어|싶더니|고 싶|어야 했|을 텐데|었을 것|였을 것|리라|겠지|겠거니|기억|떠올|잊|'
    r'착각|오해|믿었|믿지|버거웠|부담|안타까|미안|고마|놀랐|놀라|깜짝|어색|외로|쓸쓸|허무|'
    r'초조|조급|답답|막막|서글|아팠|아프|괴로|참을 수|견딜 수|어쩌면|아마도|도대체|왜|왠지|'
    r'모양이었|듯했|가늠|엄두|'
    r'셈이었|편이\s*나았|턱이었|리가\s*없|수밖에\s*없|탓이었|노릇이었|뿐이었|줄\s*알았|줄은\s*몰랐|법이었|마련이었)'
)

GO_COMMA = re.compile(r'[았었였했갔왔났졌쳤섰됐켰렸겼혔]고,')
DE_COMMA = re.compile(r'(?:는데|ㄴ데|은데|던데|였는데|았는데|었는데),')
MYEO_COMMA = re.compile(r'(?:며|면서),')

PARA_ABORT_END_RE = re.compile(
    r'(?:그만두었다|'
    r'(?:따지지|묻지|생각하지|더는\s*생각하지|꺼내지|열지|세지|보지|읽지|캐묻지|추궁하지|따져\s*보지)\s*않기로\s*했다|'
    r'할\s*(?:계산|생각|질문|말|일|자리|노릇|처지)(?:은|는)\s*아니었다|'
    r'(?:순간이|생각이|마음이|기회가|타이밍이)\s*(?:그냥\s*|슬쩍\s*)?지나갔다|'
    r'알\s*(?:수|길이)\s*없었다|'
    r'지우지는\s*않았다|'
    r'소용(?:없는\s*일이었다|없었다)|'
    r'그뿐이었다|거기까지였다)\.$'
)

CALC_TIC_RE = re.compile(
    r'(?:세었|셌다|세어\s|세고\s|세는\s|세다\s|센\s|계산|나눗셈|반으로\s*나누|반씩\s*나누|따져\s*보|따지지\s*않)'
)

_B = r'(?<![가-힣])'
_E = r'(?![가-힣])'
STAGE_DIR_PATTERNS = {
    'color': re.compile(_B + r'(?:검은|검게|검고|까만|까맣|하얀|하얗|흰|희고|희게|노란|노랗|누런|파란|파랗|푸른|푸르|새파|빨간|빨갛|붉은|붉게|새빨|초록|녹색|연두|회색|잿빛|갈색|분홍|보라|주황|은색|은빛|금색|금빛|하늘색|남색|검정|하양|흑백|짙은 [가-힣]+색|[가-힣]{1,2}색(?:이|을|의|으로|과|은|도)?' + _E + r')'),
    'material': re.compile(_B + r'(?:플라스틱|알루미늄|아크릴|스테인리스|스텐|고무|철제|합판|스티로폼|우레탄|폴리에스터|폴리|라텍스|베니어)'),
    'spatial': re.compile(r'모서리|구석|귀퉁이|가장자리|안쪽|바깥|너머|앞쪽|뒤쪽|맞은편|한쪽|끝자락'),
    'loc_prep': re.compile(_B + r'(?:아래|밑|위|옆|뒤|앞)(?:에서|에다|에|으로|로|의|쪽)' + _E),
    'prop_action': re.compile(_B + r'(?:꺼냈|꺼내|꺼낸|내밀|내민|밀어 놓|밀어놓|밀었|내려놓|올려놓|집어 들|집어들|건넸|건네|들어 올|쥐여 주|움켜쥐)'),
}

SOMATIC_CALQUE_TIC_RE = re.compile(
    r'(?:목구멍|치밀어|치밀었|부아[가을]?|속이\s*(?:쓰렸|쓰리|뒤집히)|(?:아랫|윗)?입술[을만]?\s*(?:질끈\s*|꾹\s*)?(?:깨물|씹)|입술만\s*꾹\s*다물|'
    r'어금니를\s*(?:꽉\s*|세게\s*)?(?:깨물|악물)|(?:마른\s*)?침을\s*삼켰|주먹을\s*(?:꽉\s*|세게\s*)?(?:쥐었|움켜)|턱을\s*괴|'
    r'(?:날|신경|어깨|핏대)를\s*세웠|'
    r'시선이\s*꽂히|등\s*삐끗|는\s*무슨[,.\s]|식히지\s*못한\s*얼굴|틈이\s*(?:또\s*)?밀릴|'
    r'(?<![가-힣])셈속|의심이\s*갈\s*만큼|볕에\s*액정이\s*달아)'
)

DIGIT_YEAR_TIC_RE = re.compile(r'(?:일구|이천)[일이삼사오육칠팔구공영]{2}\s*년')

J3_SPEC_RE = re.compile(
    r'(?:도근점|고정해|임시경계점표지|위성중첩도|중첩도|가분할|편측\s*축대|구거\s*사면|'
    r'핀치\s*롤러|자기\s*헤드|가구\s*배정표|원격관제|열과부하|조속기|인터록|단락\s*아크|'
    r'마그네트\s*접점|인수인계서|기증대장|보상\s*대장|'
    r'\d+\s*(?:킬로와트|볼트|밀리미터|제곱미터|헤르츠|키로와트))'
)

DIAL_WRITTEN_TIC_RE = re.compile(
    r'(?:믿겼(?:다|어|네|지|군|습니다|어요)|'
    r'[가-힣]+(?:아|어|여)\s*보(?:고|더니)\s*나서야|'
    r'(?<![가-힣])(?:건넨|건네준|응시한|거둔|머금은)\s*(?:건|것|게)(?![가-힣])|'
    r'(?<![가-힣])어르신(?:이|께서)\s*(?:건넨|준|내준)|'
    r'[가-힣]+도\s+(?:아무도|누구도|하나도)\s+(?:안|못)\s|'
    r'(?:재판|사건|사고|수술|장례|파혼|이혼)[가-힣\s]{0,8}(?:끝난|지난|치른)\s*뒤로\s*'
    r'(?:[일이삼사오육칠팔구십백몇한두세네다섯여섯일곱여덟아홉열]+\s*(?:년|해|달)|오래)[가-힣\s]{0,6}(?:넘게|동안))'
)

# New v63+ detectors calibrated on 46 human works
NOT_A_BUT_B_NAR = re.compile(
    r'(?:이|가|은|는)\s*아니라(?=[\s,])|라기보다(?:는)?\s|(?:셈|뜻|계산|작정)은\s*아니었(?:지만|으나|다)|(?:이|가)\s*아니(?:어서|라서)\s+(?:더|오히려|도리어)'
)
NOT_A_PPUN_2SENT_RE = re.compile(
    r'[가-힣]{1,12}(?:이|가)\s*아니었다\.\s+[^.?!“”"\n]{4,140}(?:을\s*뿐이다|을\s*뿐이었다|ㄹ\s*뿐이다|ㄹ\s*뿐이었다|셈이다|셈이었다|탓이었다|것이었다)\.'
)
NOT_A_SHORT_PAIR_RE = re.compile(
    r'(?:^|(?<=[.?!]\s)|(?<=\n))([^.?!“”"\n]{2,32}(?:이|가)\s*아니었다\.)\s+([^.?!“”"\n]{5,140}(?:다|였다|이었다)\.)'
)
NOT_A_BUT_B_DIAL = re.compile(
    r'(?:다는|라는|자는|하자는|[가-힣]+다는|[가-힣]+라는)\s*(?:게|건|것이|뜻이|말이)\s*아니(?:야|라|에요|잖아|지|고)'
    r'|[가-힣]+(?:한|된|던|는|은)\s*(?:게|건|것이)\s*(?:문제가\s*)?아니라[, ]+[^.?!]{4,90}(?:문제|중요|핵심|진짜|거예요|겁니다|거야|거든)'
    r'|(?:해서가|때문이|탓이|여서가|이어서가)\s*아니(?:라|었어요|었어|야|에요)(?:\s|,\s*|\.\s*[^.?!]{4,110}(?:거든요|거든|잖아요|잖아|어요|으니까))'
    r'|(?:다는|라는|자는|한)\s*것도\s*아니(?:고|잖아|지|면서)'
)
ABS_VERB_TIC = re.compile(
    r'(?:여유|농담|웃음기|빈정거림|짜증|냉기|온기|안도|불안|초조|체념|미련|호기심|경계심|의심|친절|호기)(?:을|를)?\s*'
    r'(?:얹어|얹고|얹은|실어|싣고|섞어|섞은|눌러\s*담)'
)
PARA_EMO_TAIL_RE = re.compile(
    r'(?:기분이\s*들었다|생각이\s*들었다|마음이\s*들었다|꼴이\s*[가-힣]+했다|기분이\s*영\s*[가-힣]+했다|'
    r'계면쩍어졌다|거슬렸다|어색해졌다|민망해졌다|민망했다|계면쩍었다|머쓱했다|멋쩍었다|화끈거렸다)[.?!]*$'
)
APPRAISAL_CLUSTERS = {
    'C1_awkward_excluded': re.compile(r'어색|민망|계면쩍|머쓱|멋쩍|겉돌|끼어들|비켜\s*서|헛다리|눈치|소외|따돌|남남처럼|불청객|낯선\s*기분'),
    'C2_dread_exposure': re.compile(r'들통|들킬|발각|탄로|조바심|초조|불안|조마조마|가슴이\s*철렁|심장이\s*뛰|식은땀|긴장'),
    'C3_resent_anger': re.compile(r'거슬렸|울화|부아|치밀|화가\s*나|분노|억울|괘씸|얄미|짜증|어금니를\s*꽉'),
    'C4_guilt_debt': re.compile(r'죄책|미안|부채감|염치|면목|부끄러|창피|얼굴이\s*화끈|후회|자책'),
    'C5_grief_hollow': re.compile(r'서글|비참|허망|허탈|공허|텅\s*빈|쓸쓸|외로|서러|눈물이|울컥'),
}
RETRO_CONFESS_Q = re.compile(
    r'(?:년\s*전|달\s*전|보름\s*전|그때\s*내가|사실은?\s*내가|원래\s*내가|통장에서|만\s*원|적금\s*깨서|면접\s*봤|훔쳐|버린\s*거\s*나야|당겨\s*썼)'
)
# v65 dialogue naturalness & em-dash detectors (110 human + 90 AI calibrated; warm '~말고.' excluded from cynical clip-go)
DIAL_SHORT_AN_RE = re.compile(
    r'(?<![가-힣])안\s+(?!쪽|에|으|서|밖|팎|간|방|채|주|주인|사람|마당)[가-힣]{1,5}'
    r'|(?<![가-힣])안(?:해|돼|되|됐|했|들어|보여|보이|나와|나오|가|와|먹|받|줄|줘|써|쓰|알|몰|믿|맞|풀|빠|지워|열|닫|남|돌|올|거치|내|냈|지나)'
)
DIAL_CLIP_GO_RE = re.compile(r'(?:없고|있고|하고|이고|되고|않고)\.[”"]?\s*$')
EM_DASH_RE = re.compile(r'[—―]|(?<!-)--(?!-)')
EM_DASH_SPACED_RE = re.compile(r'\s[—―]\s')
DOC_QUOTE_LINE_RE = re.compile(r'^[「『][^」』]+[」』]$|^\*{3,}$')
_VOWELS = ('ㅏ','ㅐ','ㅑ','ㅒ','ㅓ','ㅔ','ㅕ','ㅖ','ㅗ','ㅘ','ㅙ','ㅚ','ㅛ','ㅜ','ㅝ','ㅞ','ㅟ','ㅠ','ㅡ','ㅢ','ㅣ')

# v67 3-model adaptive detectors
GNOMIC_AN_TAIL_RE = re.compile(r'(?<![가-힣])안\s*(?!쪽|에|으|서\s|밖|팎|간|방|채|주|사람|마당)[가-힣]{1,4}\.$')
GNOMIC_AN_EXCLUDE_RE = re.compile(
    r'(?:잖아|거잖아|이잖아|더라|구나|거든|는데|ㄴ데|은데|지|요|죠|다|야|라|마|네|군|걸|까|니|냐|고|소|오|'
    r'어서|아서|여서|해서|돼서|와서|가서|나서|봐서|줘서|었어|았어|였어|했어|됐어|왔어|갔어|났어|봤어|줬어|졌어|'
    r'쳤어|켰어|껐어|섰어|셨어|렸어|녔어|꼈어|폈어|혔어|웠어|뤘어|눴어|뒀어)\.$'
)
GNOMIC_AN_IDIOM_RE = re.compile(
    r'(?:안\s*돼|안\s*좋아|이해가?\s*안\s*가|마음에\s*안\s*들어|맘에\s*안\s*들어|생각[은이]?\s*안\s*들어|'
    r'전화[^.?!]{0,12}안\s*받아|^(?:난|나는|나)\s+[^.?!]{0,10}안\s*(?:가|해|와|먹어|봐))\.$'
)
GNOMIC_PRED_EXCL_RE = re.compile(
    r'(?:잖아|거잖아|이잖아|더라|구나|거든|는데|ㄴ데|은데|텐데|건데|몰라도|부터|어서|아서|여서|해서|돼서|와서|가서|나서|봐서|줘서|'
    r'었어|았어|였어|했어|됐어|왔어|갔어|났어|봤어|줬어|졌어|쳤어|켰어|껐어|섰어|셨어|렸어|녔어|꼈어|폈어|혔어|웠어|뤘어|눴어|뒀어|'
    r'안\s*돼|안\s*좋아|이해가?\s*안\s*가|마음에\s*안\s*들어|맘에\s*안\s*들어|생각[은이]?\s*안\s*들어|'
    r'골라\s*봐|해\s*봐|가\s*봐|먹어\s*봐|봐\s*줘|해\s*줘|업어\s*줘|도와\s*줘|알아\s*봐|물어\s*봐|들어\s*봐|틀어\s*봐|입어\s*봐|읽어\s*봐|'
    r'전화해|연락해|말해|얘기해|생각해|조심해|걱정하지\s*마|괜찮아|미안해|고마워|축하해|수고해|찾아가|가져가|가지고\s*가|놓고\s*가|'
    r'묶어\s*둬|밀어\s*버려|치워\s*버려|사\s*먹어|챙겨\s*먹어|들어가|나와|앉아|일어나|기다려|'
    r'못\s*살아|할\s*것도\s*없어|할\s*거야|될\s*거야|일\s*거야|있나\s*봐|했나\s*봐|인가\s*봐|나\s*봐|어때|얘기여|거여|거야|이여|이야|'
    r'야\s*해|어야\s*해|아야\s*해|여야\s*해|해야\s*해|돼야\s*해|면\s*돼|으면\s*돼|도\s*돼|아도\s*돼|어도\s*돼)\.$'
)
GULLYEOTDA_ALL_RE = re.compile(
    r'(?<![가-힣])(?:굴렸[가-힣]*|굴렀[가-힣]*|굴려[가-힣]*|굴러[가-힣]*|굴리[며고는던자면서][가-힣]*|굴릴(?=\s|[가-힣])|굴린(?=\s|[가-힣])|구른(?=\s)|구르[며고는던])'
)
GULLYEOTDA_CLICHE_RE = re.compile(
    r'(?:셈|계산|생각|변명|수|머리|두뇌|궁리|논리|가설|시나리오|말|단어|문장|이름|발음|목소리|눈동자|눈알|시선|혀|입안|입속|소스|국물|술|음식)(?:을|를|만|이나|도)?\s*'
    r'(?:(?:입\s*안에서|입속으로|입속에서|혀끝으로|혀끝에서|머릿속으로|머릿속에서|속으로|이리저리|빠르게|가만히|천천히|씹듯|다시|한\s*번)\s*){0,3}'
    r'(?:굴렸|굴려|굴리[며고는던자면]|굴린)'
    r'|(?:입\s*안에서|입안을|입속으로|입속에서|혀끝에서|혀끝으로|혀로|머릿속에서|머릿속으로)\s*[^.!?\n]{0,18}(?:굴렸|굴려|굴리[며고는던자면])'
)
EXPLICIT_BREAK_LINE_RE = re.compile(r'^(?:＊|\*{1,3})$')
FRAGMENTED_PAST_SNIPPET_RE = re.compile(
    r'(?:예전[에엔]|어릴\s*적|학창\s*시절|대학\s*(?:시절|\d학년|졸업)|졸업하던\s*해|(?:두|세|몇|십|\d+)\s*해\s*전|(?:두|세|몇|\d+)\s*년\s*전|지난\s*(?:시절|세\s*해)|처음\s*면접)[^.?!\n]{5,140}(?:기억[이가은도]?|스쳤|떠올랐|생각났|겹쳤|남아\s*있었|선명했|지워졌)'
)

NATIVE_NUM_PREFIX_RE_STR = (
    r'(?:(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)\s*(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉)|'
    r'열|스무|스물|서른|마흔|쉰|예순|일흔|여든|아흔|두|세|네|다섯|여섯|일곱|여덟|아홉)'
)
NUMERAL_MISMATCH_RE = re.compile(
    r'(?<![가-힣])(?:'
    # (a) 고유어 수사 + 외래·한자 도량형/비율·시간(초/시간분/일간/개월/복합세/복합배) 단위
    + NATIVE_NUM_PREFIX_RE_STR + r'\s*(?:퍼센트|프로|미터|킬로미터|킬로그램|킬로|센티미터|센티|밀리미터|밀리|밀리리터|그램|리터|헤르츠|데시벨|볼트|와트|페이지)'
    + r'|' + NATIVE_NUM_PREFIX_RE_STR + r'\s*초(?=(?:를|을|가|이|은|는|의|에|에서|도|만|쯤|간|동안|만에|짜리|뒤|후|전|부터|까지)?(?![가-힣]))'
    + r'|' + NATIVE_NUM_PREFIX_RE_STR + r'\s*번째\s*초(?=(?:를|을|가|이|은|는|의|에|에서|도|만|쯤|간|동안|만에|짜리|뒤|후|전|부터|까지)?(?![가-힣]))'
    + r'|' + NATIVE_NUM_PREFIX_RE_STR + r'\s*분\s*(?:동안|만에|뒤|후|전|남짓|이상|넘게|가량|짜리|간격|가까이|갔|버텼|걸렸|지났|흘렀|남았|늦었|빨랐|이내)'
    + r'|(?:스물|서른|마흔|쉰|예순)\s*(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉)?\s*분(?![의이은는가을를께께서들])'
    + r'|' + NATIVE_NUM_PREFIX_RE_STR + r'\s*(?:일간|개월(?![가-힣]))'
    + r'|(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)\s*(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉)\s+(?:세(?![가-힣])|배(?=\s*(?:이상|넘게|가까이|나|로|씩|가\s*(?:넘|치솟|늘|줄|커|높|크))))'
    + r'|한\s+(?:퍼센트|프로|미터|킬로미터|킬로그램|킬로|센티미터|센티|밀리미터|밀리|그램|리터)'
    # (b) 복합 고유어 수사 + 온도 도(조사 -도 제외) / 층·호·년·월·원 (서른두 도였고, 스무 도, 열두 층에)
    + r'|(?:(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)[한두세네다섯여섯일곱여덟아홉]|스무)\s*도(?=\s|[였이은는가을를에의면라.,?!]|$)'
    + r'|(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)\s+도(?=\s|[였이은는가을를에의면라.,?!]|$)'
    + r'|(?:(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)[한두세네다섯여섯일곱여덟아홉]?|스무)\s*(?:층(?![간고계])|호(?![실선])|년(?![생차대간])|월(?![급세요말초])|원(?![짜권]))'
    # (c) 비표준 월(육월/십월), 띄어 쓴 월(사 월에/구 월), 어색한 한글 월(십일월에/십이월/일월~사월/팔월/구월)
    + r'|(?:육월|십월|십일월|십이월|일월|이월|삼월|사월|팔월|구월)(?![급세요말초간])'
    + r'|(?:일|이|삼|사|오|육|칠|팔|구|십|십일|십이)\s+월(?![급세요말초간])'
    # (d) 띄어 쓴 한자 층수(이 층에서/삼 층) 및 한글 풀어쓴 퍼센트(구십구 퍼센트가/이 프로; 관용구 백 퍼센트 제외)
    + r'|(?:일|이|삼|사|오|육|칠|팔|구|십[일이삼사오육칠팔구]?)\s+층(?![간고계])'
    + r'|(?:[일이삼사오육칠팔구]?십[일이삼사오육칠팔구]?|[일이삼사오육칠팔구])\s*(?:퍼센트|프로(?![그램젝트세스필]))'
    # (e) 한자어 수사 + 순고유어 단위 살/달/번째 (십오 살, 삼 달, 이십일 번째; 명사 이달/일살/백 살 제외)
    + r'|(?!이달|일살|이살|백\s*살)(?:[일이삼사오육칠팔구십]{2,}|[삼사오육칠팔구십])\s*(?:살|달|번째)(?![가-힣])'
    # (f) 백 단위 한자+고유 혼종 수사 (이백열둘이요)
    + r'|(?:이|삼|사|오|육|칠|팔|구)?백(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)[한두세네다섯여섯일곱여덟아홉]?'
    + r')'
)
BITTER_CLICHE_RE = re.compile(
    r'(?:입안[이가은도]?|입맛[이가은도]?|입속[이가은도]?|혀끝[이가은도]?|뒷맛[이가은도]?|끝맛[이가은도]?)\s*'
    r'(?:조금\s*|유난히\s*|영\s*|몹시\s*|시큰하고\s*|칼칼하고\s*|텁텁하고\s*)?'
    r'(?:썼다|쓰다|써서|쓸(?:\s|$)|쓰디썼[가-힣]*)'
    r'|속[이가은도]?\s*(?:조금\s*|유난히\s*|영\s*|몹시\s*)?(?:쓰리[가-힣]*|쓰렸[가-힣]*|쓰린)'
    r'|(?:쓴맛|쓴웃음|쓴침|씁쓸[가-힣]*|쓰디쓴)'
)
AI_STAGE_BUCKET_RE = re.compile(
    r'헛기침[을이]|헛웃음|헛헛하[게히]\s*웃|코웃음|실소|(?:피식|픽)\s*웃'
    r'|미세하게\s*(?:떨[렸리]|흔들[렸리]|경련)'
    r'|미간을\s*(?:좁[혔히]|찌푸[렸리]|구[겼기])'
    r'|목소리를\s*낮[췄추춰]'
    r'|(?:코트|점퍼|외투|옷|재킷)?\s*깃을\s*여[몄미며]'
    r'|(?:입안|입술|목구멍|목)이\s*(?:바짝\s*|퍽퍽하게\s*)?말[랐라]'
    r'|주머니에\s*[^.?!,\n]{0,14}(?:찔러|쑤셔)\s*넣'
    r'|혀를\s*(?:끌끌\s*|짧게\s*)?(?:찼다|차며|차고)'
    r'|(?:동작|손|손길|발걸음|몸|턱|표정|어깨)이\s*(?:[가-힣]{1,5}\s*)?(?:뚝\s*|그대로\s*|순간\s*)?(?:멎었다|굳었다|굳어\s*버렸다)'
    r'|(?:짧은\s*|무거운\s*|어색한\s*|긴\s*)?(?:침묵|정적)이\s*(?:흘렀다|내려앉았다|감돌았다)'
    r'|(?:다\s*식은|식어\s*가는|식어\s*빠진)\s*(?:찻잔|커피|국|차|보리차|물|공기|캔)'
    r'|(?:반듯하게|네모나게)\s*접[어었은]'
    r'|토씨\s*하나'
    r'|(?:한|두|반)\s*박자\s*(?:늦게|쉬고|느리게|멈췄다)'
)
STAGE_UNCOV_RE = re.compile(
    r'고쳐\s*쥐[었으며고]|밀어\s*넣[었으며고]|(?:시선|눈길)을\s*(?:옮겼|옮기며|떨구|거두)|낮게\s*(?:말했|대꾸했|덧붙였|내뱉|중얼)'
)
NOMINAL_RELAY_RE = re.compile(
    r'(?:다는|라는|냐는|자는|것이라는|거라는|셈이라는)\s*'
    r'(?:말이|이야기가|얘기가|설명이|대답이|질문이|반문이|목소리가|뜻이|취지가)\s*'
    r'(?:이어졌|뒤따랐|돌아왔|나왔|들려왔|오갔|덧붙여졌)|'
    r'(?:다는|라는|냐는|것이라는|거라는)\s*'
    r'(?:말이었다|얘기였다|이야기였다|설명이었다|뜻이었다|취지였다|대답이었다)'
)
INDIRECT_Q_ALT_RE = re.compile(
    r'(?:냐고|는지|건지|거냐고|아니냐고|무엇이냐고|왜냐고)\s*(?:물었|되물었|반문했|맞받았|따졌|캐물었)'
)
DIALOGUE_MIME_20_RE = re.compile(
    r'(?:(?:마른\s*)?침을\s*삼켰|헛기침|헛웃음|헛헛하[게히]\s*웃|코웃음|실소|(?:피식|픽)\s*웃|'
    r'혀를\s*(?:끌끌\s*|짧게\s*)?(?:찼|차며|차고)|목소리를\s*(?:낮췄|가다듬)|'
    r'(?:시선|눈길)을\s*(?:내리|돌렸|피했|고정|떨구|옮겼)|'
    r'숨을\s*(?:삼켰|죽였|멈췄|들이켰|고르|골랐|내쉬)|'
    r'(?:어깨|등)을\s*(?:세웠|폈|움츠렸|으쓱)|미간을\s*(?:찌푸|좁혔|구겼)|'
    r'(?:아랫|윗)?입술[을만]?\s*(?:깨물|씹|다물|달싹|적시)|'
    r'주먹을\s*(?:꽉\s*)?(?:쥐었|움켜)|턱(?:끝)?으로\s*가리|턱짓|'
    r'(?:관자놀이|눈두덩)를\s*(?:눌렀|누르|문질)|'
    r'(?:동작|손|손길|발걸음|몸|턱|표정)이\s*(?:[가-힣]{1,5}\s*)?(?:멎었|굳었)|'
    r'고개를\s*(?:끄덕|저었|젓|숙였|돌렸|갸웃|떨구))'
)
CALQUE_FIDGET_ZERO_RE = re.compile(
    r'(?:숨을\s*(?:길게\s*|짧게\s*|깊게\s*|조용히\s*)?(?:들이켰|삼켰|내쉬었)|'
    r'(?:아랫|윗)?입술을\s*(?:꾹\s*|굳게\s*)?다물었|'
    r'(?:목울대|목젖)[가이을를]\s*(?:움직|오르내|꿀꺽)|'
    r'(?:관자놀이|눈두덩)[을를]\s*(?:지그시\s*)?(?:눌렀|누르|문질)|'
    r'(?:엄지|손끝)으로\s*[^.?!\n]{1,16}(?:문질|쓸었|만지작)|'
    r'(?:반듯하게|네모나게)\s*접[어었은])'
)
MICRO_ANAT_RE = re.compile(
    r'(?<![가-힣])(?:미간|입꼬리|목울대|목젖|관자놀이|콧등|턱끝|손마디|손아귀|엄지|검지|눈꺼풀|속눈썹|아랫입술)(?![가-힣])'
)
HOLISTIC_IMPR_RE = re.compile(
    r'[가-힣]{1,6}(?:한|은|는|던|된)\s*(?:얼굴|표정|목소리|체구|눈빛)(?:으로|이었다|였다|을\s*지)'
)
INNER_MODAL_ONLY_RE = re.compile(r'(?:터였다|셈이었|모양이었|뿐이었|듯했|줄은\s*몰랐|줄은\s*꿈에도\s*몰랐|마련이었|법이었)')
INNER_SUBSTANTIVE_RE = re.compile(
    r'(?:생각|느낌|느꼈|기억|떠올|잊|의심|궁금|바랐|원했|싫었|좋았|후회|부끄러|미안|고마|안타까|억울|서운|불안|두려|무섭|무서웠|'
    r'알고\s*있었|알았|몰랐|모르겠|착각|오해|믿었|믿지|여겼|판단했|단정했|확신했|짐작|가늠|헤아렸|따져|눈치챘|직감|을까|ㄹ까|걸까|건가|던가|는가|도대체|왜|어쩌면)'
)
# Q1 도입부 배경·규칙·판례·연구 교과서 브리핑 연속 블록 감지기 (기성 44편 최대 para=3, consec=1, tot=3 -> 0/44 FP)
Q1_EXPOS_RULE_RE = re.compile(
    r'(?:규칙[은이가]|원칙[은이가]|예외[는가]|기준[은이가]|약관[은이가에]|규정[은이가에]|절차[는가]|조항[은이가에]|'
    r'판례|법령|제도[는가]|계약[은이가]|면책|적용[되됐]|성립[했하]|분류[되됐하]|정의[되됐하]|간주[되됐하]|'
    r'가령\s|예를\s*들어|즉,\s|쉽게\s*말해|간단히\s*말해|말하자면|'
    r'으로\s*보았다|으로\s*쳤다|로\s*보았다|으로\s*판단|으로\s*구분|'
    r'참가자[들은가]|연구[가은는에]\s*(?:따르면|있었다|중단|결과)|학계|통계[에상]|실험[은이가에]|'
    r'(?:면|으면|라면)\s+[^.?!]{2,30}(?:나갔고|나가지\s*않았다|주었지만|그렇지\s*않았다|보았다|않았다|되었다|치렀다|지급)\b)'
)
Q1_LIVE_SCENE_RE = re.compile(
    r'(?:[“\"]|문을\s*열|걸어\s*(?:들어|나|갔)|앉아\s*있|쳐다보|바라보|내려놓|집어\s*들|꺼냈|건넸|밀었|눌렀|'
    r'냄새[가은는]|소리[가은는]|빛[이가]|바람[이가]|비[가은]|눈[이가]|창밖|책상\s*위|식탁|현관|바닥|손등|발치)'
)
WEBNOVEL_TRANSITION_LINE_RE = re.compile(r'^(?:그때였다\.|바로\s*그때였다\.|그\s*찰나,\s|그\s*찰나였다\.|바로\s*그때,\s)')
WEBNOVEL_GRUNT_ONLY_Q_RE = re.compile(r'^(?:(?:으윽|으악|크윽|끄윽|컥|헉)[….\s!]*|[….]{2,}\s*(?:어|헉|엥)\?)$')
WEBNOVEL_PULP_IDIOM_RE = re.compile(r'(?:젖\s*먹던\s*힘까지|일보\s*직전이었다|피\s*묻은\s*기억|찬물\s*더운물\s*가릴\s*처지)')
WEEKDAY_DIARY_STAMP_RE = re.compile(
    r'(?:월|화|수|목|금|토|일)요일(?:과\s*(?:월|화|수|목|금|토|일)요일)?\s*(?:아침|오전|낮|오후|저녁|밤|새벽|마다)'
)
DIAL_BACKSTORY_QA_RE = re.compile(
    r'(?:년|해|달)\s*동안\s*(?:뭐\s*하고|어떻게|무슨\s*일|어디서)\s*(?:지냈|살았|사셨)'
    r'|거야,\s*[^?]{6,45}(?:거야|건가|셈이야)\?'
)
BODY_MIME_SENT_RE = re.compile(
    r'(?:고개를\s*(?:끄덕|저었|젓|숙였|숙이|들었|돌렸|갸웃|떨구)|눈을\s*(?:감았|깜빡|가늘게|부라리|질끈|피했|내리깔)|'
    r'시선을\s*(?:돌렸|내리깔|피했|고정|떨구|거두|옮겼)|미간을|눈썹을|(?:아랫|윗)?입술을\s*(?:깨물|씹|다물|달싹|메마르|적시|오므리)|'
    r'어금니를\s*(?:깨물|악물)|(?:마른\s*)?침을\s*삼켰|주먹을\s*(?:꽉\s*)?(?:쥐었|움켜)|턱을\s*괴|'
    r'한숨을|숨을\s*(?:삼켰|고르|골랐|죽였|내쉬|들이켰|멈췄)|헛기침|헛웃음|헛헛하[게히]\s*웃|코웃음|실소|혀를\s*찼|목소리를\s*낮췄|'
    r'어깨를\s*(?:으쓱|움츠리|떨었|처졌|세웠)|손이\s*(?:[가-힣]{1,5}\s*)?(?:떨렸|멎었|굳었)|동작이\s*멎었|몸이\s*굳었|턱이\s*굳었|'
    r'얼굴이\s*(?:굳었|붉어|화끈|창백)|주머니에\s*[^.?!]{0,12}(?:찔러|쑤셔)\s*넣|깃을\s*여미|미세하게\s*(?:떨렸|흔들렸))'
)
THOUGHT_JUDGMENT_SENT_RE = re.compile(
    r'(?:생각했|생각이었|생각이\s*났|생각해\s*보|기억했|기억이\s*났|기억으로|기억하|떠올랐|떠올렸|'
    r'알고\s*있었|알았|몰랐|모르겠|알\s*것\s*같|짐작|가늠|헤아렸|따져|눈치챘|직감|의심|'
    r'셈이었|법이었|마련이었|터였다|텐데|을\s*것이다|었을\s*것이다|리라|겠지|겠거니|모양이었|듯했다|것\s*같았다|'
    r'줄\s*알았|줄은\s*몰랐|리가\s*없었|수밖에\s*없었|탓이었다|편이\s*나았|보였다|보일\s*뿐이었|느껴졌|여겼|여겨졌|판단했|단정했|확신했|믿었)'
)
RAW_EMO_LABEL_SENT_RE = re.compile(
    r'(?:슬펐다|기분이\s*묘했다|기분이\s*이상했다|마음이\s*무거웠다|가슴이\s*먹먹했다|마음이\s*아팠다|'
    r'기분이\s*들었다|감정이\s*밀려왔다|안쓰러웠다|비참했다|허무했다|씁쓸했다)'
)
CROWD_BROADCAST_RE = re.compile(
    r'(?:탄성|함성|환호|환호성|감탄과\s*박수|박수갈채)(?:이|가)\s*(?:일제히\s*)?(?:터졌|터져\s*나왔|쏟아졌)'
    r'|(?:일제히|모두가?)\s*(?:탄성|함성|환호)(?:을\s*질렀|이\s*터졌)'
    r'|(?:사람들|관객들?|관중들?|청중들?|단원들?|좌중)이\s*(?:원래\s*[^.?!]{0,20})?(?:일제히\s*)?(?:숨을\s*(?:죽였|삼켰|멈췄)|탄성을\s*질렀|함성을\s*질렀)'
)
INLINE_DIALOGUE_BEAT_RE = re.compile(r'[”"]\s+[^“”"\n]{4,70}\s+[“"]')
CLAUDE_NUMERAL_CALQUE_RE = re.compile(
    r'(?:(?<![가-힣])(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)[한두세네다섯여섯일곱여덟아홉]?\s*도(?=[였이은는가을를에의면라\s.,?!]|$)|'
    r'(?:이|삼|사|오|육|칠|팔|구)?백(?:열|스물|서른|마흔|쉰|예순|일흔|여든|아흔)[한두세네다섯여섯일곱여덟아홉]?|'
    r'(?<![가-힣])찬\s+것(?=[이을은는에의로도만]|\s|[.,?!]|$))'
)
IMURO_WELD_RE = re.compile(r'[가-힣]*[았었였했갔왔났졌쳤섰됐]으므로,')
_NOUN_MYEON = {'화면','정면','측면','반면','표면','장면','국면','전면','외면','내면','방면','지면','수면','체면','안면','대면','라면','가면','단면','평면','곡면','양면','일면','이면','서면','면','냉면','국수면','사면','당면','직면'}

# v69 GPT/Codex Korean naturalness detectors (calibrated on 46+12 human works = 0 FAIL)
GPT_SUBJ_OPEN_RE = re.compile(r'^([가-힣]{1,4})(은|는|이|가)\s')
GPT_ADJ_COMMON_SARAM = {
    '한', '두', '세', '네', '몇', '다른', '같은', '좋은', '나쁜', '많은', '적은', '젊은', '늙은',
    '낯선', '오랜', '어떤', '그런', '이런', '저런', '모든', '죽은', '산', '큰', '작은', '새', '옛',
    '딴', '별', '온갖', '그냥', '잘', '못', '안', '어린', '착한', '이상한', '비슷한', '평범한',
}
GPT_REL_SARAM_RE = re.compile(r'([가-힣]{2,})\s+사람(?=[이가은는을를에의도만과와\s.,?!]|$)')
GPT_NEUNDE_LOC_RE = re.compile(r'[가-힣]+(?:는|던|은)\s+데(?=[에로까지가를서는도\s.,?!]|$)')
GPT_CONN_RE = re.compile(
    r'(?<![가-힣])(?:그러나|하지만|그런데|그래서|그러자|그래도|그렇지만|그러더니|그러다가|그러다|'
    r'오히려|게다가|다만|물론|하긴|어쨌든|아무튼|그리고|또|혹은|또는)(?=[,\s])'
)
GPT_PAST_END_RE = re.compile(
    r'(?:았|었|였|했|됐|갔|왔|봤|줬|섰|졌|쳤|꼈|렸|혔|녔|뒀|눴|웠|뤘|탔|났|쌌|팠|댔|맸|뺐|'
    r'샜|쟀|챘|캤|팼|펐|떴|썼|껐|컸|텄|뻤|첬|겼|켰|폈|뎠|벴|셌|옜|젰|혰)다\.$'
)
GPT_PRES_END_RE = re.compile(
    r'(?:[가-힣](?:는|ㄴ)다|한다|된다|간다|온다|본다|준다|든다|난다|선다|있다|없다|이다|'
    r'않는다|못한다|열린다|얻는다|붙인다|들어간다|나온다|곱다|좋다|크다|작다|많다|적다|같다|다르다|차다)\.$'
)
STRICT_HAEYO_END_RE = re.compile(
    r'(?:아요|어요|여요|해요|돼요|예요|에요|네요|군요|거든요|잖아요|까요|나요|가요|래요|세요|지요|죠|습니다|습니까|십시오)[.?!]+$'
)
STRICT_HAO_END_RE = re.compile(
    r'(?:하오|시오|구려|리다|소서)[.?!]+$'
)
STRICT_HAE_END_RE = re.compile(
    r'(?:았어|었어|였어|했어|됐어|왔어|갔어|났어|봤어|줬어|졌어|쳤어|렸어|겼어|켰어|껐어|섰어|뒀어|'
    r'거야|잖아|거잖아|이잖아|거든|몰라|알아|없어|있어|죽어|깨져|못\s*해|안\s*해|안\s*돼|싫어|미안해|고마워|놔둬|그만해|말해)[.?!]+$'
)

def _has_single_utt_register_clash(q_inner: str) -> bool:
    """단일 발화(내부 재인용·줄표·말줄임 전환 제외) 안에서 존댓말(해요/합쇼/하오)과 반말(해체)이 비문적으로 뒤섞인 경우 탐지."""
    if any(c in q_inner for c in ('‘', '’', "'", '—', '―', '…')):
        return False
    sents = [s.strip() for s in re.split(r'(?<=[.?!])\s+', q_inner.strip()) if len(s.strip()) >= 3]
    if len(sents) < 2:
        return False
    has_pol = any(STRICT_HAEYO_END_RE.search(s) or STRICT_HAO_END_RE.search(s) for s in sents)
    has_hae = any(STRICT_HAE_END_RE.search(s) for s in sents)
    return has_pol and has_hae

def _is_gpt_adnom_saram(tok: str) -> bool:
    if tok in GPT_ADJ_COMMON_SARAM:
        return False
    if tok.endswith(('는', '던')):
        return True
    ch = tok[-1]
    code = ord(ch) - 0xAC00
    if 0 <= code < 11172 and (code % 28 in (4, 8)):
        return len(tok) >= 2 and not tok.endswith((
            '한', '린', '민', '진', '선', '연', '현', '원', '준', '훈', '윤', '빈', '신', '인', '안',
            '관', '판', '단', '만', '간', '산', '반', '란', '편', '면', '전', '천', '년', '분', '군',
            '문', '순', '운', '근', '은', '큰', '작은', '젊은', '늙은', '낯선', '다른', '같은', '많은',
            '적은', '좋은', '나쁜', '어린', '오랜', '어떤', '그런', '이런', '저런',
        ))
    return False

def _is_gnomic_bare_an(qs: str) -> bool:
    if not GNOMIC_AN_TAIL_RE.search(qs):
        return False
    if GNOMIC_AN_IDIOM_RE.search(qs):
        return False
    if re.search(r'(?<![가-힣])안\s*(?:서|새|들어와|내려와|올라와|나와|돌아와|돌아가|들어가|넘어가)\.$', qs):
        return True
    if GNOMIC_AN_EXCLUDE_RE.search(qs):
        return False
    m = re.search(r'([가-힣])\.$', qs)
    if not m:
        return False
    code = ord(m.group(1)) - 0xAC00
    return 0 <= code < 11172 and (code % 28 == 0)


def _is_gnomic_pred_bare(qs: str) -> bool:
    """긍정·미래경고·못 부정까지 포괄한 영어 조건/예언문 직역형 무표지 반말 현재형(-아/-어.) 탐지 (예: '근육만 믿다간 언젠가 크게 코 깨져.', '빠지면 바로 반려해.', '원래 계산을 못 해.')."""
    qs = qs.strip()
    if _is_gnomic_bare_an(qs):
        return True
    if not qs.endswith('.') or len(qs) < 7 or GNOMIC_PRED_EXCL_RE.search(qs):
        return False
    m = re.search(r'([가-힣])\.$', qs)
    if not m:
        return False
    ch = m.group(1)
    code = ord(ch) - 0xAC00
    if not (0 <= code < 11172 and code % 28 == 0):
        return False
    if ch in '다야라마지네나니냐까고요죠소오게래대세도너거터로가쇼수우주구두루무부츠':
        return False
    if re.search(r'(?:[가-힣]+(?:다간|다가는)\s+[^.?!]{2,34}|(?:언젠가|결국엔?|원래\s+[^.?!]{2,22}못)\s*[^.?!]{1,24})\.$', qs):
        return True
    if not re.match(r'^(?:난|나는|나|내|내가|너|넌|네가|니가|우리|엄마|아빠|형|누나|언니|오빠)\b', qs):
        if not re.search(r'(?:충분해|힘들어|어려워|쉬워|좋아|싫어|무서워|귀찮아|아파|바빠|비싸|싸|많아|적어|크게\s*없어|상관없어|소용없어|필요\s*없어|문제없어)\.$', qs):
            if re.search(r'[가-힣]{2,}(?:면|으면)\s+[^.?!]{3,32}\.$', qs):
                return True
    return False

def _clause_links_v67(s: str) -> int:
    ws = re.findall(r'[가-힣]+', s)
    n = 0
    for i, w in enumerate(ws):
        nxt = ws[i + 1] if i + 1 < len(ws) else ''
        if w.endswith('고') and len(w) >= 2 and not w.endswith(('라고', '다고', '냐고', '자고', '하고', '이라고')):
            if not re.match(r'^(있|싶|말|나|보|계|들|만|앉|서)', nxt):
                n += 1
                continue
        if w.endswith(('며', '면서', '면서도', '지만', '는데', '은데', '던데', '인데', '는데도', '은데도',
                       '더니', '자마자', '느라', '느라고', '거나', '든지', '도록', '려고', '으려고', '수록',
                       '다가', '니까', '으니', '어서', '아서', '여서', '해서', '워서', '와서', '져서',
                       '쳐서', '겨서', '려서', '혀서', '봐서', '돼서', '줘서', '므로')):
            n += 1
            continue
        if w.endswith('면') and len(w) >= 2 and w not in _NOUN_MYEON and not any(w.endswith(x) for x in _NOUN_MYEON if len(x) >= 2):
            n += 1
    return n

def _is_hapsho_utt(s: str) -> bool:
    s = re.sub(r'[.?!…"”’\'\s]+$', '', s)
    if re.search(r'(?:습니다|습니까|십시오|십쇼|시지요)$', s):
        return True
    if len(s) >= 3 and s.endswith(('니다', '니까')) and '가' <= s[-3] <= '힣':
        if (ord(s[-3]) - 0xAC00) % 28 == 17:  # ㅂ batchim (입니다/합니다/됩니다/갑니다...)
            return True
    return False

def _classify_utt_register(s: str) -> str:
    """Mutually exclusive Korean speech register classification (fixes v64 hapsho->PLAIN bug)."""
    s_clean = re.sub(r'[.?!…"”’\'\s]+$', '', s)
    if _is_hapsho_utt(s_clean) or re.search(r'(?:요|죠|세요|예요|에요|군요|네요|거든요|잖아요)$', s_clean):
        return 'POLITE'
    if re.search(r'(?:다|야|어|아|지|냐|니|래|네|군|거든|잖아|라|마|자|해|돼|봐|줘|와|가|나|까)$', s_clean):
        return 'PLAIN'
    return 'OTHER'

EMO_FIXATION_RE = re.compile(
    r'(?:불안|두려|무섭|무서웠|초조|조급|답답|막막|겁[이나을]|긴장|조마조마|아찔|섬뜩|오싹|'
    r'당황|당혹|경계|의심|꺼림칙|께름칙|찝찝|불쾌|짜증|분노|증오|화[가나를]|부아|울화|역겨|메스꺼|'
    r'부끄러|수치|창피|민망|비참|초라|주눅|위축|굴욕|모멸|억울|서운|원망|괘씸|야속|'
    r'미안|죄책|후회|가책|찔리|찔렸|부담|버거웠|버겁|서글|슬프|슬펐|쓸쓸|외로|허무|허탈|공허|서러|서럽|'
    r'아팠|아프|괴로|고통|안쓰러|연민|안도|다행|한시름|마음을\s*졸|들킨\s*듯|아득한\s*기분|'
    r'심장[이을]|가슴[이을]\s*(?:철렁|두근|뛰|답답|조여|막히|내려앉|서늘)|등골|식은땀|손바닥에\s*땀|'
    r'입술[을만]?\s*(?:깨물|씹|다물)|뺨이\s*달아올|얼굴이\s*(?:화끈|달아올|굳)|황급히|얼른\s+[가-힣]+(?:감추|숨기|돌리|겹쳐|덮))'
)

PROP_CLUSTER_SYNONYMS = {
    '가방': ('가방', '에코백', '숄더백', '핸드백', '배낭'),
    '봉투': ('봉투', '축의금', '정산금'),
    '계약서': ('계약서', '가계약', '보관증', '영수증', '명세서'),
    '인감': ('인감', '도장', '위임장'),
    '지갑_현금': ('지갑', '현금', '지폐', '수표', '통장'),
    '서류_장부': ('서류', '명부', '장부', '문서'),
    '사진': ('사진', '앨범', '액자'),
    '편지_노트': ('편지', '엽서', '수첩', '노트', '일기'),
    '화분': ('화분',),
    '커튼': ('커튼',),
    '테이프': ('테이프', '카세트'),
    '열쇠': ('열쇠', '자물쇠'),
    '장신구': ('반지', '팔찌', '목걸이'),
    '담배': ('담배',),
    '우산': ('우산',),
    '안경': ('안경',),
    '시계': ('시계',),
    '외투': ('코트', '점퍼', '외투'),
    '신발': ('구두', '운동화', '슬리퍼', '신발'),
}

CAL_STAMP_OPENER_RE = re.compile(
    r'^(?:그것은\s*|그건\s*)?(?:[일이삼사오육칠팔구십백몇한두세네다섯여섯일곱여덟아홉열]+|\d+)\s*(?:년|해|달|개월)\s*전[^.?!]{0,28}(?:이었다|였다)\.'
)
CAL_HEADER_RE = re.compile(
    r'^(?:[일이삼사오육칠팔구십백몇한두세네다섯여섯일곱여덟아홉열]+|\d+)\s*(?:년|해|달|개월)\s*전(?:\s*(?:봄|여름|가을|겨울|[일이삼사오육칠팔구십]+월|\d+월))?[,\s]'
)

DIRECT_YESNO = re.compile(r'^[“"‘\s]*(?:네|예|응|어|아니|아니요|아니오|맞아|글쎄)[,.?\s”"’]')
EXPLAIN_ANSWER = re.compile(
    r'(?:거든요|잖아요|어서요|아서요|거예요|거야|때문에|때문이야|이라서|라서|했대요|한대요|한다고|했거든|했잖아|그랬어|있었어요|있어요|없었어요|없어요)'
)


_IDF44_CACHE: tuple[dict[str, float], float] | None = None
_ECO_PARTICLE_RE = re.compile(
    r'(?<![가-힣])([가-힣]{2,5})(?:에서는|에게는|로부터|으로|에서|에게|까지|부터|처럼|보다|을|를|은|는|이|가|에|의|와|과|도|만|로)(?=\s|[.,?!…“”"\']|$)'
)
_ECO_STOP = frozenset({
    '자신', '그것', '이것', '저것', '거기', '여기', '저기', '어디', '무엇', '누구', '모두', '전부', '혼자', '서로',
    '사람', '남자', '여자', '아이', '그녀', '그들', '우리', '자기', '당신', '시간', '순간', '사이', '동안', '다음',
    '처음', '마지막', '지금', '오늘', '어제', '내일', '아침', '저녁', '오후', '오전', '새벽', '생각', '마음', '기억',
    '기분', '느낌', '얼굴', '표정', '목소리', '이야기', '얘기', '대답', '질문', '이유', '사실', '문제', '경우', '자리',
    '정도', '만큼', '때문', '덕분', '대신', '소리', '눈길', '시선', '고개', '어깨', '손끝', '손등', '손바닥', '입술',
    '무릎', '허리', '가슴', '머리', '발걸음', '뒷모습', '그림자', '하루', '이틀', '사흘', '나흘', '며칠', '한참', '잠시',
})
# Abstract physics/academic/technical concept nouns excluded from concrete recurring motif gap measurement
_ECO_ABSTRACT_CONCEPT = frozenset({
    '마찰', '유속', '운동량', '하류', '상류', '압력', '역압력', '구배', '경계층', '박리', '박리점', '전단', '전단층',
    '응력', '점성', '관성', '층류', '난류', '와류', '진동수', '주파수', '파장', '진폭', '계수', '밀도', '농도',
    '엔트로피', '열역학', '감육', '이력', '현상', '원리', '법칙', '이론', '공리', '규정', '규약', '절차', '구조',
    '방식', '상태', '조건', '결과', '수치', '데이터', '기록', '관계', '원인', '효과', '영향', '가능성', '확률',
    '통계', '편차', '평균', '비율', '기준', '한계', '임계', '범위', '방향', '속도', '거리', '온도', '열기', '진동',
    '소음', '신호', '파형', '전압', '전류', '회로', '뇌파', '수면', '각성', '반응', '변화', '차이', '의미', '목적',
})
MEAS_NUM_SPEC_RE = re.compile(
    r'(?:\d+(?:\.\d+)?\s*(?:mm|cm|m|km|Hz|kHz|MHz|GHz|℃|°C|°|%|퍼센트|미터|센티(?:미터)?|밀리(?:미터)?|킬로(?:그램|미터)?|그램|톤|볼트|와트|암페어|도|배|초|분|시간|헤르츠|데시벨|파스칼|기압|루멘|럭스|리터|cc|ml|mg|kg)|'
    r'\d+\s*:\s*\d+|'
    r'[A-Z]{1,4}[-]?\d{1,4}(?:\.\d+)?|'
    r'Δ[A-Za-z]+)'
)
TIME_OPEN_DIARY_RE = re.compile(
    r'^(?:[월화수목금토일]요일|이튿날|다음\s?날|그다음\s?날|(?:이틀|사흘|나흘|닷새|엿새|이레|열흘|며칠|일주일|보름|한\s*달|두\s*달|석\s*달|\d+일|\d+주|\d+개월|[가-힣]+\s*주)\s?(?:뒤|후|째|만에)|'
    r'오전|오후|정오|자정|새벽\s?(?:녘|[가-힣]+\s?시)|\d+월|(?:일|이|삼|사|오|유|육|칠|팔|구|시|십)+월\s|\d+일\s|그날\s*(?:아침|저녁|밤|오후|오전|새벽)|\d{4}년)'
)
DIRECT_LEC_CONCEPT_RE = re.compile(
    r'(?:원리|법칙|공리|이론|현상|효과|규정|규약|메커니즘|알고리즘|프로토콜|구조|구배|경계층|박리|역압력|점성|관성|운동량|'
    r'층류|난류|와류|진동수|공명|주파수|임계|비례|역비례|열역학|엔트로피|감육|유속|단면|압력|전단|응력|농도|수치|계수|'
    r'뇌파|렘수면|신경|호르몬|유전자|세포|분자|원자|전압|전류|회로|파장|진폭|반감기|확률|통계|편차|약관|판례|조항|면책)'
)
_ECO_TITLE_RE = re.compile(r'([가-힣]{1,3})\s+(?:교수|선배|선생|박사|씨|원장|회장|과장|부장|팀장|사장|여사|형사|실장|소장|감독|영감|기사|간호사|대리|주임)')
_ECO_SUBJ_NAME_RE = re.compile(r'(?:^|(?<=[.?!\n]\s))([가-힣]{2,3})(?:은|는|이|가)\s')
_ECO_DATIVE_NAME_RE = re.compile(r'(?<![가-힣])([가-힣]{2,3})(?:에게|한테)(?=\s)')
_ROLE_SUM_RE = re.compile(r'(?:사흘|나흘|닷새|열흘|보름|몇\s*달|몇\s*년|년\s*전|달\s*전|그날\s*이후|동안|내내|곤\s*했|이래로|거쳐|줄곧)')
_ROLE_ACT_RE = re.compile(r'(?:열었|닫았|눌렀|잡았|끌었|밀었|당겼|들었|내렸|던졌|앉았|일어섰|걸었|뛰었|달렸|건넸|꺼냈|넣었|적었|찍었|긋|끊었|쳐다봤|돌아봤|올랐|내려갔|다가갔|물러섰)')
_ROLE_DES_RE = re.compile(r'(?:빛|어둠|소리|냄새|온도|바람|바닥|벽|천장|유리|철문|금속|종이|화면|액정|불빛|그림자|진동|젖었|차갑|뜨겁|매캐|선명|흐릿|붉|푸르|희|검)')
_PROP_ACT_TIC_RE = re.compile(
    r'(?<![가-힣])([가-힣]{2,5})(?:을|를)?\s*(?:[^.?!,\n]{0,8})(?:조여|조였|돌려|돌렸|접어|접었|문질|쓸었|두드렸|짚었|밀어\s*놓|닦았|만지작)'
)
_BODY_SKIP_TIC = frozenset({
    '손을', '눈을', '고개', '입술', '어깨', '허리', '무릎', '얼굴', '머리', '이마', '눈두덩', '관자놀이', '손등', '손목', '손가락', '팔을', '다리를', '몸을',
})
_ASC_SPATIAL_RE = re.compile(r'모서리|구석|귀퉁이|가장자리|안쪽|바깥|너머|앞쪽|뒤쪽|왼쪽|오른쪽|맞은편|한쪽|끝자락')
_ASC_LOC_PREP_RE = re.compile(r'(?<![가-힣])(?:아래|밑|위|옆|뒤|앞)(?:에서|에다|에|으로|로|의|쪽)(?![가-힣])')
_ASC_STATIVE_PASSIVE_RE = re.compile(
    r'(?<![가-힣])(?:놓여|적혀|걸려|꽂혀|박혀|남아|열려|담겨|쓰여|붙어|매달려|찍혀|깔려|덮여|쌓여|세워져|잠겨|접혀|펼쳐져)\s?있'
)
_ASC_PROP_ACTION_RE = re.compile(
    r'(?<![가-힣])(?:꺼냈|꺼내|꺼낸|내밀|내민|밀어\s?놓|밀었|내려놓|올려놓|집어\s?들|건넸|건네|들어\s?올|쥐여\s?주|움켜쥐)'
)
_ASC_PROG_GO_ISS_RE = re.compile(r'고\s+있(?:었|다|는|던|어|을|으)')
_ASC_SIMILE_RE = re.compile(r'처럼|듯이|마냥|듯한(?![가-힣])')
_ASC_INIT_CONN_RE = re.compile(
    r'^(?:그러나|하지만|그런데|그래서|그러니|그러니까|그러자|그러다|그러다가|그리고|그래도|다만|물론|오히려|결국|게다가|더구나|대신|반면|한편|즉|곧|마침내|이내|문득)\b'
)
_ASC_NOUN_JA = frozenset({
    '남자', '여자', '글자', '의자', '환자', '왕자', '제자', '학자', '기자', '모자', '상자', '과자', '혼자', '저자', '부자', '숫자',
    '손자', '양자', '사자', '원자', '액자', '판자', '유자', '감자', '타자', '이자', '탁자', '전자', '후자', '피자', '가자', '역자',
    '독자', '형제자', '사용자', '배우자', '근로자', '당사자', '대상자', '참여자', '연구자', '관리자', '운전자', '소비자', '피해자',
    '가해자', '희생자', '사망자', '부상자', '고령자', '노동자', '보호자', '신자', '병자', '첩자', '장자', '차자', '선자', '중자', '마자',
})
_ASC_TOK_CLEAN_RE = re.compile(r'^[^가-힣A-Za-z0-9]+|[^가-힣A-Za-z0-9]+$')
BACKROOM_KIT_RE = re.compile(
    r'(?<![가-힣])(?:복도|지하실|지하|철문|선반|상자|모니터|밸브|시멘트|문턱|봉투|카디건)(?=[을를이가은는에의로도만과와\s.,?!“”"\']|$)'
)
EPI_META_RE = re.compile(
    r'(?<![가-힣])(?:깨달|직감|짐작|추측|추론|계산|증명|가설|단서|역산|검증|판독)'
)


def _load_idf44_cached() -> tuple[dict[str, float], float]:
    global _IDF44_CACHE
    if _IDF44_CACHE is not None:
        return _IDF44_CACHE
    idf_p = _GATE_DIR.parents[1] / '03_윤문지침' / '참조통계_익명요약' / 'idf44_anon.json'
    if idf_p.is_file():
        try:
            obj = json.loads(idf_p.read_text(encoding='utf-8'))
            _IDF44_CACHE = (obj.get('idf_df_ge2', {}), float(obj.get('default_idf', 3.8067)))
            return _IDF44_CACHE
        except Exception:
            pass
    _IDF44_CACHE = ({}, 3.8067)
    return _IDF44_CACHE


def _merge_episodes(positions: list[float], min_gap: float = 0.025) -> list[float]:
    if not positions:
        return []
    eps = [positions[0]]
    for x in positions[1:]:
        if x - eps[-1] >= min_gap:
            eps.append(x)
    return eps


def _analyze_concrete_ecology(paras: list[str], total_chars: int, seed: dict | None = None) -> dict:
    idf_map, def_idf = _load_idf44_cached()
    full_txt = '\n\n'.join(paras)
    # 1. Auto-extract character names to exclude from object/detail ecology
    title_c = collections.Counter(_ECO_TITLE_RE.findall(full_txt))
    subj_c = collections.Counter(_ECO_SUBJ_NAME_RE.findall(full_txt))
    dat_c = collections.Counter(_ECO_DATIVE_NAME_RE.findall(full_txt))
    char_names: set[str] = set()
    for nm, cnt in title_c.items():
        if cnt >= 2:
            char_names.add(nm)
    for nm, cnt in subj_c.items():
        if cnt >= 4 or (cnt >= 2 and dat_c.get(nm, 0) >= 1):
            char_names.add(nm)
            if len(nm) == 3:
                char_names.add(nm[1:])
    for nm, cnt in dat_c.items():
        if cnt >= 2:
            char_names.add(nm)
            if len(nm) == 3:
                char_names.add(nm[1:])

    # 2. Extract concrete nouns with IDF >= 2.2
    stem_pos: dict[str, list[float]] = collections.defaultdict(list)
    cum = 0
    denom = max(1, total_chars)
    for ptxt in paras:
        for m in _ECO_PARTICLE_RE.finditer(ptxt):
            st = m.group(1)
            if st.endswith('으') and len(st) >= 3:
                st = st[:-1]
            if len(st) < 2 or st in _ECO_STOP or st in char_names:
                continue
            if re.search(r'(?:하다|되다|있다|없다|같다|했다|됐다|였다|았다|었다|하는|되는|했던|됐던)$', st):
                continue
            idf_v = idf_map.get(st, def_idf)
            if idf_v < 2.2:
                continue
            pos = min(1.0, max(0.0, (cum + m.start()) / denom))
            stem_pos[st].append(pos)
        cum += len(ptxt)

    single_n = 0
    total_fams = 0
    late_q5_n = 0
    recur_gaps: list[float] = []
    gap_bands = {'short_lt12': 0, 'mid_12_35': 0, 'long_ge35': 0}
    for st, pos_list in stem_pos.items():
        eps = _merge_episodes(pos_list, min_gap=0.025)
        if not eps:
            continue
        total_fams += 1
        if len(eps) == 1:
            single_n += 1
        elif 2 <= len(eps) <= 6 and st not in _ECO_ABSTRACT_CONCEPT:
            gaps = [b - a for a, b in zip(eps, eps[1:])]
            if gaps:
                g_avg = sum(gaps) / len(gaps)
                recur_gaps.append(g_avg)
                if g_avg < 0.12:
                    gap_bands['short_lt12'] += 1
                elif g_avg < 0.35:
                    gap_bands['mid_12_35'] += 1
                else:
                    gap_bands['long_ge35'] += 1
        if eps[0] >= 0.80:
            late_q5_n += 1

    single_ep_pct = round(100.0 * single_n / max(1, total_fams), 2) if total_fams else 100.0
    late_q5_pct = round(100.0 * late_q5_n / max(1, total_fams), 2) if total_fams else 0.0
    motif_mean_gap_pct = round(100.0 * (sum(recur_gaps) / len(recur_gaps)), 2) if recur_gaps else 25.0
    motif_gap_cv = round(statistics.pstdev(recur_gaps) / max(0.001, statistics.mean(recur_gaps)), 3) if len(recur_gaps) >= 3 else 0.5
    motif_gap_bands_active = sum(1 for v in gap_bands.values() if v > 0)

    # 3. Optional --seed physical_hubs_k34 early_disguise & spam check
    hub_issues: list[str] = []
    hub_missing_early = 0
    hub_spam_n = 0
    hub_keywords: set[str] = set()
    if isinstance(seed, dict) and isinstance(seed.get('physical_hubs_k34'), list):
        for h in seed['physical_hubs_k34']:
            if not isinstance(h, dict):
                continue
            h_name = str(h.get('name') or h.get('hub') or '')
            h_disg = str(h.get('early_disguise', ''))
            kws = [
                w for w in re.findall(r'[가-힣]{2,5}', h_name)
                if w not in _ECO_STOP and idf_map.get(w, def_idf) >= 2.2
            ]
            hub_keywords.update(kws)
            if not kws:
                continue
            matched_pos: list[float] = []
            for kw in kws:
                if kw in stem_pos:
                    matched_pos.extend(stem_pos[kw])
                else:
                    # substring scan fallback
                    c_acc = 0
                    for ptxt in paras:
                        idx_k = ptxt.find(kw)
                        if idx_k != -1:
                            matched_pos.append(min(1.0, (c_acc + idx_k) / denom))
                        c_acc += len(ptxt)
            matched_pos.sort()
            h_eps = _merge_episodes(matched_pos, min_gap=0.025)
            hid = str(h.get('id', h_name[:12]))
            if h_disg and re.search(r'(?:LIFE|TASK|RELATION|일상|실무)', h_disg, re.I):
                if (not h_eps) or h_eps[0] > 0.35:
                    hub_missing_early += 1
                    fp_txt = f'{round(h_eps[0]*100,1)}%' if h_eps else '미등장'
                    hub_issues.append(f'{hid}({kws[0]}): 전반부 일상 위장 약속 불이행(첫 등장 {fp_txt} > 35%)')
            if len(h_eps) >= 12:
                hub_spam_n += 1
                hub_issues.append(f'{hid}({kws[0]}): 단일 소품 {len(h_eps)}개 에피소드 과밀 도배')

    return {
        'total_fams': total_fams,
        'single_ep_pct': single_ep_pct,
        'late_q5_pct': late_q5_pct,
        'motif_mean_gap_pct': motif_mean_gap_pct,
        'motif_gap_cv': motif_gap_cv,
        'motif_gap_bands': gap_bands,
        'motif_gap_bands_active': motif_gap_bands_active,
        'recur_motif_n': len(recur_gaps),
        'hub_missing_early': hub_missing_early,
        'hub_spam_n': hub_spam_n,
        'hub_issues': hub_issues,
        'hub_keywords': hub_keywords,
    }


def _classify_nar_role(stripped: str) -> str:
    s_sum = len(_ROLE_SUM_RE.findall(stripped)) * 1.6
    s_ref = len(INNER_CUES.findall(stripped)) * 1.3
    s_act = len(_ROLE_ACT_RE.findall(stripped)) * 1.1
    s_des = len(_ROLE_DES_RE.findall(stripped)) * 1.0
    best_v, best_k = max((s_act, 'ACT'), (s_des, 'DES'), (s_ref, 'REF'), (s_sum, 'SUM'))
    return best_k if best_v > 0 else 'DES'


def _find_dial_written_tics(quote_items):
    hits = []
    for pidx, qtxt in quote_items:
        ws = re.findall(r'[가-힣]+|[.,?!…]', qtxt)
        for i, w in enumerate(ws):
            if i >= 1 and w in ('채', '채로') and ws[i - 1]:
                prev = ws[i - 1]
                code = ord(prev[-1]) - 0xAC00
                if 0 <= code < 11172 and code % 28 == 4:
                    if prev in ('한', '두', '세', '네', '몇'):
                        continue
                    hits.append((pidx, f'{prev} {w}', qtxt[:60]))
        for m in DIAL_WRITTEN_TIC_RE.finditer(qtxt):
            hits.append((pidx, m.group(0).strip(), qtxt[:60]))
    return hits


def split_paragraphs(raw: str, strip_short_header: bool = False):
    lines = [ln.strip() for ln in raw.replace('\r\n', '\n').split('\n') if ln.strip()]
    if strip_short_header:
        while lines and (lines[0].startswith('#') or (len(lines[0]) <= 25 and not lines[0].endswith(('.', '?', '!', '”', '"', '’')))):
            lines.pop(0)
    out = []
    for ln in lines:
        if ln.startswith('* ') or ln == '＊':
            if ln.startswith('* '):
                break
            continue
        out.append(ln)
    return out


def split_sentences(para: str):
    parts = [s.strip() for s in SENT_SPLIT_ANY.split(para) if s.strip()]
    return parts if parts else ([para.strip()] if para.strip() else [])


def pick_quote_re(paras: list[str]) -> re.Pattern[str]:
    dq = sum(len(DOUBLE_Q_RE.findall(p)) for p in paras)
    sq = sum(len(SINGLE_Q_RE.findall(p)) for p in paras)
    if dq < 5 and sq >= 10:
        return SINGLE_Q_RE
    return DOUBLE_Q_RE


def analyze_text(raw: str, seed: dict | None = None, strip_short_header: bool = False, profile: str = 'gemini', part_mode: bool = False):
    paras = split_paragraphs(raw, strip_short_header=strip_short_header)
    quote_re = pick_quote_re(paras)

    quote_utts = []
    quote_items = []
    nar_sents = []
    all_sents = []
    nar_para_n = 0
    nar_paras_with_inner = 0
    nar_span_chars = 0
    stage_dir_counts = {k: 0 for k in STAGE_DIR_PATTERNS}
    go_comma_n = 0
    de_comma_n = 0
    myeo_comma_n = 0
    open10_stitch = 0
    abort_end_hits = []
    open15_abort_n = 0
    emo_tail_hits = []
    nar_paras_list = []
    q_para_n = 0
    emb_q_para_n = 0
    pretag_q_para_n = 0
    pure_nar_para_n = 0
    time_open_para_n = 0

    for pidx, ptxt in enumerate(paras, 1):
        qs = quote_re.findall(ptxt)
        quote_utts.extend(qs)
        for qtxt in qs:
            quote_items.append((pidx, qtxt))
        if qs:
            q_para_n += 1
            if len(re.findall(r'[가-힣]', quote_re.sub(' ', ptxt))) >= 4:
                emb_q_para_n += 1
            m_first_q = quote_re.search(ptxt)
            if m_first_q and m_first_q.start() > 0:
                pre_txt = ptxt[:m_first_q.start()]
                if re.search(r'[가-힣]{2,}[^“"]*[.?!…]\s*$', pre_txt):
                    pretag_q_para_n += 1
        else:
            pure_nar_para_n += 1
            if TIME_OPEN_DIARY_RE.search(ptxt):
                time_open_para_n += 1

        stripped_raw = quote_re.sub('', ptxt)
        stripped = quote_re.sub(' ', ptxt).strip()
        is_doc_block = bool(DOC_QUOTE_LINE_RE.match(ptxt.strip())) or (ptxt.strip().startswith(('「', '『')) and ptxt.strip().endswith(('」', '』')))
        if stripped and not is_doc_block:
            nar_para_n += 1
            nar_paras_list.append((pidx, stripped))
            nar_span_chars += len(stripped_raw)
            for sk, rx in STAGE_DIR_PATTERNS.items():
                stage_dir_counts[sk] += len(rx.findall(stripped_raw))
            if INNER_CUES.search(stripped):
                nar_paras_with_inner += 1
            if PARA_EMO_TAIL_RE.search(stripped):
                emo_tail_hits.append((pidx, stripped[-45:]))
            p_nar_sents = []
            for s in SENT_SPLIT_NAR.split(stripped):
                s = s.strip()
                if len(s) >= 2:
                    p_nar_sents.append(s)
                    nar_sents.append((pidx, s))
                    g = len(GO_COMMA.findall(s))
                    d = len(DE_COMMA.findall(s))
                    m = len(MYEO_COMMA.findall(s))
                    go_comma_n += g
                    de_comma_n += d
                    myeo_comma_n += m
                    if pidx <= 10:
                        open10_stitch += (g + d + m)
            if len(p_nar_sents) >= 2 and PARA_ABORT_END_RE.search(p_nar_sents[-1]):
                abort_end_hits.append((pidx, p_nar_sents[-1]))
                if pidx <= 15:
                    open15_abort_n += 1

        for s in split_sentences(ptxt):
            all_sents.append((pidx, s, bool(quote_re.search(s))))

    nar_lens = [len(s) for _, s in nar_sents]
    if len(nar_lens) > 1:
        nar_mean = statistics.mean(nar_lens)
        nar_cv = statistics.stdev(nar_lens) / nar_mean if nar_mean else 0.0
    else:
        nar_mean, nar_cv = 0.0, 0.0

    # Dialogue register symmetry check (v65 fixed: mutually exclusive POLITE[해요+합쇼] vs PLAIN[반말])
    utt_regs = [_classify_utt_register(u) for u in quote_utts]
    polite_q = sum(1 for r in utt_regs if r == 'POLITE')
    plain_q = sum(1 for r in utt_regs if r == 'PLAIN')
    asym_polite_lock = (
        len(quote_utts) >= 10
        and polite_q >= 8
        and plain_q >= 8
        and min(polite_q, plain_q) / max(1, len(quote_utts)) >= 0.30
    )
    alt_polite_plain = 0
    for r1, r2 in zip(utt_regs, utt_regs[1:]):
        if (r1 == 'POLITE' and r2 == 'PLAIN') or (r1 == 'PLAIN' and r2 == 'POLITE'):
            alt_polite_plain += 1
    alt_ratio = round(alt_polite_plain / max(1, len(quote_utts) - 1), 3) if len(quote_utts) > 1 else 0.0

    # Question (Q) -> Immediate Direct Answer heuristic (overall + mid-story 25~85%)
    total_chars = sum(len(p) for p in paras)
    para_pcts = []
    cum_p = 0
    for ptxt in paras:
        para_pcts.append(cum_p / max(1, total_chars))
        cum_p += len(ptxt)

    q_events = 0
    q_direct_hits = 0
    mid_q_events = 0
    mid_q_direct_hits = 0
    for idx, ptxt in enumerate(paras):
        if '?' not in ptxt:
            continue
        is_quoted_p = bool(quote_re.search(ptxt))
        is_short_unquoted_q = (not is_quoted_p) and len(ptxt) <= 90 and ptxt.endswith('?')
        if not (is_quoted_p or is_short_unquoted_q):
            continue
        nxt1 = paras[idx + 1] if idx + 1 < len(paras) else ''
        if not is_quoted_p and not nxt1:
            continue
        q_events += 1
        in_mid = 0.25 <= para_pcts[idx] < 0.85
        if in_mid:
            mid_q_events += 1
        is_dir = False
        qm_obj = quote_re.search(nxt1)
        if qm_obj:
            q_match = qm_obj.group(0)
            if '?' in q_match and len(q_match) <= 60 and not DIRECT_YESNO.search(q_match):
                is_dir = False
            elif DIRECT_YESNO.search(q_match) or EXPLAIN_ANSWER.search(q_match):
                is_dir = True
            elif is_quoted_p and (nxt1.startswith(('“', '"', '‘')) or qm_obj.start() <= 60):
                if not any(k in q_match for k in ('모르', '글쎄', '아닌데', '무슨', '왜요', '글쎄요')):
                    is_dir = True
        if is_dir:
            q_direct_hits += 1
            if in_mid:
                mid_q_direct_hits += 1

    q_dir_pct = round(q_direct_hits / q_events * 100, 1) if q_events else 0.0
    mid_q_dir_pct = round(mid_q_direct_hits / mid_q_events * 100, 1) if mid_q_events else 0.0

    # Max consecutive institutional / procedural sentences
    max_inst_run = 0
    cur_run = 0
    inst_run_paras = []
    for pidx, s, _ in all_sents:
        if INST_TERMS.search(s):
            cur_run += 1
            if cur_run > max_inst_run:
                max_inst_run = cur_run
            if cur_run >= 3 and pidx not in inst_run_paras:
                inst_run_paras.append(pidx)
        else:
            cur_run = 0

    tell_hits = []
    for pidx, s in nar_sents:
        for pat in TELL_PATTERNS:
            if pat.search(s):
                tell_hits.append((pidx, s[:60]))
                break
    tell_per10k = round(len(tell_hits) / max(1, total_chars) * 10000, 2)

    inner_para_pct = round(nar_paras_with_inner / max(1, nar_para_n) * 100, 1)
    nar_s_cnt = max(1, len(nar_sents))
    go_comma_pct = round(go_comma_n / nar_s_cnt * 100, 1)
    de_comma_pct = round(de_comma_n / nar_s_cnt * 100, 1)
    tot_stitch_pct = round((go_comma_n + de_comma_n + myeo_comma_n) / nar_s_cnt * 100, 1)

    nar_le20_pct = round(sum(1 for l in nar_lens if l <= 20) / nar_s_cnt * 100, 1) if nar_lens else 0.0
    nar_gt50_pct = round(sum(1 for l in nar_lens if l > 50) / nar_s_cnt * 100, 1) if nar_lens else 0.0
    nar_mid_25_48_pct = round(sum(1 for l in nar_lens if 25 <= l <= 48) / nar_s_cnt * 100, 1) if nar_lens else 0.0
    emb_quote_para_pct = round(emb_q_para_n / max(1, q_para_n) * 100, 1) if q_para_n else 0.0
    q_tot_5 = [0, 0, 0, 0, 0]
    q_inn_5 = [0, 0, 0, 0, 0]
    for pidx_q5, stripped_q5 in nar_paras_list:
        qi5 = min(4, int(para_pcts[pidx_q5 - 1] * 5))
        q_tot_5[qi5] += 1
        if INNER_CUES.search(stripped_q5):
            q_inn_5[qi5] += 1
    quintile_inner_para_pct = [
        round(100.0 * q_inn_5[i] / max(1, q_tot_5[i]), 1) if q_tot_5[i] else 0.0
        for i in range(5)
    ]
    abort_end_n = len(abort_end_hits)
    abort_end_pct = round(abort_end_n / max(1, nar_para_n) * 100, 1)
    d_only_para_n = len(paras) - nar_para_n
    d_only_para_pct = round(d_only_para_n / max(1, len(paras)) * 100, 1)
    calc_tic_n = sum(len(CALC_TIC_RE.findall(s)) for _, s in nar_sents)
    calc_tic_per10k = round(calc_tic_n / max(1, total_chars) * 10000, 2)

    stage_dir_n = sum(stage_dir_counts.values())
    stage_dir_10k = round(stage_dir_n / max(1, nar_span_chars) * 10000, 2)
    somatic_calque_tic_n = sum(len(SOMATIC_CALQUE_TIC_RE.findall(p)) for p in paras)
    somatic_calque_tic_10k = round(somatic_calque_tic_n / max(1, total_chars) * 10000, 2)

    digit_year_tic_hits = []
    j3_spec_hits = []
    emo_fix_paras = []
    prop_emo_positions = {k: [] for k in PROP_CLUSTER_SYNONYMS}
    cal_stamp_hits = []
    cal_header_hits = []
    abs_verb_hits = []

    for pidx, ptxt in enumerate(paras, 1):
        for m in DIGIT_YEAR_TIC_RE.finditer(ptxt):
            digit_year_tic_hits.append((pidx, m.group(0)))
        for m in J3_SPEC_RE.finditer(ptxt):
            j3_spec_hits.append((pidx, m.group(0)))
        st_nar = quote_re.sub(' ', ptxt).strip()
        if st_nar:
            for m in ABS_VERB_TIC.finditer(st_nar):
                abs_verb_hits.append((pidx, m.group(0)))
            first_s = SENT_SPLIT_NAR.split(st_nar)[0].strip()
            if CAL_STAMP_OPENER_RE.search(first_s):
                cal_stamp_hits.append((pidx, first_s[:45]))
            if CAL_HEADER_RE.search(first_s):
                cal_header_hits.append((pidx, first_s[:45]))
            if len(st_nar) >= 15 and EMO_FIXATION_RE.search(st_nar):
                emo_fix_paras.append(pidx)
                for cname, syns in PROP_CLUSTER_SYNONYMS.items():
                    if any(sw in st_nar for sw in syns):
                        prop_emo_positions[cname].append(pidx)

    # New v63 metrics
    app_counts = {}
    app_positions = {}
    for k, rx in APPRAISAL_CLUSTERS.items():
        pos = [pidx for pidx, txt in nar_paras_list if rx.search(txt)]
        app_counts[k] = len(pos)
        app_positions[k] = pos
    top_app_name = max(app_counts, key=app_counts.get) if app_counts else 'NONE'
    top_app_n = app_counts.get(top_app_name, 0)
    top_app_10k = round(top_app_n / max(1, total_chars) * 10000, 2)
    top_app_w25 = max((sum(1 for b in app_positions[top_app_name] if a <= b < a + 25) for a in app_positions.get(top_app_name, [])), default=0)

    para_emo_tail_n = len(emo_tail_hits)
    para_emo_tail_pct = round(100.0 * para_emo_tail_n / max(1, nar_para_n), 2)

    not_ab_nar_n = sum(len(NOT_A_BUT_B_NAR.findall(txt)) for _, txt in nar_paras_list)
    not_ab_nar_10k = round(not_ab_nar_n / max(1, total_chars) * 10000, 2)
    dial_hedge_hits = [(pidx, qtxt[:60]) for pidx, qtxt in quote_items if NOT_A_BUT_B_DIAL.search(qtxt)]
    dial_hedge_n = len(dial_hedge_hits)

    # New v64 dialogue naturalness metrics (short-form '안 V' over-reliance & clipped '~고.' endings)
    q_cnt_safe = max(1, len(quote_utts))
    dial_short_an_n = sum(len(DIAL_SHORT_AN_RE.findall(q)) for q in quote_utts)
    dial_short_an_100q = round(dial_short_an_n / q_cnt_safe * 100, 1) if quote_utts else 0.0
    dial_multi_an_n = sum(1 for q in quote_utts if len(DIAL_SHORT_AN_RE.findall(q)) >= 2)
    dial_multi_an_pct = round(dial_multi_an_n / q_cnt_safe * 100, 1) if quote_utts else 0.0
    dial_clip_go_n = sum(1 for q in quote_utts if DIAL_CLIP_GO_RE.search(q.strip()))
    dial_clip_go_pct = round(dial_clip_go_n / q_cnt_safe * 100, 1) if quote_utts else 0.0

    # v65 dialogue naturalness & em-dash metrics (110 human + 90 AI calibrated; scan body paras so markdown '---' dividers do not false-trigger)
    _body_for_dash = '\n'.join(paras)
    em_dash_n = len(EM_DASH_RE.findall(_body_for_dash))
    em_dash_spaced_n = len(EM_DASH_SPACED_RE.findall(_body_for_dash))
    pol_s_n = 0
    hapsho_s_n = 0
    ban_s_n = 0
    ban_true_a_n = 0
    ban_jima_n = 0
    gnomic_bare_an_n = 0
    gnomic_pred_bare_n = 0
    gnomic_pred_hits = []
    telegraphic_frag_n = 0
    haeyo_hae_clash_hits = []
    for q in quote_utts:
        q_inner = q.strip('“”"\' ')
        if _has_single_utt_register_clash(q_inner):
            haeyo_hae_clash_hits.append(q_inner[:72])
        if len(q_inner) <= 6 and q_inner.endswith('.'):
            telegraphic_frag_n += 1
        for qs in re.split(r'(?<=[.!?…])\s+', q_inner):
            qs = qs.strip()
            if len(qs) < 2:
                continue
            if _is_gnomic_bare_an(qs):
                gnomic_bare_an_n += 1
            if _is_gnomic_pred_bare(qs):
                gnomic_pred_bare_n += 1
                gnomic_pred_hits.append(qs[:64])
            if _is_hapsho_utt(qs):
                pol_s_n += 1
                hapsho_s_n += 1
            elif re.search(r'(?:요|죠)[.!?…]*$', qs):
                pol_s_n += 1
            else:
                ban_s_n += 1
                if qs.endswith('.'):
                    if re.search(r'지\s*마\.$', qs):
                        ban_jima_n += 1
                        ban_true_a_n += 1
                    elif not re.search(r'(?:잖아|거잖아|이잖아|구나|더라|다|마라|라)\.$', qs):
                        m_ch = re.search(r'([가-힣])\.$', qs)
                        if m_ch:
                            code = ord(m_ch.group(1)) - 0xAC00
                            if 0 <= code < 11172 and (code % 28 == 0) and _VOWELS[(code % 588) // 28] == 'ㅏ':
                                ban_true_a_n += 1
    dial_hapsho_of_polite_pct = round(hapsho_s_n / pol_s_n * 100, 1) if pol_s_n >= 10 else 0.0
    dial_ban_true_a_pct = round(ban_true_a_n / ban_s_n * 100, 1) if ban_s_n >= 10 else 0.0
    dial_ban_jima_pct = round(ban_jima_n / ban_s_n * 100, 1) if ban_s_n >= 10 else 0.0
    telegraphic_frag_pct = round(telegraphic_frag_n / max(1, len(quote_utts)) * 100, 1) if quote_utts else 0.0

    # v67 model-adaptive metrics: inline dialogue beats, Claude numeral/calque, GPT C_choke & imuro welds
    inline_dialogue_n = sum(1 for p in paras if INLINE_DIALOGUE_BEAT_RE.search(p))
    claude_numeral_calque_n = sum(len(CLAUDE_NUMERAL_CALQUE_RE.findall(p)) for p in paras)
    nar_only_all = [s for _, s in nar_sents]
    imuro_weld_n = sum(len(IMURO_WELD_RE.findall(s)) for s in nar_only_all)
    nar_chars_total = max(1, sum(len(s) for s in nar_only_all))
    nar_comma_per1k = sum(s.count(',') for s in nar_only_all) / (nar_chars_total / 1000.0)
    clause3_pct_v67 = (100.0 * sum(1 for s in nar_only_all if (_clause_links_v67(s) + 1) >= 3) / max(1, len(nar_only_all))) if nar_only_all else 0.0
    c_choke = round(clause3_pct_v67 / max(0.5, nar_comma_per1k), 2)

    # v69 GPT/Codex Korean naturalness metrics (subject-open repetition, circumlocutions, connectives, opening tense mix, dialogue floor)
    gpt_subj_open_n = sum(1 for s in nar_only_all if GPT_SUBJ_OPEN_RE.match(s))
    gpt_subj_open_pct = round(100.0 * gpt_subj_open_n / max(1, len(nar_only_all)), 1) if nar_only_all else 0.0
    gpt_adj_pairs = 0
    gpt_adj_both_subj = 0
    gpt_open8_past_n = 0
    gpt_open8_pres_raw_n = 0
    for pidx, stripped in nar_paras_list:
        ps = [s.strip() for s in SENT_SPLIT_NAR.split(stripped) if len(s.strip()) >= 2]
        prev_has_subj = None
        for idx_s, s in enumerate(ps):
            if pidx <= 8:
                if GPT_PAST_END_RE.search(s):
                    gpt_open8_past_n += 1
                elif GPT_PRES_END_RE.search(s):
                    gpt_open8_pres_raw_n += 1
            cur_has_subj = bool(GPT_SUBJ_OPEN_RE.match(s))
            if idx_s > 0:
                gpt_adj_pairs += 1
                if prev_has_subj and cur_has_subj:
                    gpt_adj_both_subj += 1
            prev_has_subj = cur_has_subj
    gpt_adj_subj_pct = round(100.0 * gpt_adj_both_subj / max(1, gpt_adj_pairs), 1) if gpt_adj_pairs else 0.0
    gpt_open8_pres_n = gpt_open8_pres_raw_n if gpt_open8_past_n >= 4 else 0

    nar_joined_v69 = '\n'.join(nar_only_all)
    gpt_saram_n = sum(1 for m in GPT_REL_SARAM_RE.finditer(nar_joined_v69) if _is_gpt_adnom_saram(m.group(1)))
    gpt_de_n = len(GPT_NEUNDE_LOC_RE.findall(nar_joined_v69))
    gpt_saram_10k = round(10000.0 * gpt_saram_n / max(1, total_chars), 2)
    gpt_de_10k = round(10000.0 * gpt_de_n / max(1, total_chars), 2)
    gpt_saram_de_10k = round(10000.0 * (gpt_saram_n + gpt_de_n) / max(1, total_chars), 2)
    gpt_conn_n = len(GPT_CONN_RE.findall(nar_joined_v69))
    gpt_conn_100s = round(100.0 * gpt_conn_n / max(1, len(nar_only_all)), 2) if nar_only_all else 0.0
    gpt_dial_chars = sum(len(q) for q in quote_utts)
    gpt_dial_pct = round(100.0 * gpt_dial_chars / max(1, total_chars), 1)
    gpt_mt_dial_blocks = 0
    _run_q = 0
    for ptxt in paras:
        if quote_re.search(ptxt):
            _run_q += 1
        elif len(ptxt) <= 45 and _run_q > 0:
            pass
        else:
            if _run_q >= 2:
                gpt_mt_dial_blocks += 1
            _run_q = 0
    if _run_q >= 2:
        gpt_mt_dial_blocks += 1

    # Climax 75~95% window inspection (scan BOTH quotes and indirect speech relays!)
    clim_chars = 0
    clim_q_chars = 0
    clim_retro_hits = []
    for idx, ptxt in enumerate(paras):
        if 0.75 <= para_pcts[idx] < 0.95:
            clim_chars += len(ptxt)
            p_had_hit = False
            for qtxt in quote_re.findall(ptxt):
                clim_q_chars += len(qtxt)
                if RETRO_CONFESS_Q.search(qtxt):
                    clim_retro_hits.append((idx + 1, qtxt[:60]))
                    p_had_hit = True
            if not p_had_hit:
                nar_cl = quote_re.sub(' ', ptxt)
                for s_cl in SENT_SPLIT_NAR.split(nar_cl):
                    s_cl = s_cl.strip()
                    if len(s_cl) >= 12 and RETRO_CONFESS_Q.search(s_cl) and re.search(r'(?:다고|라고|라는\s*말이|라는\s*얘기|말했|털어놓|고백했|밝혔|전했|덧붙였)', s_cl):
                        clim_retro_hits.append((idx + 1, '[간접중계] ' + s_cl[:55]))
                        break
    clim_q_pct = round(100.0 * clim_q_chars / max(1, clim_chars), 1)
    clim_retro_n = len(clim_retro_hits)

    digit_year_tic_n = len(digit_year_tic_hits)
    j3_spec_n = len(j3_spec_hits)
    j3_spec_10k = round(j3_spec_n / max(1, total_chars) * 10000, 2)
    dial_written_tic_hits = _find_dial_written_tics(quote_items)
    dial_written_tic_n = len(dial_written_tic_hits)

    emo_fix_para_n = len(emo_fix_paras)
    top_prop_name = 'NONE'
    top_prop_emo_n = 0
    top_prop_w20 = 0
    for cname, pos_list in prop_emo_positions.items():
        cnt = len(pos_list)
        w20 = max((sum(1 for b in pos_list if a <= b < a + 20) for a in pos_list), default=0)
        if (cnt, w20) > (top_prop_emo_n, top_prop_w20):
            top_prop_name = cname
            top_prop_emo_n = cnt
            top_prop_w20 = w20
    top_prop_emo_pct = round(top_prop_emo_n / max(1, emo_fix_para_n) * 100, 1) if emo_fix_para_n else 0.0
    top_prop_emo_10k = round(top_prop_emo_n / max(1, total_chars) * 10000, 2)

    cal_stamp_n = len(cal_stamp_hits)
    cal_header_n = len(cal_header_hits)

    # Optional seed verification (v63 and legacy v63_proto)
    seed_metrics = None
    seed_errs = []
    seed_length_warn = None
    if seed is not None:
        m_units = seed.get('macro_units', []) if isinstance(seed.get('macro_units'), list) else []
        c_edges = seed.get('causal_edges', []) if isinstance(seed.get('causal_edges'), list) else []
        p_turns = seed.get('present_irreversible_turns', []) if isinstance(seed.get('present_irreversible_turns'), list) else []
        beats_min = seed.get('planned_progression_beats_min')
        if beats_min is None and isinstance(seed.get('state_change_beats'), list):
            beats_min = len(seed['state_change_beats'])
        beats_min = beats_min or 0
        stake = str(seed.get('present_stake', '')).strip()
        past_tiers = int(seed.get('multistage_past_catastrophe_tiers', 0) or 0)
        t_chars = seed.get('target_body_chars')
        ref_L = 17500
        if isinstance(t_chars, list) and len(t_chars) == 2:
            l_min, l_max = int(t_chars[0]), int(t_chars[1])
            ref_L = round((l_min + l_max) / 2.0)
            if (not part_mode) and (total_chars < l_min or total_chars > l_max):
                gap = (l_min - total_chars) if total_chars < l_min else (total_chars - l_max)
                lvl = 'FAIL' if gap >= 1000 else 'WARN'
                seed_length_warn = {'code': 'SEED_LENGTH_MISMATCH', 'level': lvl, 'detail': f'본문 분량 {total_chars}자 != 의도명세 목표 [{l_min}, {l_max}]'}
        x = max(0.3, ref_L / 10000.0)
        k = max(3.0, ref_L / 1000.0)
        req_macro_min = max(3, math.floor(4.20 * (x ** 0.72)))
        req_turn_min = max(1, math.floor(2.10 * (x ** 0.65)))
        req_beats_min = max(3, math.floor(0.85 * k))

        in_mode = str(seed.get('input_mode', 'SEED_OPEN')).strip() or 'SEED_OPEN'
        traj_eng = str(seed.get('trajectory_engine', 'E1_DECISION_FLIP')).strip() or 'E1_DECISION_FLIP'
        is_plot_given = (in_mode == 'PLOT_GIVEN')
        is_drift_or_horizon = traj_eng in ('E2_CONTINGENT_DRIFT', 'E3_HORIZON_SHIFT')
        eff_turn_min = max(1, math.floor(0.65 * req_turn_min)) if is_drift_or_horizon else req_turn_min

        n_macro = len(m_units)
        e_causal = len(c_edges)
        c_ratio = round(e_causal / max(1, n_macro), 3) if n_macro else 0.0
        n_pres = len(p_turns)
        seed_metrics = {
            'input_mode': in_mode,
            'trajectory_engine': traj_eng,
            'target_body_chars': t_chars,
            'N_macro': n_macro,
            'E_causal': e_causal,
            'C_ratio': c_ratio,
            'N_present_turn': n_pres,
            'planned_progression_beats_min': beats_min,
            'length_scaled_floors': {
                'req_macro_min': req_macro_min,
                'req_turn_min': eff_turn_min,
                'req_beats_min': req_beats_min,
                'd0_core_max_cap': cb.compute_d0_core_max_cap(ref_L),
            },
        }
        if not is_plot_given:
            if n_macro < req_macro_min:
                seed_errs.append(f'N_macro={n_macro} < {req_macro_min}')
            if n_macro == 0 or c_ratio < 0.85:
                seed_errs.append(f'C_ratio={c_ratio} < 0.85')
            if not (n_pres >= eff_turn_min or (past_tiers >= 3 and n_pres >= 1)):
                seed_errs.append(f'N_present_turn={n_pres} < {eff_turn_min}')
            if not isinstance(beats_min, int) or beats_min < req_beats_min:
                seed_errs.append(f'planned_progression_beats_min={beats_min} < {req_beats_min}')
        if len(stake) < 15:
            seed_errs.append('present_stake 1줄 명세 부족')

        ver_str = str(seed.get('version', ''))
        is_v64 = ver_str.startswith(('v64', 'v65', 'v66', 'v67', 'v68', 'v69'))
        is_v63 = (ver_str.startswith('v63') and ('proto' not in ver_str)) or is_v64
        if is_v63 or ver_str.startswith('v63_proto Rev 6') or ver_str.startswith('v63_proto Rev 7'):
            f_role = str(seed.get('focalizer_role', '')).strip()
            inst_prompt = bool(seed.get('institutional_domain_prompt', False))
            r_mode = str(seed.get('research_mode', '')).strip()
            flaw = str(seed.get('focalizer_stake_or_bias') or seed.get('narrator_flaw') or '').strip()
            mid_rev = str(seed.get('midpoint_reversal', '')).strip()
            if traj_eng == 'E2_CONTINGENT_DRIFT':
                mid_rev = str(seed.get('cumulative_drift_arc') or mid_rev).strip()
            elif traj_eng == 'E3_HORIZON_SHIFT':
                mid_rev = str(seed.get('horizon_shift_axis') or mid_rev).strip()
            if not f_role:
                seed_errs.append('필수 focalizer_role(V5_2~V5_5 권장) 누락')
            elif f_role == 'V5_1' and not inst_prompt:
                seed_errs.append('V5_1 디폴트 제한 위반 — 당사자·연루자(V5_2~V5_5) 권장')
            if len(flaw) < 15:
                seed_errs.append('필수 focalizer_stake_or_bias(또는 narrator_flaw) 명세 부족')
            if r_mode not in ('R_backdrop', 'R_engine'):
                seed_errs.append('필수 research_mode(R_backdrop | R_engine) 누락')
            if len(mid_rev) < 15:
                seed_errs.append('필수 midpoint_reversal(E2: cumulative_drift_arc / E3: horizon_shift_axis) 명세 부족')
            if (not inst_prompt) and (not is_plot_given):
                t_human_n = sum(1 for t in p_turns if isinstance(t, dict) and t.get('kind') == 'human')
                req_human_min = 1 if is_drift_or_horizon else min(2, req_turn_min)
                if t_human_n < req_human_min:
                    seed_errs.append(f'T_human={t_human_n} < {req_human_min}')
                seed_metrics['T_human'] = t_human_n

        if is_v63 or ver_str.startswith('v63_proto Rev 7'):
            r_dom = str(seed.get('relationship_domain', '')).strip()
            if r_dom not in cb.REL_DOMAINS:
                seed_errs.append('필수 relationship_domain(D1~D5) 누락')
            mc = seed.get('macro_coupling') if isinstance(seed.get('macro_coupling'), dict) else {}
            orth = mc.get('orthogonal_axes') if isinstance(mc.get('orthogonal_axes'), list) else []
            if not is_plot_given:
                if not mc.get('primary_engine') or not mc.get('secondary_engine') or not mc.get('coupling_mode'):
                    seed_errs.append('필수 macro_coupling 누락')
                if len([a for a in orth if len(str(a).strip()) >= 15]) < 2:
                    seed_errs.append('필수 orthogonal_axes(>=2) 부족 — Rank>=2 필요')
            c3d = seed.get('character_3d') if isinstance(seed.get('character_3d'), dict) else {}
            comp_d = c3d.get('competing_desires') if isinstance(c3d.get('competing_desires'), list) else []
            if len([x for x in comp_d if len(str(x).strip()) >= 10]) < 2:
                seed_errs.append('character_3d.competing_desires(>=2) 부족')
            if len(str(c3d.get('shared_warmth_and_thorn', '')).strip()) < 15:
                seed_errs.append('character_3d.shared_warmth_and_thorn 누락')
            c_auto = c3d.get('counterpart_autonomy')
            has_c_auto = (
                (isinstance(c_auto, list) and any(len(str(x).strip()) >= 15 for x in c_auto))
                or (isinstance(c_auto, dict) and any(len(str(v).strip()) >= 15 for v in c_auto.values()))
                or (isinstance(c_auto, str) and len(c_auto.strip()) >= 15)
            )
            if not has_c_auto:
                seed_errs.append('character_3d.counterpart_autonomy 누락')
            edp = seed.get('emotion_distance_plan') if isinstance(seed.get('emotion_distance_plan'), dict) else {}
            d0_max = edp.get('d0_core_max')
            d0_cap = cb.compute_d0_core_max_cap(ref_L)
            d1_srcs = edp.get('d1_relational_sources') if isinstance(edp.get('d1_relational_sources'), list) else []
            d2_ancs = edp.get('d2_peripheral_anchors') if isinstance(edp.get('d2_peripheral_anchors'), list) else []
            if not isinstance(d0_max, int) or d0_max > d0_cap:
                seed_errs.append(f'emotion_distance_plan.d0_core_max(<={d0_cap}, {ref_L:,}자 기준) 누락/초과')
            if len(d1_srcs) < 3:
                seed_errs.append('emotion_distance_plan.d1_relational_sources(>=3종) 부족')
            if len(d2_ancs) < 2:
                seed_errs.append('emotion_distance_plan.d2_peripheral_anchors(>=2종) 부족')
            seed_metrics['rank'] = len(orth)
            seed_metrics['relationship_domain'] = r_dom

        if is_v63:
            v63_errs, v63_meta = cb.validate_v63_seed_fields(seed, ref_L, req_beats_min)
            seed_errs.extend(v63_errs)
            seed_metrics['v63_meta'] = v63_meta

    # v68 non-linear length scale factor for absolute count thresholds (== 1.0 for ALL short stories <= 25,000 chars!)
    len_scale = 1.0 if total_chars <= 25000 else max(1.0, (total_chars / 20000.0) ** 0.72)
    somatic_n_fail = 9 if len_scale == 1.0 else math.ceil(9 * len_scale)
    somatic_n_warn = 6 if len_scale == 1.0 else math.ceil(6 * len_scale)
    dial_written_fail = 4 if len_scale == 1.0 else math.ceil(4 * len_scale)
    dial_written_warn = 2 if len_scale == 1.0 else math.ceil(2 * len_scale)
    cal_stamp_fail = 2 if len_scale == 1.0 else math.ceil(2 * len_scale)
    cal_header_fail = 3 if len_scale == 1.0 else math.ceil(3 * len_scale)
    clim_retro_fail = 3 if len_scale == 1.0 else math.ceil(3 * len_scale)
    dial_hedge_fail = 3 if len_scale == 1.0 else math.ceil(3 * len_scale)
    dial_hedge_warn = 2 if len_scale == 1.0 else math.ceil(2 * len_scale)
    abs_verb_fail = 2 if len_scale == 1.0 else math.ceil(2 * len_scale)
    gnomic_an_warn = 2 if len_scale == 1.0 else math.ceil(2 * len_scale)
    imuro_fail = 9 if len_scale == 1.0 else math.ceil(9 * len_scale)
    imuro_warn = 4 if len_scale == 1.0 else math.ceil(4 * len_scale)
    haeyo_hae_clash_n = len(haeyo_hae_clash_hits)
    reg_clash_warn = 2 if len_scale == 1.0 else math.ceil(2 * len_scale)

    flags = []
    if seed_errs:
        flags.append({'code': 'SEED_COMPLEXITY_FAIL', 'level': 'FAIL', 'detail': '서사 씨앗 기준 미달: ' + '; '.join(seed_errs)})
    if seed_length_warn:
        flags.append(seed_length_warn)
    if max_inst_run >= 4:
        flags.append({'code': 'INST_CONSEC_GT3', 'level': 'WARN', 'detail': f'제도/절차 연속 문장 최대 {max_inst_run}문장 (문단 {inst_run_paras})'})
    q_fail_thr = 72.0
    q_warn_thr = 65.0
    if q_events >= 12 and q_dir_pct >= q_fail_thr:
        flags.append({'code': 'Q_TO_A_DIR_OVERFIT', 'level': 'FAIL', 'detail': f'질문 뒤 직접답변 추정치 {q_dir_pct}% ({q_direct_hits}/{q_events}) >= {q_fail_thr}% (중반={mid_q_dir_pct}%)'})
    elif q_events >= 12 and q_dir_pct >= q_warn_thr:
        flags.append({'code': 'Q_TO_A_DIR_HIGH', 'level': 'WARN', 'detail': f'질문 뒤 직접답변 추정치 {q_dir_pct}% ({q_direct_hits}/{q_events}) >= {q_warn_thr}% (중반={mid_q_dir_pct}%)'})
    asym_alt_thr = 0.58 if haeyo_hae_clash_n == 0 else 0.35
    if asym_polite_lock and alt_ratio >= asym_alt_thr:
        flags.append({'code': 'ASYM_POLITE_LOCK', 'level': 'WARN', 'detail': f'비대칭 해요체-해체 교차율 {alt_ratio} >= {asym_alt_thr} 점검 권장 (자연스러운 선후배·세대 비대칭 화계는 유지하되 단일 화자 화계 혼선 점검)'})
    tell_warn_thr = 4.0
    if tell_per10k >= tell_warn_thr:
        flags.append({'code': 'TELL_EXPLANATORY_HIGH', 'level': 'WARN', 'detail': f'직접 해설(Tell) 단서 밀도 {tell_per10k}/10k ({len(tell_hits)}건)'})
    if nar_cv < 0.38 and len(nar_lens) >= 20:
        flags.append({'code': 'NAR_CV_LOW', 'level': 'FAIL', 'detail': f'서술 문장 길이 변이계수 NAR cv={nar_cv:.3f} < 0.38 (110편 기성 최소 0.386)'})
    elif nar_cv < 0.43 and len(nar_lens) >= 20:
        flags.append({'code': 'NAR_CV_LOW_WARN', 'level': 'WARN', 'detail': f'서술 문장 길이 변이계수 NAR cv={nar_cv:.3f} < 0.43 (110편 p10=0.458)'})
    _in_arch_seed = (seed or {}).get('inner_architecture') if isinstance((seed or {}).get('inner_architecture'), dict) else {}
    _is_deliberate_external = str(_in_arch_seed.get('mode', '')).strip().upper() == 'DELIBERATE_EXTERNAL'
    if (not _is_deliberate_external) and nar_para_n >= 20 and inner_para_pct < 15.0:
        flags.append({'code': 'INTERIOR_COLLAPSE', 'level': 'FAIL', 'detail': f'서술 내면 단서 문단 비율 {inner_para_pct}% ({nar_paras_with_inner}/{nar_para_n}) < 15.0% (110편 기성 p10=19.0%)'})
    elif (not _is_deliberate_external) and nar_para_n >= 20 and inner_para_pct < 20.0:
        flags.append({'code': 'INTERIOR_LOW', 'level': 'WARN', 'detail': f'서술 내면 단서 문단 비율 {inner_para_pct}% < 20.0%'})
    if total_chars >= 5000 and stage_dir_10k >= 70.0:
        flags.append({'code': 'STAGE_DIR_CLUTTER_FAIL', 'level': 'FAIL', 'detail': f'무대지문 5종 합산 밀도 {stage_dir_10k}/10k >= 70.0 (110편 기성 최대 69.14)'})
    elif total_chars >= 5000 and stage_dir_10k >= 52.0:
        flags.append({'code': 'STAGE_DIR_CLUTTER_WARN', 'level': 'WARN', 'detail': f'무대지문 5종 합산 밀도 {stage_dir_10k}/10k >= 52.0 (110편 기성 p90=43.16)'})
    if total_chars >= 5000 and (somatic_calque_tic_10k >= 5.5 or somatic_calque_tic_n >= somatic_n_fail):
        flags.append({'code': 'SOMATIC_CALQUE_TIC_FAIL', 'level': 'FAIL', 'detail': f'신체·직역투 클리셰 {somatic_calque_tic_n}회 ({somatic_calque_tic_10k}/10k) 과밀'})
    elif total_chars >= 5000 and (somatic_calque_tic_10k >= 3.5 or somatic_calque_tic_n >= somatic_n_warn):
        flags.append({'code': 'SOMATIC_CALQUE_TIC_WARN', 'level': 'WARN', 'detail': f'신체·직역투 클리셰 {somatic_calque_tic_n}회 ({somatic_calque_tic_10k}/10k) 주의'})
    if go_comma_pct >= 13.5 or tot_stitch_pct >= 18.0:
        flags.append({'code': 'COMMA_CLAUSE_STITCH_HIGH', 'level': 'FAIL', 'detail': f'쉼표 절봉합(-았/었고, {go_comma_pct}% / 합계 {tot_stitch_pct}%) 과다'})
    elif go_comma_pct >= 9.5 or tot_stitch_pct >= 14.5:
        flags.append({'code': 'COMMA_CLAUSE_STITCH_WARN', 'level': 'WARN', 'detail': f'쉼표 절봉합(-았/었고, {go_comma_pct}% / 합계 {tot_stitch_pct}%) 주의'})
    if len(nar_lens) >= 30 and ((nar_le20_pct >= 45.0 or nar_gt50_pct < 3.0 or nar_mean < 22.0) and nar_cv < 0.44):
        flags.append({'code': 'STACCATO_CHOP_FAIL', 'level': 'FAIL', 'detail': f'단문 스타카토 평준화 (<=20자 {nar_le20_pct}%, >50자 {nar_gt50_pct}%, 평균 {nar_mean:.1f}, CV {nar_cv:.3f} < 0.44)'})
    elif len(nar_lens) >= 30 and ((nar_le20_pct >= 42.0 or nar_gt50_pct < 4.5) and nar_cv < 0.48):
        flags.append({'code': 'STACCATO_CHOP_WARN', 'level': 'WARN', 'detail': f'단문 호흡 단조로움 주의 (<=20자 {nar_le20_pct}%, >50자 {nar_gt50_pct}%, CV {nar_cv:.3f})'})
    if nar_para_n >= 20 and (abort_end_pct >= 14.0 or open15_abort_n >= 4):
        flags.append({'code': 'PARA_ABORT_END_HIGH', 'level': 'FAIL', 'detail': f'문단 끝 인지 자가봉인 종결 {abort_end_n}건 ({abort_end_pct}%)'})
    elif nar_para_n >= 20 and (abort_end_pct >= 9.5 or open15_abort_n >= 2):
        flags.append({'code': 'PARA_ABORT_END_WARN', 'level': 'WARN', 'detail': f'문단 끝 인지 자가봉인 종결 {abort_end_n}건 ({abort_end_pct}%)'})
    if total_chars >= 5000 and calc_tic_per10k >= 12.0 and calc_tic_n >= 15:
        flags.append({'code': 'CALC_TIC_OVERUSE', 'level': 'WARN', 'detail': f'셈·계산 어휘 과밀 {calc_tic_n}회 ({calc_tic_per10k}/10k)'})
    if digit_year_tic_n >= 1:
        sample_y = '; '.join(f'P{p}:{w}' for p, w in digit_year_tic_hits[:5])
        flags.append({'code': 'DIGIT_YEAR_TIC_FAIL', 'level': 'FAIL', 'detail': f'한글 자릿수 연도 읽기(Goodhart 기형) {digit_year_tic_n}건 ({sample_y})'})
    is_r_engine_or_inst = bool(seed and (seed.get('institutional_domain_prompt') or seed.get('research_mode') == 'R_engine'))
    if total_chars >= 5000:
        j3_fail_cap = 26.0 if is_r_engine_or_inst else 22.0
        j3_warn_cap = 14.0 if is_r_engine_or_inst else 12.0
        if j3_spec_10k >= j3_fail_cap:
            flags.append({'code': 'J3_SPEC_OVERLOAD', 'level': 'FAIL', 'detail': f'전문·규격 암호어(J3) 과밀 {j3_spec_n}회 ({j3_spec_10k}/10k >= {j3_fail_cap}; R_engine 완화 상한 포함)'})
        elif j3_spec_10k >= j3_warn_cap:
            flags.append({'code': 'J3_SPEC_OVERLOAD', 'level': 'WARN', 'detail': f'전문·규격 암호어(J3) 밀도 주의 {j3_spec_n}회 ({j3_spec_10k}/10k >= {j3_warn_cap}) — 주변 규격 나열을 현장 약칭·감각으로 압축 권장(단, 작품 주축 Core Novum의 3~5줄 핵심 실물 조형은 보존)'})
    full_joined_meas = '\n'.join(paras)
    q1_joined_meas = full_joined_meas[:max(1, int(len(full_joined_meas) * 0.22))]
    meas_all_n = len(MEAS_NUM_SPEC_RE.findall(full_joined_meas))
    meas_q1_n = len(MEAS_NUM_SPEC_RE.findall(q1_joined_meas))
    meas_all_10k = round(10000.0 * meas_all_n / max(1, len(full_joined_meas)), 2)
    meas_q1_10k = round(10000.0 * meas_q1_n / max(1, len(q1_joined_meas)), 2)
    _m_len = max(1, len(full_joined_meas))
    meas_q_max_10k = round(
        max(
            (10000.0 * len(MEAS_NUM_SPEC_RE.findall(full_joined_meas[int(_m_len * qi / 5):int(_m_len * (qi + 1) / 5)])) / max(1, int(_m_len * (qi + 1) / 5) - int(_m_len * qi / 5)))
            for qi in range(5)
        ),
        2,
    )
    if total_chars >= 5000 and (meas_all_10k >= 45.0 or meas_q1_10k >= 45.0 or meas_q_max_10k >= 45.0):
        flags.append({
            'code': 'MEASUREMENT_SPEC_OVERLOAD_FAIL',
            'level': 'FAIL',
            'detail': f'계측·치수·단위 스펙 폭주 (전체 {meas_all_10k}/10k, Q1 {meas_q1_10k}/10k, 최대분위 {meas_q_max_10k}/10k >= 45.0; 긍정 기성 44편 최대 18.3/29.2) — 공학 보고서식 주변 수치 나열을 걷어내고 핵심 물증(Core Novum 3~5줄 실물) 외에는 현장 감각·관계 갈등으로 압축 필요',
        })
    elif total_chars >= 5000 and (meas_all_10k >= 26.0 or meas_q1_10k >= 26.0 or meas_q_max_10k >= 32.0):
        flags.append({
            'code': 'MEASUREMENT_SPEC_OVERLOAD_WARN',
            'level': 'WARN',
            'detail': f'계측·치수·단위 스펙 밀도 주의 (전체 {meas_all_10k}/10k, Q1 {meas_q1_10k}/10k, 최대분위 {meas_q_max_10k}/10k; 긍정 기성 44편 최대 18.3/29.2) — 특정 구간 수치·단위 폭주를 현장 감각·관계 갈등으로 분산 권장',
        })
    pretag_dial_pct = round(100.0 * pretag_q_para_n / max(1, q_para_n), 1) if q_para_n else 0.0
    if q_para_n >= 12 and pretag_dial_pct >= 42.0:
        flags.append({
            'code': 'PRETAG_DIALOGUE_FORMULA_FAIL',
            'level': 'FAIL',
            'detail': f'대사 앞 마침표 선행 무대지문([행동.] “대사.”) 기계적 도배 ({pretag_dial_pct}% >= 42.0%, 긍정 기성 44편 중앙 0.0%·최대 15.2%) — 단독 대사(~55%)와 “대사.” 뒤 후행 반응·내면 결합(post-quote 중앙 38.9%) 중심으로 재구성 필요',
        })
    elif q_para_n >= 12 and pretag_dial_pct >= 25.0:
        flags.append({
            'code': 'PRETAG_DIALOGUE_FORMULA_WARN',
            'level': 'WARN',
            'detail': f'대사 앞 마침표 선행 무대지문 편중 주의 ({pretag_dial_pct}% >= 25.0%, 긍정 기성 44편 중앙 0.0%·최대 15.2%) — 선행 행동 지문 대신 단독 대사·후행 반응 결합 분산 권장',
        })
    time_open_para_pct = round(100.0 * time_open_para_n / max(1, pure_nar_para_n), 1) if pure_nar_para_n else 0.0
    if pure_nar_para_n >= 25 and time_open_para_pct >= 11.0:
        flags.append({
            'code': 'TIME_OPEN_DIARY_FAIL',
            'level': 'FAIL',
            'detail': f'서술 문단 첫머리 시간 부사어(이튿날/사흘째/그날 밤 등) 근무일지식 개시 과밀 ({time_open_para_pct}% >= 11.0%, 긍정 기성 44편 중앙 0.0%·최대 6.5%) — 감각·사건 경첩과 무표지 생략 도약으로 전환 필요',
        })
    elif pure_nar_para_n >= 25 and time_open_para_pct >= 7.0:
        flags.append({
            'code': 'TIME_OPEN_DIARY_WARN',
            'level': 'WARN',
            'detail': f'서술 문단 첫머리 시간 부사어 개시 주의 ({time_open_para_pct}% >= 7.0%, 긍정 기성 44편 최대 6.5%) — 근무일지식 시간 개시 축소 권장',
        })
    if len(quote_utts) >= 5 and dial_written_tic_n >= dial_written_fail:
        sample = '; '.join(f'P{p}:{w}' for p, w, _ in dial_written_tic_hits[:6])
        flags.append({'code': 'DIAL_WRITTEN_TIC_FAIL', 'level': 'FAIL', 'detail': f'대사 속 문어·번역·연대기 복창 {dial_written_tic_n}건 >= {dial_written_fail} ({sample})'})
    elif len(quote_utts) >= 5 and dial_written_tic_n >= dial_written_warn:
        sample = '; '.join(f'P{p}:{w}' for p, w, _ in dial_written_tic_hits[:6])
        flags.append({'code': 'DIAL_WRITTEN_TIC_WARN', 'level': 'WARN', 'detail': f'대사 속 문어·번역·연대기 복창 {dial_written_tic_n}건 ({sample})'})
    if emo_fix_para_n >= 8:
        if top_prop_emo_10k >= 4.5 and top_prop_emo_pct >= 45.0:
            flags.append({'code': 'PROP_CAUSE_FIXATION_FAIL', 'level': 'FAIL', 'detail': f'단일 물리 소품({top_prop_name}) 정동 반복 과밀 {top_prop_emo_n}/{emo_fix_para_n} ({top_prop_emo_pct}%, {top_prop_emo_10k}/10k)'})
        elif top_prop_emo_10k >= 3.8 and top_prop_emo_pct >= 35.0:
            flags.append({'code': 'PROP_CAUSE_FIXATION_WARN', 'level': 'WARN', 'detail': f'단일 물리 소품({top_prop_name}) 정동 집중 주의 {top_prop_emo_n}/{emo_fix_para_n} ({top_prop_emo_pct}%, {top_prop_emo_10k}/10k)'})
    if cal_stamp_n >= cal_stamp_fail or cal_header_n >= cal_header_fail:
        sample_c = '; '.join(f'P{p}:{sn}' for p, sn in (cal_stamp_hits or cal_header_hits)[:4])
        flags.append({'code': 'CALENDAR_STAMP_TRANSITION_FAIL', 'level': 'FAIL', 'detail': f'달력 스탬프 과거 전환 반복 (스탬프 {cal_stamp_n}건, 헤더 {cal_header_n}건: {sample_c})'})
    elif cal_stamp_n == 1 or cal_header_n == 2:
        sample_c = '; '.join(f'P{p}:{sn}' for p, sn in (cal_stamp_hits or cal_header_hits)[:4])
        flags.append({'code': 'CALENDAR_STAMP_TRANSITION_WARN', 'level': 'WARN', 'detail': f'달력 스탬프 과거 전환 주의 ({sample_c})'})

    # v63~v68 empirical 5 core rules (length-scaled for L > 25k; 100% identical for L <= 25k)
    if (not part_mode) and clim_retro_n >= clim_retro_fail:
        sample_r = '; '.join(f'P{p}:{sn}' for p, sn in clim_retro_hits[:4])
        flags.append({'code': 'CLIMAX_LEDGER_DUMP_FAIL', 'level': 'FAIL', 'detail': f'클라이맥스(75~95%) 대사 속 과거 장부 정산·고백 {clim_retro_n}건 >= {clim_retro_fail} ({sample_r})'})
    elif (not part_mode) and clim_retro_n >= 1:
        sample_r = '; '.join(f'P{p}:{sn}' for p, sn in clim_retro_hits[:3])
        flags.append({'code': 'CLIMAX_LEDGER_DUMP_WARN', 'level': 'WARN', 'detail': f'클라이맥스(75~95%) 대사 속 과거 정산·고백 주의 {clim_retro_n}건 ({sample_r})'})
    if dial_hedge_n >= dial_hedge_fail:
        sample_h = '; '.join(f'P{p}:{sn}' for p, sn in dial_hedge_hits[:4])
        flags.append({'code': 'DIAL_THESIS_HEDGE_FAIL', 'level': 'FAIL', 'detail': f'갈등 대화 내 Not-A-But-B 방어적 허수아비/논점 양보 {dial_hedge_n}건 >= {dial_hedge_fail} ({sample_h})'})
    elif dial_hedge_n >= dial_hedge_warn:
        sample_h = '; '.join(f'P{p}:{sn}' for p, sn in dial_hedge_hits[:3])
        flags.append({'code': 'DIAL_THESIS_HEDGE_WARN', 'level': 'WARN', 'detail': f'갈등 대화 내 Not-A-But-B 논점 양보/허수아비 {dial_hedge_n}건 >= {dial_hedge_warn} ({sample_h})'})
    if len(abs_verb_hits) >= abs_verb_fail:
        sample_a = '; '.join(f'P{p}:{w}' for p, w in abs_verb_hits[:4])
        flags.append({'code': 'ABS_VERB_ASSEMBLY_FAIL', 'level': 'FAIL', 'detail': f'[추상명사+얹어/실어/섞어] 기형 조립구 {len(abs_verb_hits)}건 >= {abs_verb_fail} ({sample_a})'})
    elif len(abs_verb_hits) == 1:
        flags.append({'code': 'ABS_VERB_ASSEMBLY_WARN', 'level': 'WARN', 'detail': f'[추상명사+얹어/실어/섞어] 조립구 P{abs_verb_hits[0][0]}:{abs_verb_hits[0][1]} (110편 기성 110/110=0건)'})
    if top_app_n >= 8 and top_app_10k >= 5.8:
        flags.append({'code': 'APPRAISAL_FIXATION_FAIL', 'level': 'FAIL', 'detail': f'동일 정동-원인 평가 스키마({top_app_name}) 과밀 반복 {top_app_n}회 ({top_app_10k}/10k >= 5.8, w25={top_app_w25} — 110편 p90=3.82/10k)'})
    elif top_app_n >= 6 and top_app_10k >= 4.9:
        flags.append({'code': 'APPRAISAL_FIXATION_WARN', 'level': 'WARN', 'detail': f'동일 정동-원인 평가 스키마({top_app_name}) 집중 주의 {top_app_n}회 ({top_app_10k}/10k >= 4.9, w25={top_app_w25})'})
    if nar_para_n >= 20 and para_emo_tail_n >= 4 and para_emo_tail_pct >= 3.2:
        flags.append({'code': 'PARA_EMO_TAIL_FAIL', 'level': 'FAIL', 'detail': f'문단 끝 감정 라벨 꼬리표 과밀 {para_emo_tail_n}/{nar_para_n} ({para_emo_tail_pct}% >= 3.2%, 110편 p90=1.20%)'})
    elif nar_para_n >= 20 and para_emo_tail_n >= 3 and para_emo_tail_pct >= 2.0:
        flags.append({'code': 'PARA_EMO_TAIL_WARN', 'level': 'WARN', 'detail': f'문단 끝 감정 라벨 꼬리표 주의 {para_emo_tail_n}/{nar_para_n} ({para_emo_tail_pct}% >= 2.0%, 110편 p90=1.20%)'})

    # v64+v65 dialogue naturalness & em-dash rules (110 human + 90 AI calibrated, 0/110 human false FAIL)
    if em_dash_spaced_n >= 1 or em_dash_n >= 2:
        flags.append({'code': 'EM_DASH_WARN', 'level': 'WARN', 'detail': f'줄표(—/―/--) 사용 {em_dash_n}건(공백 줄표 {em_dash_spaced_n}건) — 한국어 소설에서는 꼭 필요할 때만 쓰고 말 끊김은 ……, 표어·안내는 콜론/쉼표 권장'})
    if len(quote_utts) >= 15:
        if dial_short_an_100q >= 35.0:
            flags.append({'code': 'DIAL_SHORT_AN_OVERFIT_FAIL', 'level': 'FAIL', 'detail': f'대사 단형 부정(안 V) 극단 편중 {dial_short_an_100q}/100q >= 35.0 (기성 p50=5.6, p90=13.6, max=30.2)'})
        elif dial_short_an_100q >= 22.0:
            flags.append({'code': 'DIAL_SHORT_AN_HIGH_WARN', 'level': 'WARN', 'detail': f'대사 단형 부정(안 V) 과밀 주의 {dial_short_an_100q}/100q >= 22.0 (기성 p50=5.6, p90=13.6 — 장형·우회 부정 분산 권장)'})
        if dial_multi_an_pct >= 4.5 and dial_multi_an_n >= 2:
            flags.append({'code': 'DIAL_MULTI_AN_WARN', 'level': 'WARN', 'detail': f'단일 대사 내 안 V 2회 이상 연타 {dial_multi_an_n}턴 ({dial_multi_an_pct}% >= 4.5%, 기성 p90=1.8%)'})
        if dial_clip_go_pct >= 3.5 and dial_clip_go_n >= 2:
            flags.append({'code': 'DIAL_CLIP_GO_END_WARN', 'level': 'WARN', 'detail': f'대사 말미 냉소적 비종결 ~고.(없고./이고.) 절단 {dial_clip_go_n}턴 ({dial_clip_go_pct}% >= 3.5%, 기성 p90=1.8%)'})
    if pol_s_n >= 15 and dial_hapsho_of_polite_pct >= 70.0:
        flags.append({'code': 'DIAL_HAPSHO_RIGID_WARN', 'level': 'WARN', 'detail': f'존댓말 중 딱딱한 합쇼체(~습니다/입니다) 편중 {dial_hapsho_of_polite_pct}% ({hapsho_s_n}/{pol_s_n}, 기성 중앙 12.1%·p90 57.1% — 해요체 ~요/~죠/~네요/~거든요 혼용 권장)'})
    if ban_s_n >= 15 and (dial_ban_true_a_pct >= 22.0 or dial_ban_jima_pct >= 5.0):
        flags.append({'code': 'DIAL_BANMAL_BLUNT_A_WARN', 'level': 'WARN', 'detail': f'반말 직설 ~ㅏ.({dial_ban_true_a_pct}%, 기성 max 21.8%) 또는 ~지 마.({dial_ban_jima_pct}%, 기성 max 2.7%) 과밀 — ~지/~는데/~거든/~잖아·의문문 분산 권장'})

    # v69 Gemini gate: Gnomic bare short-negation + affirmative/warning predictive bare -아/-어. in dialogue
    if gnomic_pred_bare_n >= gnomic_an_warn:
        sample_gp = '; '.join(gnomic_pred_hits[:4])
        flags.append({'code': 'GNOMIC_BARE_AN_WARN', 'level': 'WARN', 'detail': f'대사 법칙·조건·미래경고 무표지 단정(-아/-어., 안 V 포함) {gnomic_pred_bare_n}건 ({sample_gp}) — 한국어 양태·화용 어미(~진다/~질걸/~잖아/~거든/~거야/~질 않아) 권장'})
    if haeyo_hae_clash_n >= reg_clash_warn:
        sample_rc = ' // '.join(haeyo_hae_clash_hits[:3])
        flags.append({
            'code': 'SINGLE_UTT_REGISTER_CLASH_WARN',
            'level': 'WARN',
            'detail': f'단일 발화 내 존댓말(해요/합쇼/하오)+반말(해체) 비문 혼용 {haeyo_hae_clash_n}건 ({sample_rc} — 기성 46편 2건 이상 0/46) — 동일 상대 한 발화 안에서 화계를 일관되게 고정 권장',
        })
    if imuro_weld_n >= imuro_fail:
        flags.append({'code': 'IMURO_WELD_FAIL', 'level': 'FAIL', 'detail': f"'~았/었으므로,' 번역투 인과 용접 {imuro_weld_n}건 >= {imuro_fail} (기성 46편 max=3) — 두 문장으로 나누거나 자연 연결어미(-아서/-길래/-던 참에)로 분산"})
    elif imuro_weld_n >= imuro_warn:
        flags.append({'code': 'IMURO_WELD_WARN', 'level': 'WARN', 'detail': f"'~았/었으므로,' 번역투 인과 용접 {imuro_weld_n}건 >= {imuro_warn} (기성 46편 max=3) — 자연 연결어미나 문장 분리 권장"})
    if len(nar_lens) >= 60 and nar_mid_25_48_pct >= 62.0 and nar_cv < 0.45:
        flags.append({
            'code': 'NAR_BRICK_UNIFORMITY_WARN',
            'level': 'WARN',
            'detail': (
                f'서술 문장 길이 중길(25~48자) 벽돌 균질화 주의 ({nar_mid_25_48_pct}%, CV={nar_cv:.3f}; 기성 문단 역할별 중앙 SP 17자 < ACT 34자 < DES 37자 < REF 39자 < SUM 44자) — '
                '무생물 주어 단문 쪼개기 대신 행동(ACT)은 간결하게, 성찰·요약(REF/SUM)은 50~90자 복문 호흡을 살려 문단 역할별 리듬 낙차 확보 권장'
            ),
        })

    # v69+ explicit break (＊) mechanical stamping & '굴렸다/굴렀다' cliche overuse & genre-stratified DI mirror (WARN only, 0 human FAIL)
    raw_nonfoot_lines = []
    for rln in raw.replace('\r\n', '\n').split('\n'):
        if rln.strip().startswith('* '):
            break
        raw_nonfoot_lines.append(rln.strip())
    break_line_idxs = [idx_b for idx_b, s_b in enumerate(raw_nonfoot_lines, 1) if EXPLICIT_BREAK_LINE_RE.match(s_b)]
    explicit_break_n = len(break_line_idxs)
    short_break_sandwich_n = sum(
        1 for i_b in range(len(break_line_idxs) - 1)
        if sum(1 for x_l in raw_nonfoot_lines[break_line_idxs[i_b]:break_line_idxs[i_b + 1] - 1] if x_l) <= 6
    )
    break_warn_cap = max(8, math.ceil(8 * len_scale))
    if short_break_sandwich_n >= 2 or explicit_break_n >= break_warn_cap:
        flags.append({
            'code': 'EXPLICIT_BREAK_OVERUSE_WARN',
            'level': 'WARN',
            'detail': (
                f"장면 구분선(＊) 과밀 {explicit_break_n}개(짧은 토막 앞뒤 샌드위치 {short_break_sandwich_n}회; 기성 단편 평균 2.9개, 전환의 66%는 ＊ 없는 문단 도약·감각 경첩) — "
                "짧은 회상·시간 경과 앞뒤의 기계적 ＊를 걷어내고 문단 첫머리 도약/감각 경첩으로 연결 권장"
            ),
        })

    nar_joined_for_gul = '\n'.join(nar_only_all)
    gullyeotda_all_hits = [m.group(0) for m in GULLYEOTDA_ALL_RE.finditer(nar_joined_for_gul)]
    gullyeotda_cliche_hits = [m.group(0).strip() for m in GULLYEOTDA_CLICHE_RE.finditer(nar_joined_for_gul)]
    gullyeotda_all_n = len(gullyeotda_all_hits)
    gullyeotda_cliche_n = len(gullyeotda_cliche_hits)
    gul_cliche_warn = max(2, math.ceil(2 * len_scale))
    gul_all_warn = max(4, math.ceil(4 * len_scale))
    if gullyeotda_cliche_n >= gul_cliche_warn or gullyeotda_all_n >= gul_all_warn:
        sample_gul = ', '.join((gullyeotda_cliche_hits or gullyeotda_all_hits)[:4])
        flags.append({
            'code': 'GULLYEOTDA_TIC_WARN',
            'level': 'WARN',
            'detail': (
                f"'굴리다/구르다' 과밀·상투 은유 주의 (전체 {gullyeotda_all_n}건, 감각·인지 상투구 {gullyeotda_cliche_n}건: {sample_gul} — 기성 44편 중앙 0건/p90 1.18/10k) — "
                "'입안/혀끝/머릿속을 굴려 보았다' 반복 및 습관적 '구른/굴러다니던'을 장면 고유 동사로 분산 권장"
            ),
        })

    full_body_for_lex = '\n'.join(paras)
    numeral_mismatch_hits = [m.group(0).strip() for m in NUMERAL_MISMATCH_RE.finditer(full_body_for_lex)]
    numeral_mismatch_n = len(numeral_mismatch_hits)
    if numeral_mismatch_n >= 1:
        sample_nm = ', '.join(numeral_mismatch_hits[:5])
        flags.append({
            'code': 'NUMERAL_SYSTEM_MISMATCH_WARN',
            'level': 'WARN',
            'detail': (
                f"한국어 수사·단위 표기 부자연 {numeral_mismatch_n}건 ({sample_nm} — 기성 46편 0건) — "
                "퍼센트·미터·킬로·도·월·층·호·복합연수는 아라비아 숫자(21퍼센트, 2미터, 11월, 2층, 15년)로, 개·명·살·시간·번은 고유어 수사(스물다섯 살, 두 시간, 세 번)로 표기 권장"
            ),
        })

    bitter_cliche_hits = [m.group(0).strip() for m in BITTER_CLICHE_RE.finditer(full_body_for_lex)]
    bitter_cliche_n = len(bitter_cliche_hits)
    bitter_warn_cap = max(2, math.ceil(2 * len_scale))
    if bitter_cliche_n >= bitter_warn_cap:
        sample_bt = ', '.join(bitter_cliche_hits[:5])
        flags.append({
            'code': 'BITTER_TASTE_CLICHE_WARN',
            'level': 'WARN',
            'detail': (
                f"미각·정서 '쓰다/쓴맛/씁쓸' 상투 표현 반복 {bitter_cliche_n}건 ({sample_bt} — 기성 46편 p50=0/p90=1건 vs AI 53% 작품 과밀) — "
                "편당 0~1회 이하로 절제하고 직접적인 미각·감정 라벨 대신 구체 행동·상황으로 표현 권장"
            ),
        })

    # v69+ AI stage-direction/prop cliche 14-item soft-cap bucket, web-novel climax gimmicks, weekday diary stamps, and Q&A backstory briefing (calibrated: 0/46 human WARN & 0/46 human FAIL)
    ai_stage_bucket_hits = [m.group(0).strip() for m in AI_STAGE_BUCKET_RE.finditer(nar_joined_for_gul)]
    ai_stage_bucket_n = len(ai_stage_bucket_hits)
    ai_stage_bucket_10k = round(10000.0 * ai_stage_bucket_n / max(1, total_chars), 2)
    stage_bucket_warn_cap = max(4, math.ceil(4 * len_scale))
    if total_chars >= 5000 and ai_stage_bucket_n >= stage_bucket_warn_cap and ai_stage_bucket_10k >= 2.0:
        sample_sb = ', '.join(ai_stage_bucket_hits[:6])
        flags.append({
            'code': 'AI_STAGE_CLICHE_BUCKET_WARN',
            'level': 'WARN',
            'detail': (
                f"AI 상투 무대지문·소품 클리셰 묶음 과밀 {ai_stage_bucket_n}건 ({ai_stage_bucket_10k}/10k; {sample_sb} — 기성 46편 p50=0/max=3건·1.59/10k) — "
                "헛기침/미세하게 떨림/미간/목소리 낮춤/주머니에 찔러 넣음/동작이 멎었다·굳었다/다 식은 음료 등 상습 마임을 합산 3건 이하로 덜어내고 인물 고유의 관찰·생활 디테일로 교체 권장"
            ),
        })

    webnovel_tic_hits = []
    countdown_para_idxs = []
    for pidx_w, ptxt_w in enumerate(paras, 1):
        m_tr = WEBNOVEL_TRANSITION_LINE_RE.search(ptxt_w)
        if m_tr:
            webnovel_tic_hits.append(f"P{pidx_w}:{m_tr.group(0).strip()}")
        if re.match(r'^하나[.,]\s*둘[.,]\s*셋[.!]', ptxt_w):
            webnovel_tic_hits.append(f"P{pidx_w}:{ptxt_w[:18]}")
        elif re.match(r'^(?:하나|둘|셋)\.\s+[가-힣]', ptxt_w):
            countdown_para_idxs.append((pidx_w, ptxt_w[:20]))
    for i_cw in range(len(countdown_para_idxs) - 1):
        p_a, txt_a = countdown_para_idxs[i_cw]
        p_b, _ = countdown_para_idxs[i_cw + 1]
        if p_b - p_a <= 2 and txt_a.startswith('하나.'):
            webnovel_tic_hits.append(f"P{p_a}:하나./둘./셋. 카운트다운")
    for m_id in WEBNOVEL_PULP_IDIOM_RE.finditer(nar_joined_for_gul):
        webnovel_tic_hits.append(m_id.group(0).strip())
    for pidx_q, qtxt_q in quote_items:
        q_in = qtxt_q.strip('“”"\' ')
        if WEBNOVEL_GRUNT_ONLY_Q_RE.match(q_in):
            webnovel_tic_hits.append(f"P{pidx_q}:“{q_in}”")
    webnovel_climax_tic_n = len(webnovel_tic_hits)
    if webnovel_climax_tic_n >= 1:
        sample_wn = '; '.join(webnovel_tic_hits[:5])
        flags.append({
            'code': 'WEBNOVEL_CLIMAX_TIC_WARN',
            'level': 'WARN',
            'detail': (
                f"웹소설식 전환 구령·카운트다운·만화 신음·통속 관용구 {webnovel_climax_tic_n}건 ({sample_wn} — 기성 46편 0/46) — "
                "'그때였다./그 찰나,', 서술자 '하나, 둘, 셋' 카운트다운, 단독 신음 말풍선(“으윽……!”/“……어?”), '젖먹던 힘/일보 직전' 등 통속 연출 제거 권장"
            ),
        })

    weekday_stamp_hits = [m.group(0).strip() for m in WEEKDAY_DIARY_STAMP_RE.finditer(nar_joined_for_gul)]
    weekday_diary_stamp_n = len(weekday_stamp_hits)
    weekday_warn_cap = max(4, math.ceil(4 * len_scale))
    if weekday_diary_stamp_n >= weekday_warn_cap:
        sample_wk = ', '.join(weekday_stamp_hits[:5])
        flags.append({
            'code': 'WEEKDAY_DIARY_STAMP_WARN',
            'level': 'WARN',
            'detail': (
                f"서술 지문 내 '요일+시간대' 일기장 스탬프 과밀 {weekday_diary_stamp_n}건 ({sample_wk} — 기성 46편 max=3건 vs AI 잠금표 본문 유출) — "
                "15줄 달력 산술표는 내부 정합성 검증용으로만 쓰고 본문에서는 '이틀 뒤', '그날 밤', '공연 전날' 등 자연 시간어로 풀어 쓰기 권장"
            ),
        })

    dial_backstory_qa_hits = []
    for pidx_q, qtxt_q in quote_items:
        m_qa = DIAL_BACKSTORY_QA_RE.search(qtxt_q)
        if m_qa:
            dial_backstory_qa_hits.append(f"P{pidx_q}:{m_qa.group(0).strip()}")
    dial_backstory_qa_n = len(dial_backstory_qa_hits)
    if dial_backstory_qa_n >= 1:
        sample_qa = '; '.join(dial_backstory_qa_hits[:4])
        flags.append({
            'code': 'DIAL_BACKSTORY_BRIEFING_WARN',
            'level': 'WARN',
            'detail': (
                f"대사 내 Q&A 전사 인터뷰 또는 이지선다 심리 해설 {dial_backstory_qa_n}건 ({sample_qa} — 기성 46편 0/46) — "
                "과거 고생담 인터뷰 대사(“N년 동안 뭐 하고 지냈어요?”)나 조연의 객관식 속마음 해설 대신 2~3문장 서술 압축 또는 비스듬한 행동으로 처리 권장"
            ),
        })

    genre_profile = _resolve_genre_profile(seed) if (_resolve_genre_profile is not None and seed is not None) else None
    nar_s_total_safe = max(1, len(nar_only_all))
    body_mime_sent_n = sum(1 for s_m in nar_only_all if BODY_MIME_SENT_RE.search(s_m))
    thought_judgment_sent_n = sum(
        1 for s_m in nar_only_all
        if THOUGHT_JUDGMENT_SENT_RE.search(s_m) and not RAW_EMO_LABEL_SENT_RE.search(s_m)
    )
    body_mime_sent_pct = round(100.0 * body_mime_sent_n / nar_s_total_safe, 2) if nar_only_all else 0.0
    thought_judgment_sent_pct = round(100.0 * thought_judgment_sent_n / nar_s_total_safe, 2) if nar_only_all else 0.0
    thought_to_mime_ratio = round(thought_judgment_sent_n / max(1, body_mime_sent_n), 2)

    g_env_all = (genre_profile or {}).get('recommended_envelopes', {})
    mime_warn_up = float(g_env_all.get('body_mime_sent_pct_warn_upper', 3.0))
    th_mime_min = float(g_env_all.get('thought_to_mime_min_ratio', 2.2))
    mime_nat_band = g_env_all.get('body_mime_sent_pct_natural_band', [0.4, 2.5])
    th_nat_band = g_env_all.get('thought_sent_pct_target_band', [7.0, 16.0])
    if total_chars >= 5000 and len(nar_only_all) >= 40 and body_mime_sent_pct >= mime_warn_up and thought_to_mime_ratio < th_mime_min:
        flags.append({
            'code': 'THOUGHT_MIME_INVERSION_WARN',
            'level': 'WARN',
            'detail': (
                f"생각·판단 문장({thought_judgment_sent_pct}%) 대비 신체 마임 문장({body_mime_sent_pct}%) 비율 전도 주의 "
                f"(생각:마임={thought_to_mime_ratio}:1 < {th_mime_min}:1; 장르 자연 마임 {mime_nat_band[0]}~{mime_nat_band[1]}%, 생각 {th_nat_band[0]}~{th_nat_band[1]}%, 기성 46편 중앙 10.4:1) — "
                "감정 이름표만 덜어낼 뿐 시점 인물의 구체적 기억·타인 관찰·판단 문장은 살리고, 생각 대신 습관적 몸짓 마임으로 빈칸을 메우지 않도록 조정 권장"
            ),
        })

    crowd_broadcast_hits = [m.group(0).strip() for m in CROWD_BROADCAST_RE.finditer(nar_joined_for_gul)]
    crowd_broadcast_n = len(crowd_broadcast_hits)
    crowd_warn_cap = max(2, math.ceil(2 * len_scale))
    is_comic_landing = (genre_profile is not None and genre_profile.get('landing_genre') == 'comic_satire_ensemble')
    if (not is_comic_landing) and crowd_broadcast_n >= crowd_warn_cap:
        sample_cb = ', '.join(crowd_broadcast_hits[:4])
        flags.append({
            'code': 'CROWD_REACTION_BROADCAST_WARN',
            'level': 'WARN',
            'detail': (
                f"서술 지문의 관중석 집단 리액션 과장 중계 {crowd_broadcast_n}건 ({sample_cb} — 기성 46편 2건 이상 0/46) — "
                "대사 속 느낌표·말줄임표는 자연스럽게 허용하되, 서술자가 '탄성이 터졌다/일제히 함성을 질렀다' 식으로 감동을 대신 채점·중계하지 말고 시점 인물의 물리적 하중·감각·판단으로 서술 권장"
            ),
        })

    if genre_profile is not None and total_chars >= 6000:
        g_env = genre_profile.get('recommended_envelopes', {})
        di_warn_up = float(g_env.get('di_char_pct_warn_upper', 25.0))
        di_band = g_env.get('di_char_pct_target_band', [5.0, 20.0])
        if gpt_dial_pct >= di_warn_up:
            flags.append({
                'code': 'GENRE_DI_HIGH_WARN',
                'level': 'WARN',
                'detail': (
                    f"장르({genre_profile.get('active_genres')}) 기준 직접 인용 대사(DI={gpt_dial_pct}%) 과밀 주의 "
                    f"(권장 {di_band[0]}~{di_band[1]}%, 주의선 {di_warn_up}%) — 살아 있는 관계·생활 대화(C3/C5)는 보존하고 정보 브리핑·설명 문답(C2/C4)만 압축 권장(명사절 중계 도피 금지)"
                ),
            })
        clim_warn_up = float(g_env.get('climax_quote_pct_landing_warn_upper', 24.0))
        if (not part_mode) and str((seed or {}).get('climax_mode', '')) != 'C_STRIKE' and clim_q_pct >= clim_warn_up:
            flags.append({
                'code': 'GENRE_CLIMAX_QUOTE_WARN',
                'level': 'WARN',
                'detail': (
                    f"착지 장르({genre_profile.get('landing_genre')}) 기준 절정 구간(75~95%) 대사 비중({clim_q_pct}%) 과밀 주의 "
                    f"(주의선 {clim_warn_up}%) — 설명 대사를 줄여 행동·물리 치환 중심으로 결착 권장(절정 대사 비중을 낮추려고 결단 직전 문단에 조건절 손익계산표·기지 판돈 복습 서술을 덧대지 말 것!)"
                ),
            })
        inn_band = g_env.get('interior_para_pct_target_band', [22.0, 48.0])
        if (not _is_deliberate_external) and nar_para_n >= 25 and inner_para_pct < float(inn_band[0]) - 1.0:
            flags.append({
                'code': 'GENRE_INNER_LOW_WARN',
                'level': 'WARN',
                'detail': (
                    f"장르({genre_profile.get('active_genres')}) 기준 내면 단서 문단 비율({inner_para_pct}%) 과소 주의 "
                    f"(권장 {inn_band[0]}~{inn_band[1]}%, 기성 89편 중앙 45.5%) — 사건 문단 끝에 1:1 요약 감상 꼬리표를 덧바르지 말고 이종 생활권 마찰·불투명 방어 프리즘·시차 기억이 장면 안에서 행동을 굴절시키도록 재직조 권장"
                ),
            })
        if (not _is_deliberate_external) and nar_s_total_safe >= 50 and thought_judgment_sent_pct < float(th_nat_band[0]) - 1.0:
            flags.append({
                'code': 'GENRE_THOUGHT_LOW_WARN',
                'level': 'WARN',
                'detail': (
                    f"장르({genre_profile.get('active_genres')}) 기준 명시적 생각·기억·판단 문장({thought_judgment_sent_pct}%) 과소 주의 "
                    f"(권장 {th_nat_band[0]}~{th_nat_band[1]}%) — 행동·대사 위주 중계에서 벗어나 시점 인물의 비세탁 방어 판단·연상 복원 권장"
                ),
            })
    if (not _is_deliberate_external) and (not part_mode) and total_chars >= 8000 and nar_para_n >= 30 and quintile_inner_para_pct[2] < 18.0 and inner_para_pct < 30.0:
        flags.append({
            'code': 'Q3_INNER_DIP_WARN',
            'level': 'WARN',
            'detail': (
                f"중반(Q3) 내면 문단 함몰 주의 (Q3={quintile_inner_para_pct[2]}% < 18.0%, 전체={inner_para_pct}%, 기성 89편 Q3 중앙 42.6%) — "
                "중반을 단순 탐문·이동·절차 대사만으로 채우지 말고(단순 문단 끝 1:1 요약 덧붙이기 금지!) 택한 독립 내면 앵커와 방어 프리즘 굴절 밀도 확보 권장"
            ),
        })
    if (not _is_deliberate_external) and (not part_mode) and total_chars >= 10000 and nar_para_n >= 40 and quintile_inner_para_pct[3] < 12.0:
        flags.append({
            'code': 'Q4_PRE_CLIMAX_INNER_COLLAPSE_WARN',
            'level': 'WARN',
            'detail': (
                f"결단 직전 구간(Q4, 60~80%) 내면 문단 급락 주의 (Q4={quintile_inner_para_pct[3]}% < 12.0%, 전체={inner_para_pct}%) — "
                "주의: 클라이맥스 행동 직전에 조건절 손익계산표나 문단 끝 감상 꼬리표를 덧대지 말고, 4부 대면·전환 장면 내부의 비세탁 판단·감각 전도로 밀도 확보 권장"
            ),
        })
    _cd_axis_str = str(_in_arch_seed.get('cross_domain_life_axis', '')).strip()
    if (not _is_deliberate_external) and (not part_mode) and len(_cd_axis_str) >= 15 and len(paras) >= 25:
        _cd_stop = {
            '동네', '작은', '자신', '자기', '인물', '초점', '생활', '일상', '사적', '체면', '살림', '살림살이',
            '기억', '마찰', '사건', '시간', '마음', '생각', '걱정', '칭찬', '한번', '하나', '둘이', '바로', '낡은', '빡빡한', '주말', '명절',
            '사이', '관계', '회사', '공장', '작업', '사람', '그녀', '그가', '나는', '내내', '모두', '다시', '계속', '대출', '이자', '몫',
        }
        for _rk in ('focalizer_role', 'story_question', 'present_engine', 'present_stake', 'midpoint_reversal'):
            for _raw_p in re.findall(r'[가-힣]{2,5}', str((seed or {}).get(_rk, ''))):
                _p_stem = re.sub(r'(?:에서|에게|으로|부터|까지|이라|라는|하는|했던|적인|들과|과의|에는|에도|이나|하고|하며|이|가|을|를|은|는|의|에|도|과|와)$', '', _raw_p)
                if len(_p_stem) >= 2:
                    _cd_stop.add(_p_stem)
        _cd_cands = []
        for _raw_tok in re.findall(r'[가-힣]{2,6}', _cd_axis_str):
            if re.search(r'(?:다|던|는|면서|면서도|보며|하며|이라|라는|같은|없는|있는|못한|못했|잡지)$', _raw_tok):
                continue
            _stem = re.sub(r'(?:에서|에게|으로|부터|까지|들과|과의|에는|에도|이나|이|가|을|를|은|는|의|에|도|과|와|로)$', '', _raw_tok)
            if 2 <= len(_stem) <= 5 and _stem not in _cd_stop and _stem not in _cd_cands:
                _cd_cands.append(_stem)
        _q1_end = max(1, len(paras) // 5)
        _q4_start = (len(paras) * 3) // 5
        _q1_text = '\n'.join(paras[:_q1_end])
        _active_cd_toks = [t for t in _cd_cands if re.search(r'(?<![가-힣])' + re.escape(t), _q1_text)]
        if len(_active_cd_toks) >= 2:
            _cd_rxs = [re.compile(r'(?<![가-힣])' + re.escape(t)) for t in _active_cd_toks]
            _q1_cd_paras = sum(1 for p_c in paras[:_q1_end] if any(rx.search(p_c) for rx in _cd_rxs))
            _q45_cd_paras = sum(1 for p_c in paras[_q4_start:] if sum(1 for rx in _cd_rxs if rx.search(p_c)) >= 1)
            _q45_multi_paras = sum(1 for p_c in paras[_q4_start:] if sum(1 for rx in _cd_rxs if rx.search(p_c)) >= 2)
            if _q1_cd_paras >= 2 and _q45_multi_paras == 0 and _q45_cd_paras <= 1:
                flags.append({
                    'code': 'CROSS_DOMAIN_AXIS_Q1_DROPOUT_WARN',
                    'level': 'WARN',
                    'detail': (
                        f"사건 바깥 단일 현재 생활 부축(inner_architecture.cross_domain_life_axis: {_active_cd_toks[:5]})이 1막(Q1={_q1_cd_paras}문단)에만 등장하고 "
                        f"후반(Q4~Q5={_q45_cd_paras}문단)에서 증발함 — 파편 과거 회상 조각으로 대체하지 말고 행위 결이 다른 평범한 현재 생활 관계선이 Q1→Q3→Q5로 무언 병치되게 직조 권장"
                    ),
                })
    _self_mirror_re = re.compile(
        r'(?:나\s*자신이|내가\s*정작|정작\s*(?:나|자신|자기)[도은는이가]?)\s*[^.?!\n]{0,30}똑같은\s*(?:짓|연극|일|거짓말|꼴)[을를]\s*(?:벌이고|하고)\s*있었'
        r'|남의\s*[가-힣]+\s*(?:구경할|탓할|비웃을|욕할|나무랄)\s*자격이\s*(?:내게|자기에게|자신에게)\s*있는지'
    )
    _mirror_body_ms = [m.group(0).strip()[:45] for m in _self_mirror_re.finditer(nar_joined_for_gul)]
    _trick_vocab = ('가짜', '인증', '연출', '대필', '조작', '위조', '거짓말', '속임수', '알리바이')
    _main_desc_str = ' '.join(
        str((seed or {}).get(k, ''))
        for k in ('story_question', 'present_engine', 'midpoint_reversal')
    ) + ' ' + json.dumps((seed or {}).get('input_decomposition', {}), ensure_ascii=False)
    _mc_str = json.dumps((seed or {}).get('macro_coupling', {}), ensure_ascii=False)
    _shared_tricks = [w for w in _trick_vocab if (w in _cd_axis_str and w in _main_desc_str)] if _cd_axis_str else []
    _explicit_iso_seed = ('행위 동형성' in _mc_str) or (len(_shared_tricks) >= 2)
    if (not part_mode) and (_explicit_iso_seed or len(_mirror_body_ms) >= 1):
        flags.append({
            'code': 'ISOMORPHIC_SUBAXIS_MIRROR_WARN',
            'level': 'WARN',
            'detail': (
                f"본사건-현재 생활 부축 1:1 기믹 거울 복제 또는 노골적 자가 빗대기 감지 "
                f"(의도명세 공유 트릭어={_shared_tricks}, 본문 자가등치={len(_mirror_body_ms)}회 {_mirror_body_ms[:2]}) — "
                "cross_domain_life_axis에 본사건의 트릭·거짓 행위를 똑같은 구조로 거울 복제하거나 '나도 똑같은 짓/연극을 하고 있었다' 식으로 반복 해설하면 작위성이 커지므로, 행위 형태가 다른 평범한 일상 현안을 무언 병치 권장"
            ),
        })
    _frag_past_ms = [m.group(0).strip()[:36] for m in FRAGMENTED_PAST_SNIPPET_RE.finditer(nar_joined_for_gul)]
    _frag_past_cap = max(3, math.ceil(3 * len_scale))
    if (not part_mode) and len(_frag_past_ms) >= _frag_past_cap:
        flags.append({
            'code': 'FRAGMENTED_PAST_COLLAGE_WARN',
            'level': 'WARN',
            'detail': (
                f"일회용 파편 과거 회상 스니펫 과밀 {len(_frag_past_ms)}건 ({'; '.join(_frag_past_ms[:3])} — 기성 단편 42편 중앙 0건·최대 1건) — "
                "서로 무관한 과거 알바·시험·면접·고생 삽화를 백화점식으로 나열해 같은 내면 명제를 동어반복하지 말고, 과거 기억은 단일 뿌리 0~2회로 압축한 뒤 상태가 변하는 단일 현재 생활 부축으로 전환 권장"
            ),
        })

    # v69+ 0-token manuscript ecology, paragraph-role rhythm, nominal relay, somatic diversity & Not-A-But-B wiring (0/46 Human FAIL calibrated)
    eco = _analyze_concrete_ecology(paras, total_chars, seed=seed)
    single_ep_pct = eco['single_ep_pct']
    late_q5_pct = eco['late_q5_pct']
    motif_mean_gap_pct = eco['motif_mean_gap_pct']
    if total_chars >= 6000 and eco['total_fams'] >= 40:
        _det_j40 = g_env_all.get('detail_j40_deep_single_vs_foreshadow_pct', {}) if isinstance(g_env_all, dict) else {}
        _single_med_g = float(_det_j40.get('single_use_median_pct', 88.5))
        _single_fail_floor = 60.0 if _single_med_g < 80.0 else 68.0
        _single_warn_floor = 72.0 if _single_med_g < 80.0 else 80.0
        if single_ep_pct < _single_fail_floor:
            flags.append({
                'code': 'DETAIL_ECOLOGY_HUB_MONOPOLY_FAIL',
                'level': 'FAIL',
                'detail': f'단발 구체명사 비율 극단 저하 ({single_ep_pct}% < {_single_fail_floor}%, 장르축 중앙 {_single_med_g}%) — 소수 소품만 반복 호출하는 진공 세트장화를 벗어나 장면 고유의 단발 생활 디테일 확보 필요(억지 명사 나열 금지)',
            })
        elif single_ep_pct < _single_warn_floor:
            flags.append({
                'code': 'DETAIL_ECOLOGY_HUB_MONOPOLY_WARN',
                'level': 'WARN',
                'detail': f'단발 구체명사 비율 주의 ({single_ep_pct}% < {_single_warn_floor}%, 장르축 중앙 {_single_med_g}%) — 새 장면이 열릴 때마다 그 공간 고유의 1회성 생활 사물 자연 유입 권장(억지 명사 끼워 넣기·동의어 쪼개기 금지)',
            })
        if (not part_mode) and late_q5_pct < 11.0:
            flags.append({
                'code': 'LATE_Q5_DETAIL_STARVATION_FAIL',
                'level': 'FAIL',
                'detail': f'후반 20%(Q5) 신규 구체명사 유입 고갈 ({late_q5_pct}% < 11.0%, 기성 46편 최소 11.3%·중앙 16.3%) — 1막 소품 재탕을 줄이고 후반 현장의 새로운 물성 디테일 유입 필요',
            })
        elif (not part_mode) and late_q5_pct < 13.3:
            flags.append({
                'code': 'LATE_Q5_DETAIL_STARVATION_WARN',
                'level': 'WARN',
                'detail': f'후반 20%(Q5) 신규 구체명사 유입 주의 ({late_q5_pct}% < 13.3%, 기성 중앙 16.3%)',
            })
        if eco['recur_motif_n'] >= 5 and motif_mean_gap_pct < 17.0:
            flags.append({
                'code': 'FORESHADOW_PREMATURE_BURN_FAIL',
                'level': 'FAIL',
                'detail': f'구체 재등장 모티프 평균 잠복 간격 과소 ({motif_mean_gap_pct}% < 17.0%, 기성 44편 최소 17.7%·중앙 25.8%) — 심은 단서·소품을 직후 문단에서 조기 소진하지 말고 호흡을 두고 회수 필요',
            })
        elif eco['recur_motif_n'] >= 6 and eco['motif_gap_bands_active'] == 1 and eco['motif_gap_cv'] < 0.25:
            flags.append({
                'code': 'MOTIF_GAP_MONOTONY_WARN',
                'level': 'WARN',
                'detail': f'구체 재등장 모티프 회수 거리가 단일 대역에만 획일 집중 ({eco["motif_gap_bands"]}, CV={eco["motif_gap_cv"]}) — 단(<12%)·중(12~35%)·장(>=35%) 다층 거리와 비줄거리 관계/여운 복선 혼재 권장',
            })
    if (not part_mode) and eco['hub_missing_early'] >= 1:
        flags.append({
            'code': 'SEED_HUB_DISGUISE_FAIL',
            'level': 'FAIL',
            'detail': '의도명세 물리 허브 전반부 위장 불이행: ' + '; '.join(eco['hub_issues'][:3]),
        })
    elif eco['hub_spam_n'] >= 1:
        flags.append({
            'code': 'SEED_HUB_SPAM_WARN',
            'level': 'WARN',
            'detail': '의도명세 단일 소품 과밀 도배 주의: ' + '; '.join(eco['hub_issues'][:3]),
        })

    # Paragraph-role rhythm (ACT vs REF) & Overlong wall ceiling + orphan emb_quote_para_pct restoration
    act_lens = []
    ref_lens = []
    for _, stripped_r in nar_paras_list:
        r_tag = _classify_nar_role(stripped_r)
        s_lens_r = [len(s.strip()) for s in SENT_SPLIT_NAR.split(stripped_r) if len(s.strip()) >= 2]
        if r_tag == 'ACT':
            act_lens.extend(s_lens_r)
        elif r_tag == 'REF':
            ref_lens.extend(s_lens_r)
    act_mean = round(statistics.mean(act_lens), 2) if act_lens else 0.0
    act_gt50_pct = round(100.0 * sum(1 for x in act_lens if x > 50) / max(1, len(act_lens)), 1) if act_lens else 0.0
    ref_mean = round(statistics.mean(ref_lens), 2) if ref_lens else 0.0
    _nm_band_g = g_env_all.get('nar_mean_chars_target_band', [34.0, 48.0]) if isinstance(g_env_all, dict) else [34.0, 48.0]
    _nar_mean_fail_cap = 56.5 if float(_nm_band_g[1]) >= 55.0 else 53.5
    if len(nar_lens) >= 40 and (nar_mean > _nar_mean_fail_cap or nar_gt50_pct > 45.0):
        flags.append({
            'code': 'NAR_OVERLONG_WALL_FAIL',
            'level': 'FAIL',
            'detail': f'서술 장문 벽돌화 (평균 {nar_mean:.2f}자 > {_nar_mean_fail_cap} 또는 50자 초과 {nar_gt50_pct}% > 45.0%, 기성 46편 최대 53.2자/44.0%) — 행동·전환 문장을 간결히 끊어 호흡 낙차 복원 필요',
        })
    elif len(act_lens) >= 20 and act_mean > 45.0 and act_gt50_pct > 35.0:
        flags.append({
            'code': 'ACTION_ROLE_BRICK_WARN',
            'level': 'WARN',
            'detail': f'행동(ACT) 문단 장문 벽돌화 주의 (ACT 평균 {act_mean:.1f}자, >50자 {act_gt50_pct}%; 기성 중앙 ACT 34.1자 < REF 41.1자)',
        })
    if q_para_n >= 20 and emb_quote_para_pct < 15.0:
        flags.append({
            'code': 'DIALOGUE_ISOLATION_WARN',
            'level': 'WARN',
            'detail': f'대사 단독 줄 편중 주의 (산문 내장 대사율 {emb_quote_para_pct}% < 15.0%) — 의도된 미니멀 대사체가 아니면 “대사.” 뒤 후행 반응·내면 결합(post-quote)을 자연스럽게 섞기 권장(선행 마침표 무대지문 도배 금지)',
        })

    # Direct-dialogue [short toss question -> 3+ sentence / >=130-char conceptual lecture] check
    direct_lecture_n = 0
    for idx_dl in range(len(quote_items) - 1):
        p1_dl, q1_dl = quote_items[idx_dl]
        p2_dl, q2_dl = quote_items[idx_dl + 1]
        q1_s = q1_dl.strip('“”"\' ')
        q2_s = q2_dl.strip('“”"\' ')
        if 1 <= (p2_dl - p1_dl) <= 2 and len(q1_s) <= 55 and '?' in q1_s:
            q2_sents = [x for x in re.split(r'[.?!…]+', q2_s) if len(x.strip()) >= 4]
            if len(q2_sents) >= 3 and len(q2_s) >= 130 and len(DIRECT_LEC_CONCEPT_RE.findall(q2_s)) >= 2:
                direct_lecture_n += 1
    if direct_lecture_n >= 2:
        flags.append({
            'code': 'DIRECT_DIALOGUE_LECTURE_WARN',
            'level': 'WARN',
            'detail': f'직접 대사 [짧은 토스 질문 -> 3문장+ 원리 강의] 문답 {direct_lecture_n}건 (긍정 기성 44편 0/44) — 교실식 원리 해설 대사를 1~2문장 직관 비유나 현장 갈등으로 압축 권장',
        })

    # Nominal indirect speech relay ('~것이라는 말이 이어졌다') & alternating indirect-Q/direct-lecture
    nom_relay_hits = [m.group(0).strip() for m in NOMINAL_RELAY_RE.finditer(nar_joined_for_gul)]
    nom_relay_n = len(nom_relay_hits)
    nom_relay_10k = round(10000.0 * nom_relay_n / max(1, total_chars), 2)
    if total_chars >= 5000 and nom_relay_10k > 1.10:
        flags.append({
            'code': 'NOMINAL_SPEECH_RELAY_OVERUSE_FAIL',
            'level': 'FAIL',
            'detail': f'명사절 간접 발화 중계 과밀 {nom_relay_n}건 ({nom_relay_10k}/10k > 1.10, 기성 46편 최대 1.03: {", ".join(nom_relay_hits[:4])}) — 직접 대사를 지우고 명사절 요약으로 도망가지 말고 짧은 직접 발화나 현장 행동으로 전환 필요',
        })
    elif total_chars >= 5000 and nom_relay_10k > 0.60:
        flags.append({
            'code': 'NOMINAL_SPEECH_RELAY_OVERUSE_WARN',
            'level': 'WARN',
            'detail': f'명사절 간접 발화 중계 주의 {nom_relay_n}건 ({nom_relay_10k}/10k > 0.60: {", ".join(nom_relay_hits[:3])})',
        })

    socratic_alt_n = 0
    for idx_sa in range(len(paras) - 1):
        p_a = paras[idx_sa]
        p_b = paras[idx_sa + 1]
        if (not quote_re.search(p_a)) and INDIRECT_Q_ALT_RE.search(p_a):
            q_b_len = sum(len(q) for q in quote_re.findall(p_b))
            if q_b_len >= 70:
                socratic_alt_n += 1
    if socratic_alt_n >= 2:
        flags.append({
            'code': 'SOCRATIC_INDIRECT_ALT_FAIL',
            'level': 'FAIL',
            'detail': f'[간접 질문 문단 -> 장문 직접 강의 문단] 교차 우회 {socratic_alt_n}건 >= 2 (기성 46편 0/46) — 설명 문답을 현장 행동·갈등으로 해체 필요',
        })
    elif socratic_alt_n == 1:
        flags.append({
            'code': 'SOCRATIC_INDIRECT_ALT_WARN',
            'level': 'WARN',
            'detail': '[간접 질문 -> 장문 직접 강의] 교차 패턴 1건 — 강의식 토스 문답 여부 점검 권장',
        })

    # Uncovered stage-gesture ballooning (stage_uncov_10k)
    stage_uncov_hits = [m.group(0).strip() for m in STAGE_UNCOV_RE.finditer(nar_joined_for_gul)]
    stage_uncov_10k = round(10000.0 * len(stage_uncov_hits) / max(1, total_chars), 2)
    if total_chars >= 5000 and stage_uncov_10k > 4.00:
        flags.append({
            'code': 'STAGE_UNCOV_BALLOON_FAIL',
            'level': 'FAIL',
            'detail': f'상투 무대 동작 풍선 이동 과밀 {len(stage_uncov_hits)}건 ({stage_uncov_10k}/10k > 4.00, 기성 46편 최대 3.57) — 반복 동작 지문을 덜어내고 장면 고유 과업·판단 문장으로 교체 필요',
        })
    elif total_chars >= 5000 and stage_uncov_10k > 2.80:
        flags.append({
            'code': 'STAGE_UNCOV_BALLOON_WARN',
            'level': 'WARN',
            'detail': f'상투 무대 동작 밀도 주의 {len(stage_uncov_hits)}건 ({stage_uncov_10k}/10k > 2.80)',
        })

    # Somatic diversity 4 gates (calibrated 0/46 Human FAIL, Zero-Example diagnostic messages)
    q_para_idx_set = {i for i, p in enumerate(paras) if quote_re.search(p)}
    dial_adj_nar_chars = 0
    dial_adj_mime_n = 0
    for i, p in enumerate(paras):
        if any(j in q_para_idx_set for j in (i - 1, i, i + 1)):
            s_nar = quote_re.sub(' ', p).strip()
            dial_adj_nar_chars += len(s_nar)
            dial_adj_mime_n += len(DIALOGUE_MIME_20_RE.findall(s_nar))
    dial_parasitic_mime_10k = round(10000.0 * dial_adj_mime_n / max(1, nar_span_chars), 2)
    if total_chars >= 5000 and dial_parasitic_mime_10k >= 8.0:
        flags.append({
            'code': 'DIALOGUE_PARASITIC_MIME_FAIL',
            'level': 'FAIL',
            'detail': f'대사 인접(±1문단) 상투 감정 마임 기생 과밀 {dial_adj_mime_n}건 ({dial_parasitic_mime_10k}/10k >= 8.0, 기성 46편 중앙 0.98·최대 7.78) — 해당 마임 지문을 삭제해 대사를 직결하거나 시점 인물의 내적 판단·현재 과업 동작으로 전환 필요',
        })
    elif total_chars >= 5000 and dial_parasitic_mime_10k >= 4.5:
        flags.append({
            'code': 'DIALOGUE_PARASITIC_MIME_WARN',
            'level': 'WARN',
            'detail': f'대사 인접 상투 감정 마임 주의 {dial_adj_mime_n}건 ({dial_parasitic_mime_10k}/10k >= 4.5, 기성 P90 3.52) — 무지문 대사 직결 또는 장면 과업 동작으로 분산 권장',
        })

    calque_fidget_hits = [m.group(0).strip() for m in CALQUE_FIDGET_ZERO_RE.finditer(nar_joined_for_gul)]
    calque_fidget_n = len(calque_fidget_hits)
    cf_fail_cap = max(3, math.ceil(3 * len_scale))
    cf_warn_cap = max(2, math.ceil(2 * len_scale))
    if total_chars >= 5000 and calque_fidget_n >= cf_fail_cap:
        flags.append({
            'code': 'CALQUE_AND_FIDGET_ZERO_FAIL',
            'level': 'FAIL',
            'detail': f'번역투 호흡·안면·만지작거림 클리셰 {calque_fidget_n}건 >= {cf_fail_cap} (기성 46편 >=3건 0/46) — 직역 호흡·만지작거림을 덜어내고 현재 공간의 물리 조건과 과업 동작으로 교체 필요',
        })
    elif total_chars >= 5000 and calque_fidget_n >= cf_warn_cap:
        flags.append({
            'code': 'CALQUE_AND_FIDGET_ZERO_WARN',
            'level': 'WARN',
            'detail': f'번역투 호흡·안면·만지작거림 클리셰 주의 {calque_fidget_n}건 — 현장 과업·환경 감각 문장으로 분산 권장',
        })

    micro_anat_n = len(MICRO_ANAT_RE.findall(nar_joined_for_gul))
    holistic_impr_n = len(HOLISTIC_IMPR_RE.findall(nar_joined_for_gul))
    micro_anat_10k = round(10000.0 * micro_anat_n / max(1, nar_span_chars), 2)
    holistic_to_micro = round(holistic_impr_n / max(1, micro_anat_n), 2)
    is_medical_r_engine = bool(seed and seed.get('research_mode') == 'R_engine' and re.search(r'(?:뇌파|근전도|전극|안구|임상|수면|환자|수술)', json.dumps(seed, ensure_ascii=False)))
    if (not is_medical_r_engine) and total_chars >= 5000 and micro_anat_10k >= 2.2 and holistic_to_micro < 0.6:
        flags.append({
            'code': 'ANATOMICAL_MICRO_FRAGMENTATION_WARN',
            'level': 'WARN',
            'detail': f'해부 미세부품 접사 편중 주의 (미세부품 {micro_anat_10k}/10k, 통합 인상:미세부품={holistic_to_micro}:1 vs 기성 3.15:1) — 미세 부위 경련 대신 초점인물의 판단·세월이 담긴 전체 인상 서술 권장',
        })

    prop_tic_pairs = collections.Counter()
    for _, stripped_t in nar_paras_list:
        for m_pt in _PROP_ACT_TIC_RE.finditer(stripped_t):
            noun_t = m_pt.group(1)
            if noun_t in _BODY_SKIP_TIC or noun_t in eco['hub_keywords']:
                continue
            prop_tic_pairs[noun_t] += 1
    top_prop_tic = [(k, v) for k, v in prop_tic_pairs.most_common(3) if v >= 3]
    if total_chars <= 25000 and top_prop_tic:
        flags.append({
            'code': 'INTRA_WORK_ANCHOR_TIC_WARN',
            'level': 'WARN',
            'detail': f'단일 작품 내 동일 비허브 소품 동작 3회+ 반복 기믹 주의 ({", ".join(f"{k} {v}회" for k, v in top_prop_tic)}) — 1인 1틱 습관 기믹 반복을 줄이고 장면별 고유 과업으로 교체 권장',
        })

    # Inner modal-only padding check & Not-A-But-B wiring + 2-sentence rhetorical redefinition
    inner_modal_only_n = 0
    for _, stripped_im in nar_paras_list:
        if INNER_CUES.search(stripped_im) and INNER_MODAL_ONLY_RE.search(stripped_im) and not INNER_SUBSTANTIVE_RE.search(stripped_im):
            inner_modal_only_n += 1
    inner_modal_only_pct = round(100.0 * inner_modal_only_n / max(1, nar_paras_with_inner), 1) if nar_paras_with_inner else 0.0
    if nar_paras_with_inner >= 12 and inner_modal_only_pct >= 55.0:
        flags.append({
            'code': 'INNER_MODAL_PADDING_WARN',
            'level': 'WARN',
            'detail': f'내면 문단의 표층 양태어(터였다/모양이었다/셈이었다) 단독 패딩 과밀 ({inner_modal_only_pct}%) — 실제 관찰·기억·판단 문장으로 교체 권장',
        })
    elif (
        (not _is_deliberate_external)
        and nar_paras_with_inner >= 12
        and inner_modal_only_pct >= 25.0
        and thought_judgment_sent_pct < 7.0
    ):
        flags.append({
            'code': 'INNER_MODAL_ONLY_SPIKE_WARN',
            'level': 'WARN',
            'detail': (
                f'단발 표층 양태어(~모양이었다/~셈이었다) 편중 + 사유 문장 위축 ({inner_modal_only_pct}% >= 25.0%, 생각 {thought_judgment_sent_pct}% < 7.0%; 기성 44편 0/44) — '
                '임상 해설 회피 과정에서 깊은 사유를 1줄 추측으로 축소하지 말고 [주관 1~2문장 → 구체 비동시 기억·타 생활권 사물 횡단(T) 2~5문장]으로 복원 권장'
            ),
        })

    not_a_ppun_hits = [m.group(0)[:55] for m in NOT_A_PPUN_2SENT_RE.finditer(nar_joined_for_gul)]
    not_a_ppun_n = len(not_a_ppun_hits)
    ppun_fail_cap = max(2, math.ceil(2 * len_scale))
    if not_a_ppun_n >= ppun_fail_cap:
        flags.append({
            'code': 'NOT_A_BUT_B_2SENT_REDEF_FAIL',
            'level': 'FAIL',
            'detail': f'2문장 분리 수사적 부정-재정의(~가 아니었다. ~을 뿐이다/셈이다) {not_a_ppun_n}건 >= {ppun_fail_cap} (기성 46편 >=2건 0/46) — 직접 행동·진술로 교정 필요',
        })
    elif not_a_ppun_n == 1:
        flags.append({
            'code': 'NOT_A_BUT_B_2SENT_REDEF_WARN',
            'level': 'WARN',
            'detail': f'2문장 분리 부정-재정의 1건 ({not_a_ppun_hits[0]}) — 불필요한 수사적 부정-정정 여부 점검 권장',
        })
    short_not_a_paras = [pidx_sn for pidx_sn, st_sn in nar_paras_list if NOT_A_SHORT_PAIR_RE.search(st_sn)]
    short_not_a_w30 = max((sum(1 for b in short_not_a_paras if a <= b < a + 30) for a in short_not_a_paras), default=0)
    if short_not_a_w30 >= 3:
        flags.append({
            'code': 'NOT_A_SHORT_CLUSTER_WARN',
            'level': 'WARN',
            'detail': f'30문단 내 단문 부정-재정의(X가 아니었다. Y다.) {short_not_a_w30}회 집중 연타 — 직접 장면 진술로 분산 권장',
        })
    if total_chars >= 5000 and not_ab_nar_10k >= 10.5:
        flags.append({
            'code': 'NOT_AB_NAR_OVERUSE_FAIL',
            'level': 'FAIL',
            'detail': f'서술 내 부정-정정 대조 과밀 ({not_ab_nar_10k}/10k >= 10.5) — 단순 사실 부정 외 심리·주제 해설용 부정 대조 감산 필요',
        })
    elif total_chars >= 5000 and not_ab_nar_10k >= 6.5:
        flags.append({
            'code': 'NOT_AB_NAR_OVERUSE_WARN',
            'level': 'WARN',
            'detail': f'서술 내 부정-정정 대조 주의 ({not_ab_nar_10k}/10k >= 6.5, 기성 중앙 0.95) — 수사적 해설 부정 감산 권장',
        })

    # Two-sided dormant statistics envelopes (ai_style_ref_anon 44-work positive baseline: 0/44 FAIL)
    _nc_base = max(1, nar_chars_total)
    _sb_hits = (
        len(_ASC_SPATIAL_RE.findall(nar_joined_for_gul))
        + len(_ASC_LOC_PREP_RE.findall(nar_joined_for_gul))
        + len(_ASC_STATIVE_PASSIVE_RE.findall(nar_joined_for_gul))
        + len(_ASC_PROP_ACTION_RE.findall(nar_joined_for_gul))
    )
    stage_block_4sum_10k = round(10000.0 * _sb_hits / _nc_base, 2)
    _ss_cnt = 0
    for _sn in nar_only_all:
        _ws_n = [_ASC_TOK_CLEAN_RE.sub('', _w) for _w in _sn.split() if _ASC_TOK_CLEAN_RE.sub('', _w)]
        for _idx_w, _w in enumerate(_ws_n):
            if _w.endswith(('면서', '면서도')):
                _ss_cnt += 1
            elif _w.endswith('며') and len(_w) >= 2:
                _ss_cnt += 1
            if (not _w.endswith('자마자')) and _w.endswith('자') and len(_w) >= 2 and _w not in _ASC_NOUN_JA and not any(_w.endswith(_nj) for _nj in _ASC_NOUN_JA):
                _ss_cnt += 1
            if _idx_w > 0 and _w in ('채', '채로', '채였다', '채였고', '채이다'):
                _prev_c = ord(_ws_n[_idx_w - 1][-1]) - 0xAC00
                if 0 <= _prev_c < 11172 and (_prev_c % 28) == 4:
                    if not (_ws_n[_idx_w - 1] == '한' and _idx_w >= 2 and re.search(r'(?:집|건물|아파트|빌라|가옥|오두막|움막|초가|기와집|주택)$', _ws_n[_idx_w - 2])):
                        _ss_cnt += 1
    simul_stitch_10k = round(10000.0 * _ss_cnt / _nc_base, 2)
    conn_narr_100s = round(100.0 * sum(1 for _sn in nar_only_all if _ASC_INIT_CONN_RE.search(_sn.lstrip())) / max(1, len(nar_only_all)), 2) if nar_only_all else 0.0
    prog_go_iss_10k = round(10000.0 * len(_ASC_PROG_GO_ISS_RE.findall(nar_joined_for_gul)) / _nc_base, 2)
    simile_10k = round(10000.0 * len(_ASC_SIMILE_RE.findall(nar_joined_for_gul)) / _nc_base, 2)
    pure_nar_para_lens = [len(p_txt) for p_txt in paras if not quote_re.search(p_txt)]
    max_np_chars = max(pure_nar_para_lens, default=0)
    _no_end_p = sum(1 for p_txt in paras if not re.search(r'[.?!…”"\'’)\]」』~]\s*$', p_txt))
    _para_reliable = (statistics.mean(len(p_txt) for p_txt in paras) <= 600 and _no_end_p <= 0.10 * max(1, len(paras))) if paras else True

    if nar_chars_total >= 4000:
        if stage_block_4sum_10k >= 29.5:
            flags.append({
                'code': 'STAGE_BLOCK_CHOREO_OVERLOAD_WARN',
                'level': 'WARN',
                'detail': (
                    f'무대배치·소품동선 4종 합산 과밀 ({stage_block_4sum_10k}/10k >= 29.5; 기성 44편 [12.4~25.2], 최대 28.74) — '
                    '위치명사·정물수동(놓여/걸려 있었다)·소품조작 지시서 중계를 줄이고 시점 인물의 주관적 가치 판단·연상(REF)으로 치환 권장(단, 결단 직전에 조건절 손익계산표 패딩 금지)'
                ),
            })
        elif stage_block_4sum_10k < 7.0:
            flags.append({
                'code': 'STAGE_BLOCK_VACUUM_WARN',
                'level': 'WARN',
                'detail': f'공간·소품 물성 접지 과소 ({stage_block_4sum_10k}/10k < 7.0; 기성 최소 7.58) — 진공 대화를 피하고 현장 물성을 보강 권장',
            })
        if simul_stitch_10k >= 45.0:
            flags.append({
                'code': 'SIMUL_CLAUSE_STITCH_WARN',
                'level': 'WARN',
                'detail': (
                    f'문장 내 동시·즉각 용접(~며/~면서/~한 채/~자) 과밀 ({simul_stitch_10k}/10k >= 45.0; 기성 44편 중앙 24.1, 최대 53.1) — '
                    '한 문장에 동작 2개를 겹쳐 용접하는 대신 문장을 나누고 사유 담화접속으로 연결 권장'
                ),
            })
        if conn_narr_100s < 2.8:
            flags.append({
                'code': 'DISCOURSE_CONN_STARVATION_WARN',
                'level': 'WARN',
                'detail': (
                    f'서술 문두 담화접속 과소 ({conn_narr_100s}/100문장 < 2.8; 기성 44편 P10 3.66, 중앙 6.94, 사유 REF 중앙 13.8) — '
                    '행동(ACT) 문단 억지 삽입은 피하되 사유·역접 문단(REF)에서 잘려 나간 논리 관절(그러나/하지만/그러니/물론/다만) 복원 권장'
                ),
            })
        elif conn_narr_100s > 13.0:
            flags.append({
                'code': 'DISCOURSE_CONN_OVERLOAD_WARN',
                'level': 'WARN',
                'detail': f'서술 문두 접속어 과밀 ({conn_narr_100s}/100문장 > 13.0; 기성 P90 10.9) — 기계적 문두 접속어 감산 권장',
            })
        if prog_go_iss_10k < 6.0:
            flags.append({
                'code': 'DURATIVE_PROG_UNDERUSE_WARN',
                'level': 'WARN',
                'detail': (
                    f'지속상(~고 있었다) 과소 억제 ({prog_go_iss_10k}/10k < 6.0; 기성 44편 최소 5.80, 중앙 14.73) — '
                    '정물 수동태(놓여/꽂혀 있었다)나 ~한 채 우회 대신 자연스러운 진행 동작 복원 권장'
                ),
            })
        elif prog_go_iss_10k > 28.0:
            flags.append({
                'code': 'DURATIVE_PROG_OVERUSE_WARN',
                'level': 'WARN',
                'detail': f'지속상(~고 있었다) 과밀 ({prog_go_iss_10k}/10k > 28.0; 기성 P90 26.0) — 단정 과거형과 분산 권장',
            })
    if total_chars >= 12000 and _para_reliable and len(pure_nar_para_lens) >= 15 and max_np_chars < 400:
        flags.append({
            'code': 'PARA_BOX_UNIFORMITY_WARN',
            'level': 'WARN',
            'detail': (
                f'최장 서술 문단 호흡 부족 ({max_np_chars}자 < 400자; 기성 신뢰 38편 전원 >=403자, 중앙 765자) — '
                '전 문단이 150~350자 요약 상자로 균질화됨. 핵심 감각·사유 국면 2~4곳은 450~850자 심층 문단으로 호흡 유지 권장'
            ),
        })
    backroom_kit_n = len(BACKROOM_KIT_RE.findall(nar_joined_for_gul))
    backroom_kit_10k = round(10000.0 * backroom_kit_n / _nc_base, 2)
    epi_meta_n = len(EPI_META_RE.findall(nar_joined_for_gul))
    epi_meta_10k = round(10000.0 * epi_meta_n / _nc_base, 2)
    _econ_ledger_re = re.compile(
        r'(?:계약서?|정산금?|보증금|위약금|선금|잔금|환불|납기|단가|물량|출하량?|임대료?|임차|월세|전세|'
        r'중개인|공인중개사|지분|매출|수수료|견적|발주|입금|이체|계좌|통장|세금계산서|영수증|청구|공제|차감|약정|합의서|인수인계)'
    )
    _full_body_txt = '\n'.join(paras)
    _raw_nospace_len = max(1, len(re.sub(r'\s+', '', _full_body_txt)))
    econ_ledger_n = len(_econ_ledger_re.findall(_full_body_txt))
    econ_ledger_10k = round(10000.0 * econ_ledger_n / _raw_nospace_len, 2)
    _q1_slice = _full_body_txt[: max(1, len(_full_body_txt) // 5)]
    q1_econ_10k = round(10000.0 * len(_econ_ledger_re.findall(_q1_slice)) / max(1, len(re.sub(r'\s+', '', _q1_slice))), 2)
    _fb_len = max(1, len(_full_body_txt))
    max_q_econ_10k = round(
        max(
            (10000.0 * len(_econ_ledger_re.findall(_full_body_txt[int(_fb_len * qi / 5):int(_fb_len * (qi + 1) / 5)])) / max(1, len(re.sub(r'\s+', '', _full_body_txt[int(_fb_len * qi / 5):int(_fb_len * (qi + 1) / 5)]))))
            for qi in range(5)
        ),
        2,
    )
    _is_inst_prompt = bool(seed and seed.get('institutional_domain_prompt') is True)
    if (not _is_inst_prompt) and total_chars >= 5000:
        if econ_ledger_10k >= 28.0:
            flags.append({
                'code': 'ECON_LEDGER_OVERLOAD_FAIL',
                'level': 'FAIL',
                'detail': (
                    f'비제도 일반 서사의 계약·정산·물량·임대 회계 어휘 극단 과밀 ({econ_ledger_10k}/10k >= 28.0, Q1={q1_econ_10k}/10k; 기성 44편 중앙 0.52·최대 15.51) — '
                    '다중 선금 차감·단가·물량·보증금 산수 검산과 무대 뒤 기결 거래 전언을 걷어내고, 생업 조건은 단일 사실로 압축한 뒤 두 주연의 현재 대면 감정·행동 마찰로 전환 필요'
                ),
            })
        elif econ_ledger_10k >= 16.5 or q1_econ_10k >= 13.5 or max_q_econ_10k >= 42.0:
            flags.append({
                'code': 'ECON_LEDGER_OVERLOAD_WARN',
                'level': 'WARN',
                'detail': (
                    f'계약·정산·물량·보증금 회계 어휘 주의 (전체 {econ_ledger_10k}/10k, Q1 {q1_econ_10k}/10k, 최대분위 {max_q_econ_10k}/10k; 기성 44편 최대 15.51 / Q1 최대 9.18 / 단일분위 최대 38.99) — '
                    '반복 정산 산수 설명을 줄이고 주연 간 실시간 대면과 감각·내면으로 전환 권장'
                ),
            })
    _q45_inner_avg = round((quintile_inner_para_pct[3] + quintile_inner_para_pct[4]) / 2.0, 1)
    if (
        (not _is_deliberate_external)
        and (not part_mode)
        and total_chars >= 8000
        and nar_para_n >= 30
        and thought_judgment_sent_pct < 5.0
        and inner_para_pct < 24.0
        and _q45_inner_avg < 22.0
    ):
        flags.append({
            'code': 'INNER_HOLLOWING_FAIL',
            'level': 'FAIL',
            'detail': (
                f'내면 급락·무내면 절단 실패 (내면 문단 {inner_para_pct}% < 24.0% AND 생각·판단 문장 {thought_judgment_sent_pct}% < 5.0% AND 후반 Q4~Q5 평균 {_q45_inner_avg}% < 22.0%; 기성 44편 0/44) — '
                'Pass B 감산 뒤 무내면 사건 중계만 남기지 말고, 1:1 감상 꼬리표 대신 [주관 1~2문장(IN) → 비동시 구체 기억·타 생활권 사물·직업적 판단 버릇 횡단(T/HY) 2~5문장 → 결론 유예]로 내면 복원 필수'
            ),
        })
    elif (
        (not _is_deliberate_external)
        and (not part_mode)
        and seed
        and seed.get('input_mode') in ('PLOT_GIVEN', 'PLOT_PARTIAL')
        and total_chars >= 8000
        and nar_para_n >= 30
        and inner_para_pct < 24.0
    ):
        flags.append({
            'code': 'PLOT_GIVEN_INNER_COMPRESSION_WARN',
            'level': 'WARN',
            'detail': (
                f"PLOT_GIVEN 사건 중계 압박에 따른 내면 문단 위축 주의 ({inner_para_pct}% < 24.0%; 기성 89편 중앙 45.5%) — "
                "사건 문단 끝에 1:1 감상 꼬리표를 덧붙이지 말고, 화자 고유 목소리와 구체 기억·사물 횡단(T)으로 내면 굴절을 복원 권장"
            ),
        })
    # Q1(도입 20%) 배경·규칙·판례·연구 교과서 브리핑 연속 블록 검사 (human_full_710_rows / 기성 44편 0/44 FP)
    q1_expos_max_para = 0
    q1_expos_max_consec = 0
    q1_expos_tot = 0
    if (not part_mode) and total_chars >= 6000:
        _q1_cut = total_chars * 0.20
        _q1_seen = 0
        _q1_cur = 0
        for _p in paras:
            if _q1_seen >= _q1_cut:
                break
            if ('“' in _p) or ('"' in _p):
                _q1_cur = 0
                _q1_seen += len(_p)
                continue
            _p_exp = 0
            for _s in split_sentences(_p):
                _s = _s.strip()
                if len(_s) < 5:
                    continue
                if Q1_EXPOS_RULE_RE.search(_s) and not Q1_LIVE_SCENE_RE.search(_s):
                    _p_exp += 1
                    _q1_cur += 1
                    q1_expos_tot += 1
                    if _q1_cur > q1_expos_max_consec:
                        q1_expos_max_consec = _q1_cur
                else:
                    _q1_cur = 0
            if _p_exp > q1_expos_max_para:
                q1_expos_max_para = _p_exp
            _q1_seen += len(_p)
        if q1_expos_max_consec >= 4 or (q1_expos_max_para >= 5 and q1_expos_tot >= 7):
            flags.append({
                'code': 'Q1_EXPOSITION_BLOCK_FAIL',
                'level': 'FAIL',
                'detail': (
                    f'도입부(Q1) 배경·규칙·이론 브리핑 연속 과밀 (연속 {q1_expos_max_consec}문장, 단일 문단 최대 {q1_expos_max_para}문장, Q1 총 {q1_expos_tot}문장; 기성 44편 최대 consec=1·para=3·tot=3) — '
                    '프롬프트 설정·규칙을 Q1에 몰아 쓰지 말고 Q1(현장 단서 1개)→Q2(인물 충돌 속 규칙 마찰)→Q3(핵심 실물 제시)로 지연 분산 필수'
                ),
            })
        elif q1_expos_max_consec >= 3 or q1_expos_tot >= 6:
            flags.append({
                'code': 'Q1_EXPOSITION_BLOCK_WARN',
                'level': 'WARN',
                'detail': (
                    f'도입부(Q1) 배경·규칙 설명 밀집 주의 (연속 {q1_expos_max_consec}문장, 단일 문단 최대 {q1_expos_max_para}문장, Q1 총 {q1_expos_tot}문장; 기성 44편 최대 3) — '
                    '한 문단 내 BG/KN을 3문장 이하로 끊고 감각(PE)·행동(EV)·대면 속으로 분산 권장'
                ),
            })
    # Non-blocking flat/event-locked interiority & sentence-clipping diagnostics (89-work baseline)
    _mem_cue_n = len(re.findall(r'(?:그때|예전|어릴\s*적|기억|떠올|오래전|옛날|전에도|언젠가|처음으로)', _full_body_txt))
    _unsaid_corr_n = len(re.findall(r'(?:(?<![가-힣])아니,\s|말을\s*(?:하지\s*않|삼켰|삼키|아꼈|참았)|입\s*밖으로|속으로|어쩐지|이상하게도?|차마|문득|어쩌면)', _full_body_txt))
    non_sync_mem_10k = round(10000.0 * _mem_cue_n / _raw_nospace_len, 2)
    unsaid_corr_10k = round(10000.0 * _unsaid_corr_n / _raw_nospace_len, 2)
    if (not _is_deliberate_external) and total_chars >= 10000 and non_sync_mem_10k < 6.5 and unsaid_corr_10k < 4.6:
        flags.append({
            'code': 'EVENT_LOCKED_FLAT_INTERIOR_WARN',
            'level': 'WARN',
            'detail': (
                f"사건-동시 직결형 납작 내면 의심 (비동시 기억 단서 {non_sync_mem_10k}/10k < 6.5 [기성 89편 P50 15.01], 미발화·자기교정 {unsaid_corr_10k}/10k < 4.6 [기성 P50 5.53]) — "
                "내면이 현재 사건의 1:1 진행 해설에만 묶여 있을 수 있음. 이종 생활권 정동 침투·시차 기억·미발화 방어 굴절을 장면 안에 직조 권장(문단 끝 감상 꼬리표 덧붙이기 금지)"
            ),
        })
    if len(nar_lens) >= 50 and nar_cv < 0.455:
        flags.append({
            'code': 'NAR_RHYTHM_CLIPPED_WARN',
            'level': 'WARN',
            'detail': (
                f"서술 문장 길이 진폭 과소·균일 단문화 주의 (nar_cv={nar_cv:.3f} < 0.455; 기성 89편 P10 0.52·P50 0.62) — "
                "방어적 중문 토막 내기를 줄이고 핵심 감각·사유 국면에서 75~115자 다절 호흡문과 짧은 단문의 낙차 확보 권장"
            ),
        })
    if nar_chars_total >= 4000:
        if backroom_kit_10k >= 16.5:
            flags.append({
                'code': 'BACKROOM_KIT_CLICHE_FAIL',
                'level': 'FAIL',
                'detail': (
                    f'회색 기관·지하실·소품 세트장 편중 과밀 ({backroom_kit_10k}/10k >= 16.5; 기성 44편 중앙 0.58·최대 6.88) — '
                    '복도/지하/철문/선반/상자/모니터/봉투/카디건 같은 동일 무대 세트 도배를 벗어나 작품 고유의 살아 있는 생활 공간으로 확장 필요'
                ),
            })
        elif backroom_kit_10k >= 10.0:
            flags.append({
                'code': 'BACKROOM_KIT_CLICHE_WARN',
                'level': 'WARN',
                'detail': (
                    f'회색 기관·지하실·소품 세트장 편중 주의 ({backroom_kit_10k}/10k >= 10.0; 기성 44편 최대 6.88) — '
                    '작품 간 반복되는 회색 후면 공간·소품 세트를 덜어내고 고유 생활 현장 감각으로 분산 권장'
                ),
            })
        if epi_meta_10k >= 5.0:
            flags.append({
                'code': 'EPISTEMIC_META_OVEREXPLAIN_WARN',
                'level': 'WARN',
                'detail': (
                    f'추론·검산 메타 어휘 과밀 ({epi_meta_10k}/10k >= 5.0; 기성 44편 중앙 1.11·최대 4.79) — '
                    '혼자 계산·역산·증명·깨달음을 요약하는 대신 인물의 살아 있는 대면·충돌 장면으로 전환 권장'
                ),
            })

    fail_n = sum(1 for f in flags if f['level'] == 'FAIL')
    warn_n = sum(1 for f in flags if f['level'] == 'WARN')
    verdict = 'FAIL' if fail_n > 0 else 'PASS'
    return {
        'verdict': verdict,
        'fail_count': fail_n,
        'advisory_warn_count': warn_n,
        'profile': profile,
        'part_mode': part_mode,
        'length_scale_factor': round(len_scale, 3),
        'body_chars': total_chars,
        'paragraph_n': len(paras),
        'nar_para_n': nar_para_n,
        'sentence_n': len(all_sents),
        'nar_sentence_n': len(nar_sents),
        'nar_mean': round(nar_mean, 2),
        'nar_cv': round(nar_cv, 3),
        'nar_le20_pct': nar_le20_pct,
        'nar_gt50_pct': nar_gt50_pct,
        'nar_mid_25_48_pct': nar_mid_25_48_pct,
        'quoted_utterance_n': len(quote_utts),
        'quote_para_n': q_para_n,
        'emb_quote_para_pct': emb_quote_para_pct,
        'haeyo_hae_clash_n': haeyo_hae_clash_n,
        'quintile_inner_para_pct': quintile_inner_para_pct,
        'q_events': q_events,
        'q_direct_hits': q_direct_hits,
        'q_dir_pct': q_dir_pct,
        'mid_q_events': mid_q_events,
        'mid_q_dir_pct': mid_q_dir_pct,
        'max_inst_consec_sents': max_inst_run,
        'tell_cue_n': len(tell_hits),
        'tell_per10k': tell_per10k,
        'asym_polite_alt_ratio': alt_ratio,
        'inner_para_pct': inner_para_pct,
        'go_comma_pct': go_comma_pct,
        'de_comma_pct': de_comma_pct,
        'tot_stitch_pct': tot_stitch_pct,
        'open10_stitch': open10_stitch,
        'abort_end_n': abort_end_n,
        'abort_end_pct': abort_end_pct,
        'open15_abort_n': open15_abort_n,
        'd_only_para_pct': d_only_para_pct,
        'calc_tic_n': calc_tic_n,
        'calc_tic_per10k': calc_tic_per10k,
        'stage_dir_n': stage_dir_n,
        'stage_dir_10k': stage_dir_10k,
        'stage_dir_counts': stage_dir_counts,
        'somatic_calque_tic_n': somatic_calque_tic_n,
        'somatic_calque_tic_10k': somatic_calque_tic_10k,
        'digit_year_tic_n': digit_year_tic_n,
        'j3_spec_n': j3_spec_n,
        'j3_spec_10k': j3_spec_10k,
        'dial_written_tic_n': dial_written_tic_n,
        'emo_fix_para_n': emo_fix_para_n,
        'top_prop_name': top_prop_name,
        'top_prop_emo_n': top_prop_emo_n,
        'top_prop_emo_pct': top_prop_emo_pct,
        'top_prop_emo_10k': top_prop_emo_10k,
        'top_prop_w20': top_prop_w20,
        'cal_stamp_n': cal_stamp_n,
        'cal_header_n': cal_header_n,
        'clim_quote_pct': clim_q_pct,
        'clim_retro_confess_n': clim_retro_n,
        'dial_thesis_hedge_n': dial_hedge_n,
        'not_ab_nar_10k': not_ab_nar_10k,
        'abs_verb_assembly_n': len(abs_verb_hits),
        'top_appraisal_name': top_app_name,
        'top_appraisal_n': top_app_n,
        'top_appraisal_10k': top_app_10k,
        'top_appraisal_w25': top_app_w25,
        'para_emo_tail_n': para_emo_tail_n,
        'para_emo_tail_pct': para_emo_tail_pct,
        'dial_short_an_100q': dial_short_an_100q,
        'dial_multi_an_pct': dial_multi_an_pct,
        'dial_clip_go_pct': dial_clip_go_pct,
        'em_dash_n': em_dash_n,
        'em_dash_spaced_n': em_dash_spaced_n,
        'dial_hapsho_of_polite_pct': dial_hapsho_of_polite_pct,
        'dial_ban_true_a_pct': dial_ban_true_a_pct,
        'dial_ban_jima_pct': dial_ban_jima_pct,
        'gnomic_bare_an_n': gnomic_bare_an_n,
        'gnomic_pred_bare_n': gnomic_pred_bare_n,
        'explicit_break_n': explicit_break_n,
        'short_break_sandwich_n': short_break_sandwich_n,
        'gullyeotda_all_n': gullyeotda_all_n,
        'gullyeotda_cliche_n': gullyeotda_cliche_n,
        'numeral_mismatch_n': numeral_mismatch_n,
        'bitter_cliche_n': bitter_cliche_n,
        'ai_stage_bucket_n': ai_stage_bucket_n,
        'ai_stage_bucket_10k': ai_stage_bucket_10k,
        'webnovel_climax_tic_n': webnovel_climax_tic_n,
        'weekday_diary_stamp_n': weekday_diary_stamp_n,
        'dial_backstory_qa_n': dial_backstory_qa_n,
        'body_mime_sent_pct': body_mime_sent_pct,
        'thought_judgment_sent_pct': thought_judgment_sent_pct,
        'thought_to_mime_ratio': thought_to_mime_ratio,
        'crowd_broadcast_n': crowd_broadcast_n,
        'genre_stratified_profile': genre_profile,
        'inline_dialogue_n': inline_dialogue_n,
        'claude_numeral_calque_n': claude_numeral_calque_n,
        'telegraphic_frag_pct': telegraphic_frag_pct,
        'imuro_weld_n': imuro_weld_n,
        'c_choke': c_choke,
        'gpt_subj_open_pct': gpt_subj_open_pct,
        'gpt_adj_subj_pct': gpt_adj_subj_pct,
        'gpt_saram_10k': gpt_saram_10k,
        'gpt_de_10k': gpt_de_10k,
        'gpt_saram_de_10k': gpt_saram_de_10k,
        'gpt_conn_100s': gpt_conn_100s,
        'gpt_open8_pres_n': gpt_open8_pres_n,
        'gpt_dial_pct': gpt_dial_pct,
        'gpt_mt_dial_blocks': gpt_mt_dial_blocks,
        'single_ep_pct': single_ep_pct,
        'late_q5_pct': late_q5_pct,
        'motif_mean_gap_pct': motif_mean_gap_pct,
        'motif_gap_cv': eco['motif_gap_cv'],
        'motif_gap_bands': eco['motif_gap_bands'],
        'meas_all_10k': meas_all_10k,
        'meas_q1_10k': meas_q1_10k,
        'meas_q_max_10k': meas_q_max_10k,
        'pretag_dial_pct': pretag_dial_pct,
        'time_open_para_pct': time_open_para_pct,
        'direct_lecture_n': direct_lecture_n,
        'act_mean': act_mean,
        'ref_mean': ref_mean,
        'nom_relay_10k': nom_relay_10k,
        'socratic_alt_n': socratic_alt_n,
        'stage_uncov_10k': stage_uncov_10k,
        'dial_parasitic_mime_10k': dial_parasitic_mime_10k,
        'calque_fidget_n': calque_fidget_n,
        'micro_anat_10k': micro_anat_10k,
        'holistic_to_micro': holistic_to_micro,
        'inner_modal_only_pct': inner_modal_only_pct,
        'not_a_ppun_n': not_a_ppun_n,
        'short_not_a_w30': short_not_a_w30,
        'stage_block_4sum_10k': stage_block_4sum_10k,
        'simul_stitch_10k': simul_stitch_10k,
        'conn_narr_100s': conn_narr_100s,
        'max_np_chars': max_np_chars,
        'prog_go_iss_10k': prog_go_iss_10k,
        'simile_10k': simile_10k,
        'backroom_kit_10k': backroom_kit_10k,
        'epi_meta_10k': epi_meta_10k,
        'econ_ledger_10k': econ_ledger_10k,
        'q1_econ_10k': q1_econ_10k,
        'max_q_econ_10k': max_q_econ_10k,
        'q1_expos_max_para': q1_expos_max_para,
        'q1_expos_max_consec': q1_expos_max_consec,
        'q1_expos_tot': q1_expos_tot,
        'seed_metrics': seed_metrics,
        'flags': flags,
    }


def verify_corpus(corpus_dir: pathlib.Path, as_json: bool = False, profile: str = 'gemini') -> int:
    # Exclude negative-control subdirectory ('기타') so corpus calibration strictly evaluates the positive model works (44 works).
    files = sorted([
        p for p in corpus_dir.rglob('*')
        if p.is_file()
        and '기타' not in p.relative_to(corpus_dir).parts
        and (p.suffix in ('.md', '.txt') or p.name.endswith('.body.json'))
    ])
    fails = []
    warns = collections.Counter()
    for p in files:
        if p.name.endswith('.body.json'):
            raw_obj = json.loads(p.read_text('utf-8-sig'))
            raw_txt = '\n'.join(x['text'] for x in raw_obj if isinstance(x, dict) and x.get('text'))
            res = analyze_text(raw_txt, seed=None, strip_short_header=False, profile=profile)
        else:
            res = analyze_text(p.read_text('utf-8-sig', errors='ignore'), seed=None, strip_short_header=True, profile=profile)
        for fl in res['flags']:
            if fl['level'] == 'FAIL':
                fails.append((p.name, fl['code'], fl['detail']))
            elif fl['level'] == 'WARN':
                warns[fl['code']] += 1
    out = {
        'corpus_dir': str(corpus_dir),
        'profile': profile,
        'files_checked': len(files),
        'fail_count': len(fails),
        'fails': [{'file': f, 'code': c, 'detail': d} for f, c, d in fails],
        'warn_counts': dict(warns.most_common()),
        'pass': len(fails) == 0,
    }
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"CORPUS_VERIFY(profile={profile}): checked={len(files)}, fail_count={len(fails)}, warns={dict(warns)}")
        for f, c, d in fails:
            print(f"  FAIL {f}: {c} — {d}")
    return 0 if len(fails) == 0 else 1


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    ap = argparse.ArgumentParser(description='계량소설론(Gemini) v69 Gemini 전용 · 122편 비선형 분량 스케일링 귀납 게이트 검증기')
    ap.add_argument('body', nargs='?', help='Plain-text novel body path')
    ap.add_argument('--seed', default='', help='Optional 00_의도명세.json path')
    ap.add_argument('--profile', default='gemini', choices=['gemini'], help='집필 프로필 (Gemini 전용)')
    ap.add_argument('--part-mode', action='store_true', help='중·장편 개별 Part(~20k) 단위 검증 모드 (전편 분량·최종 클라이맥스 체크 유예)')
    ap.add_argument('--verify-corpus', default='', help='Cross-validate all .md/.txt works in a directory (expect 0 FAIL)')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    if args.verify_corpus:
        sys.exit(verify_corpus(pathlib.Path(args.verify_corpus), as_json=args.json, profile=args.profile))

    if not args.body:
        ap.error('Provide either body path or --verify-corpus <dir>.')

    seed = json.loads(pathlib.Path(args.seed).read_text(encoding='utf-8-sig')) if args.seed else None
    res = analyze_text(pathlib.Path(args.body).read_text(encoding='utf-8-sig'), seed=seed, profile=args.profile, part_mode=args.part_mode)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"[{res['verdict']}|fail={res['fail_count']},warn={res['advisory_warn_count']}|profile={args.profile}] chars={res['body_chars']} paras={res['paragraph_n']} "
            f"nar_mean={res['nar_mean']} nar_cv={res['nar_cv']} inner={res['inner_para_pct']}% embQ={res['emb_quote_para_pct']}% regClash={res['haeyo_hae_clash_n']} "
            f"Q->dir={res['q_dir_pct']}% climQ={res['clim_quote_pct']}% clim_retro={res['clim_retro_confess_n']} "
            f"C_choke={res['c_choke']} gnomic={res['gnomic_pred_bare_n']}(an={res['gnomic_bare_an_n']}) breaks={res['explicit_break_n']} gul={res['gullyeotda_all_n']}({res['gullyeotda_cliche_n']}) num_err={res['numeral_mismatch_n']} bitter={res['bitter_cliche_n']} stage_bkt={res['ai_stage_bucket_n']} wn_tic={res['webnovel_climax_tic_n']} wk_stamp={res['weekday_diary_stamp_n']} qa_brief={res['dial_backstory_qa_n']} th/mime={res['thought_judgment_sent_pct']}%/{res['body_mime_sent_pct']}%({res['thought_to_mime_ratio']}x) crowd={res['crowd_broadcast_n']} inline_d={res['inline_dialogue_n']} "
            f"subj={res['gpt_subj_open_pct']}% saram_de={res['gpt_saram_de_10k']} conn={res['gpt_conn_100s']} "
            f"DI={res['gpt_dial_pct']}%({res['gpt_mt_dial_blocks']}blk) tail={res['para_emo_tail_pct']}% "
            f"singleEp={res['single_ep_pct']}% lateQ5={res['late_q5_pct']}% meas={res['meas_all_10k']}(Q1={res['meas_q1_10k']}) pretag={res['pretag_dial_pct']}% tOpen={res['time_open_para_pct']}% dLec={res['direct_lecture_n']} nomRelay={res['nom_relay_10k']} dMime={res['dial_parasitic_mime_10k']} cf={res['calque_fidget_n']} notAPpun={res['not_a_ppun_n']} sb4={res['stage_block_4sum_10k']} ss4={res['simul_stitch_10k']} cNarr={res['conn_narr_100s']} maxNP={res['max_np_chars']} prog={res['prog_go_iss_10k']}"
        )
        for f in res['flags']:
            print(f"  - {f['level']} {f['code']}: {f['detail']}")
    sys.exit(1 if res['verdict'] == 'FAIL' else 0)


if __name__ == '__main__':
    main()
