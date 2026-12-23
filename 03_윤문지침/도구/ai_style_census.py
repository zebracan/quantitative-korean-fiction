"""AI 특유 반복 문체 전수 계량(윤문지침 8~11절 보조 도구). 판정은 하지 않는다. 적중에는 오탐이 섞이니 문장을 읽고 가린다.
Python 3 표준 라이브러리만 쓴다. 기존 body_only.py, tung_census.py, tung_census2.py, 작업실\\도구\\tung_remeasure.py와 독립이며 그 도구들의 입출력을 바꾸지 않는다.

사용
  python ai_style_census.py <원고.txt> [출력.txt] [--person 1|3]
      원고 하나를 재고, 같은 폴더의 ai_style_ref44.json(기성작가 44편을 이 도구로 잰 분포)과 대조한다.
      출력: 지표표(값, 기준 편의 P10~P90, 최소~최대, 판정), 0건 원칙 항목과 상한 항목의 적중 문장 목록.
  python ai_style_census.py --build-ref <기성작가 폴더> [출력.json]
      기성작가 폴더(기준작가 A\\, 기준작가 B\\의 .md)를 같은 정의로 재어 참조 분포를 만든다. 인칭은 자동 판별(--person으로 바꿀 수 없음).
  python ai_style_census.py --table <원고 또는 폴더> ... [--out 표.tsv]
      여러 원고의 지표를 한 표로 적는다(판정 없이 값과 범위 밖 표시만).

입력 형식
  .txt 원고: 첫 줄 제목, 빈 줄로 나뉜 문단, 구획 표지 '＊' 또는 숫자만 있는 줄, 끝의 '* ' 주석(각주 포함)은 뺀다. 각주 표지 ¹⁾ 등은 지운다.
  .md(기성작가): YAML 머리말, '# 제목', '작가:' 줄, '## 주' 이하, 구분선(*, ***, ---, 숫자 줄)은 뺀다.
  대사는 “ ”, " " 안의 글이다. ‘ ’는 서술 안의 인용으로 보고 서술에 둔다.

정의는 하이드로젠 개정후보(완성물\\하이드로젠\\후속지침 개정후보.md)의 지표 이름을 따르되, 형태소 분석기 없이 정규식으로 다시 정의했다.
그래서 개정후보에 적힌 38편 수치와 이 도구의 38편 수치는 같은 이름이라도 값이 다를 수 있다. 판정은 반드시 이 도구가 같은 정의로 잰
ai_style_ref38.json과 비교한다(서로 다른 정의의 수치를 섞지 않는다).

2026-11-19 변경(윤문지침 48루프 개정, 판정은 작업실의 25_선행후행_교정_48루프): 기준 파일을 기성작가 44편(ai_style_ref44.json)으로 바꾸고
ai_style_ref38.json은 남겼다. 하한을 없앤 넷(FLOOR_OFF)은 '과소' 대신 '참고(하한 없음)'로 내고 과소 수에 넣지 않는다. 정규식(지표의 정의)은 그대로다.
"""
import sys
sys.dont_write_bytecode = True
import json
import math
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parent / '참조통계_익명요약/ai_style_ref_anon.json'
# 2026-11-19 하한을 없앤 넷(후행 0-3, 3-3): P10 아래여도 '과소'로 세지 않는다.
FLOOR_OFF = {'end_question_pct', 'comma_per1k', 'clean_frag_pct', 'np_frag_mod_10k'}
# 2026-11-19 사람 기준 44편(후행 1-4 ⑪ ⑱): 0건이던 두 항목의 편당 상한
ZERO_CAP = {'gotjang': 2, 'mulreona': 1}

# ---------------------------------------------------------------- 읽기와 분절

SUP = re.compile(r'[⁰¹²³⁴⁵⁶⁷⁸⁹]+⁾')


def load_paragraphs(path):
    raw = Path(path).read_text(encoding='utf-8-sig').replace('\r\n', '\n')
    lines = raw.split('\n')
    if path.suffix.lower() == '.md':
        if lines and lines[0].strip() == '---':
            j = 1
            while j < len(lines) and lines[j].strip() != '---':
                j += 1
            lines = lines[j + 1:]
        out = []
        for l in lines:
            s = l.strip()
            if re.match(r'^##\s*주', s):
                break
            out.append(l)
        lines = out
        paras, cur = [], []
        for l in lines:
            s = l.strip()
            if not s:
                if cur:
                    paras.append(' '.join(cur))
                    cur = []
                continue
            if s.startswith('#') or s.startswith('작가:') or re.fullmatch(r'[*＊\-–—·\s]+|\d+|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+\.?', s):
                if cur:
                    paras.append(' '.join(cur))
                    cur = []
                continue
            cur.append(s)
        if cur:
            paras.append(' '.join(cur))
    else:
        while lines and (not lines[-1].strip() or lines[-1].startswith('* ')):
            lines.pop()
        paras = []
        first_nonempty_seen = False
        for l in lines:
            s = l.strip()
            if not s or s == '＊' or s.isdigit():
                continue
            if not first_nonempty_seen:
                first_nonempty_seen = True
                if s.startswith('#') or (len(s) <= 25 and not s.endswith(('.', '?', '!', '”', '"', '’', '…'))):
                    continue
            paras.append(s)
    return [SUP.sub('', p) for p in paras]


def spans(p):
    """문단을 (kind, text) 조각으로 나눈다. kind: 'n' 서술, 'd' 대사."""
    out, buf, mode = [], [], 'n'
    i = 0
    while i < len(p):
        c = p[i]
        if mode == 'n' and c in '“"':
            if buf:
                out.append(('n', ''.join(buf)))
            buf, mode = [], 'd'
        elif mode == 'd' and (c == '”' or (c == '"')):
            out.append(('d', ''.join(buf)))
            buf, mode = [], 'n'
        else:
            buf.append(c)
        i += 1
    if buf:
        out.append((mode, ''.join(buf)))
    return out


SENT = re.compile(r'.+?(?:[.?!…]+(?=\s|$)|$)', re.S)


def split_sents(t):
    t = t.strip()
    if not t:
        return []
    res = [m.group(0).strip() for m in SENT.finditer(t)]
    return [s for s in res if re.search(r'[가-힣A-Za-z0-9]', s)]


TOK_CLEAN = re.compile(r'^[^가-힣A-Za-z0-9]+|[^가-힣A-Za-z0-9]+$')


def toks(s):
    return [TOK_CLEAN.sub('', w) for w in s.split() if TOK_CLEAN.sub('', w)]


def jong(ch):
    c = ord(ch) - 0xAC00
    return c % 28 if 0 <= c < 11172 else -1


class Doc:
    def __init__(self, path):
        self.path = Path(path)
        self.paras = load_paragraphs(self.path)
        self.P = []  # 문단: dict(spans, narr_sents, dial_sents, all_sents, is_dial)
        for p in self.paras:
            sp = spans(p)
            ns, ds, alls = [], [], []
            for k, t in sp:
                ss = split_sents(t)
                alls += [(k, s) for s in ss]
                (ns if k == 'n' else ds).extend(ss)
            self.P.append({'text': p, 'spans': sp, 'narr': ns, 'dial': ds, 'all': alls,
                           'is_dial': any(k == 'd' for k, _ in sp)})
        self.full = '\n'.join(self.paras)
        self.narr = '\n'.join(t for P in self.P for k, t in P['spans'] if k == 'n')
        self.full_chars = sum(len(p) for p in self.paras)
        self.narr_chars = sum(len(t) for P in self.P for k, t in P['spans'] if k == 'n')
        self.narr_sents = [s for P in self.P for s in P['narr']]
        self.all_sents = [s for P in self.P for _, s in P['all']]
        self.np = [P for P in self.P if not P['is_dial'] and P['narr']]
        self.dp = [P for P in self.P if P['is_dial']]
        # 문단 경계 신뢰도: 변환 중 문단이 합쳐졌거나(평균 600자 초과) 줄이 문장 중간에서 끊긴(10% 초과) 원문은 문단 지표에서 뺀다.
        pc = [len(p) for p in self.paras] or [0]
        no_end = sum(1 for p in self.paras if not re.search(r'[.?!…”"\'’)\]」』~]\s*$', p))
        self.para_reliable = statistics.mean(pc) <= 600 and no_end <= 0.10 * max(1, len(self.paras))


# ---------------------------------------------------------------- 정규식 묶음

def rx(s):
    return re.compile(s)


B = r'(?<![가-힣])'
E = r'(?![가-힣])'
PART = r'(?:이|가|을|를|은|는|도|만|에|에서|에게|의|으로|로|과|와|까지|부터|조차|마저|이나|나|이라도|라도)?'

LEX = {
    # A3 색채·재질·비유
    'color': rx(B + r'(?:검은|검게|검고|까만|까맣|하얀|하얗|흰|희고|희게|노란|노랗|누런|파란|파랗|푸른|푸르|새파|빨간|빨갛|붉은|붉게|새빨|초록|녹색|연두|회색|잿빛|갈색|분홍|보라|주황|은색|은빛|금색|금빛|하늘색|남색|검정|하양|흑백|짙은 [가-힣]+색|[가-힣]{1,2}색(?:이|을|의|으로|과|은|도)?' + E + ')'),
    'material': rx(B + r'(?:플라스틱|알루미늄|아크릴|스테인리스|스텐|고무|철제|합판|스티로폼|우레탄|폴리에스터|폴리|라텍스|베니어)'),
    'simile': rx(r'처럼|듯이|마냥|듯한' + E),
    # A4 소품·신체
    'prop_action': rx(B + r'(?:꺼냈|꺼내|꺼낸|내밀|내민|밀어 놓|밀어놓|밀었|내려놓|올려놓|집어 들|집어들|건넸|건네|들어 올|쥐여 주|움켜쥐)'),
    'k_hands_eyes': rx(B + r'(?:엄지|검지|중지|약지|새끼손가락|손가락|손끝|손목|손등|손바닥|손톱|손마디|발목|발끝|발가락|미간|눈썹|눈꺼풀|속눈썹|입꼬리|관자놀이|목울대|턱끝|콧등|콧날|귓불|눈가|입가)'),
    'body_cliche': rx(r'등줄기|등골이 (?:서늘|오싹)|심장이 (?:내려앉|쿵|철렁)|가슴이 (?:철렁|내려앉)|숨을 (?:고르|골|삼키|들이쉬|죽이)|마른침|침을 삼키|입술을 (?:깨물|짓씹)|어금니를 (?:깨물|물)|주먹을 (?:쥐|꽉)|고개를 끄덕|눈시울|목이 (?:메|잠기)|숨이 멎|식은땀'),
    # A5·A6·A7·A9
    'adv_ai': rx(B + r'(?:조용히|가볍게|미세하게|차분히|고스란히|거짓말처럼|담담히|담담하게)' + E),
    'ordinal': rx(B + r'(?:(?:첫|두|세|네|다섯|여섯|일곱|여덟|아홉|열|열한|열두|스무|몇|\d+)\s?번째|첫째|둘째|셋째|넷째|다섯째|단 한' + E + r')'),
    'clock': rx(r'\d{1,2}:\d{2}|' + B + r'(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|열한|열두|\d{1,2})\s?시\s?(?:반|정각|\d{1,2}\s?분|(?:일|이|삼|사|오|육|칠|팔|구|십)+\s?분)'),
    # B
    'spatial': rx(r'모서리|구석|귀퉁이|가장자리|안쪽|바깥|너머|앞쪽|뒤쪽|왼쪽|오른쪽|맞은편|한쪽|끝자락'),
    'loc_prep': rx(B + r'(?:아래|밑|위|옆|뒤|앞)(?:에서|에다|에|으로|로|의|쪽)' + E),
    'stative_passive': rx(B + r'(?:놓여|적혀|걸려|꽂혀|박혀|남아|열려|담겨|쓰여|붙어|매달려|찍혀|깔려|덮여|쌓여|세워져|잠겨|접혀|펼쳐져)\s?있'),
    'ai_adj': rx(B + r'(?:낡은|얇은|묵직한|묵직하게|투박한|헐거운|어수선한|서늘한|서늘하게|미지근한|미지근해진|미지근하게|눅눅한|눅눅하게|반듯한|반듯하게|선명한|선명하게|옅은|조촐한|뻣뻣하게|뻣뻣한)' + E),
    'naranhi': rx(r'나란히'),
    'hand_all': rx(B + r'(?:손가락|손끝|엄지|주먹|손)(?=[이가을를은는도만에의으로과와]|\s|$|[,.])'),
    'gaze_verbs': rx(r'내려다보|내려다봤|올려다보|올려다봤|돌아보|돌아봤|곁눈질|힐끗|힐끔|훑어보|훑어봤'),
    'sino_verbs': rx(r'확인했|실감했|요청했|결심했|포기했|인지했|파악했|감지했|체감했|간파했'),
    # C
    'prog_go_iss': rx(r'고 있(?:었|다|는|던|어|을|으)'),
    'two_num_det': rx(B + r'(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|스무|서른|몇|\d+)\s?(?:개|장|권|병|잔|벌|켤레|자루|통|봉지|상자|묶음|알|그루|송이|마리|척|조각|가닥|덩이|뭉치|짝|쌍)' + E),
    'ai_adv2': rx(B + r'(?:나란히|번갈아|그제야|결국|더구나|유난히|어쩐지)' + E),
    # L4
    'pal_noun': rx(B + r'(?:양팔|팔목|팔꿈치|팔뚝|팔)(?:이|을|를|은|는|도|만|에|에서|의|으로|로|과|와)' + E),
    'hand_sub': rx(B + r'(?:손마디|팔목|손아귀)' + PART + E),
    'keut_time': rx(r'[가-힣](?<=[간난단란만반산안잔찬탄한던은는진친긴린빈신핀운문준순춘인]) 끝에' + E),
    'missing_ui_body': rx(B + r'그 (?:손|손등|손끝|손가락|어깨|등|얼굴|눈|목|팔|발|무릎|이마|뺨|머리|입술)(?:에|에서|으로|로|을|를|이|가)' + E),
    'comma_after_simile': rx(r'(?:처럼|듯이),'),
    'office_doc': rx(B + r'(?:장부|종이|공책|서명|연필|여백|기록|사본)'),
    'measure_verbs': rx(B + r'(?:쟀|재었|재고|재는|재던|재며|재면|재어|재 보|재보|잰다|잴|적었|적고|적는|적던|적어 (?:두|넣|놓|주|보|내)|적힌|적혀|적히|그었|그어|긋|셌|세었|세어|세고 있|세던|세며|훑)'),
    'vv_jae': rx(B + r'(?:쟀|재었|재고|재는|재던|재며|재면|재어|재 보|재보|잰다|잴)' + E),
    'mech_verbs': rx(B + r'(?:고쳤|고치|고쳐|폈|펴고|펴서|펴며|펴 |펼쳤|펼치|펼쳐|접었|접고|접어|접는|접힌|덮었|덮고|덮어|덮는|넘겼|넘기|넘겨|짚었|짚고|짚어|짚는|짚으|물러나|물러났|거두|거뒀|거둬|거둔)'),
    'ai_adv_l4': rx(B + r'(?:곧장|도로|거꾸로|마주|끝내|거듭)' + E),
    'jagi': rx(B + r'자기(?:가|는|를|의|도|에게|한테|만|와|랑|로|가|자신)?' + E),
    'malkkeut': rx(r'말끝'),
    'hal_il_anieot': rx(r'[할될볼줄] 일이 아니었'),
    # L5
    'gaunde_all': rx(B + r'가운데'),
    'l5_repl': rx(r'가늠|헤아리|헤아려|헤아렸|헤아린|더듬'),
    'chaengi': rx(r'챙기|챙겨|챙겼|챙긴'),
    'col_body': rx(r'(?:몸|허리)을 (?:숙이|숙였|숙여)|눈을 (?:들|옮기|옮겼)|손을 (?:내저|내젓)|발걸음을 (?:떼|뗐)'),
    'col_ip': rx(r'입을 (?:다물|다문|닫|떼|뗐)'),
    'ol_col': rx(r'(?:입|이름)(?:에|을) 올리|(?:입|이름)(?:에|을) 올렸|이름을 (?:쓰|썼|적)'),
    'rhet_q': rx(r'(?:겠는가|말인가|않는가|아닌가)\?'),
}

ZERO = {  # 개정후보에서 '0건' 또는 '편당 1회'로 정한 표현. 38편 실측으로 기준을 다시 정한다(build_ref).
    'gotjang': rx(B + r'곧장' + E),
    'mulreona': rx(r'물러나|물러났'),
    'arm_fine': rx(B + r'(?:팔|팔목|팔뚝|양팔)\s?(?:끝|마디|끄트머리)'),
    'e_da_reum_eop': rx(r'에 다름(?:이)? (?:없|아니)'),
    'gaunde_among': rx(B + r'(?:그|둘|셋|사람|서류|물건|그들|우리|이들|그것들|여럿|몇)(?:\s?중)?\s?가운데'),
    'hankyeon': rx(B + r'한\s?켠'),
    'calque_jari': rx(r'자리를 지키|자리 지키'),
    'calque_walk': rx(r'걸어 나오|걸어 나왔|걸어 나와|걸어 나가|걸어 나갔|걸어 가(?:[는고서며다던]|$|\s)|걸어 갔'),
    'calque_jiche': rx(r'지체 없이'),
    'soejogak': rx(r'쇳조각처럼'),
    'midong': rx(r'미동도 하지 않|미동 없이|미동조차'),
    'no_blink': rx(r'눈(?:도| 한 번) 깜(?:박|빡)이지 않'),
    'gi_bappeuge': rx(r'기(?:가)? 바쁘게'),
    'minnat': rx(r'민낯'),
    'jaro_jaen': rx(r'자로 잰'),
    'hanchido': rx(r'한 치도'),
    'moksori_natchu': rx(r'목소리를 낮추|목소리를 낮췄|목소리를 낮춰'),
    'dorieo': rx(B + r'(?:도리어|되려)' + E),
    'double_passive': rx(r'(?:쓰여|보여|잊혀|씌어|닫혀|열려|불려|짜여|놓여|나뉘어|바뀌어|잡혀|먹혀|담겨|걸려|팔려|읽혀|만들어져)지'),
    'odd_passive': rx(B + r'(?:그였다|씌였|끼였|쳐 내졌)'),
    'straight_quote': rx(r"[\"']"),
}

TIME_OPEN = rx(r'^(?:[월화수목금토일]요일|이튿날|다음 ?날|그다음 ?날|(?:이틀|사흘|나흘|닷새|엿새|이레|열흘|며칠|일주일|보름|한 달|두 달|석 달|\d+일|\d+주|\d+개월|[가-힣]+ 주)\s?(?:뒤|후|째|만에)|오전|오후|정오|자정|새벽 ?(?:녘|[가-힣]+ ?시)|\d+월|(?:일|이|삼|사|오|유|육|칠|팔|구|시|십)+월 |\d+일 |그날 (?:아침|저녁|밤|오후|오전|새벽)|\d{4}년)')
THESIS_END = rx(r'(?:에 가까웠다|다는 사실이 [가-힣 ]{0,8}(?:남았다|박혔다|분명했다)|의 본질이었다|구실이었다|판이었다|찰나였다|참이었다|노릇이었다|셈이었다|법이었다|증거였다)[.]?$')
BUFFER_END = rx(r'(?:에 가까웠다|판이었다|찰나였다|참이었다)[.]?$')
GAZE_END = rx(r'(?:보았다|봤다|바라보았다|쳐다보았다|내려다보았다|올려다보았다|돌아보았다|지켜보았다|바라봤다|쳐다봤다|내려다봤다|올려다봤다|돌아봤다|지켜봤다)[.]?$')
IEOTDA_END = rx(r'(?:이었다|였다)[.]?$')
STOP_SUBJ = set('그 그녀 나 내 우리 저 너 그것 이것 저것 그건 이건 저건 누구 무엇 아무 그게 이게 거기 여기 그때 이제 지금 오늘 어제 내일 그들 그녀들 우리들 이 저 그곳 이곳 그쪽 이쪽 모두 둘 셋 하나 아무도 누군가 무언가 뭔가 것 수 때 일 말 생각 마음'.split())
NOUN_JA = {'남자', '여자', '글자', '의자', '환자', '왕자', '제자', '학자', '기자', '모자', '상자', '과자', '혼자', '저자', '부자', '숫자', '손자', '양자', '사자', '원자', '액자', '판자', '유자', '감자', '타자', '이자', '탁자', '전자', '후자', '피자', '가자', '역자', '독자', '자자', '형제자', '사용자', '배우자', '근로자', '당사자', '대상자', '참여자', '연구자', '관리자', '운전자', '소비자', '피해자', '가해자', '희생자', '사망자', '부상자', '고령자', '노동자', '보호자', '신자', '병자', '첩자', '장자', '차자', '여동생자', '선자', '중자', '마자'}
NOUN_MYEON = {'화면', '정면', '측면', '반면', '표면', '장면', '국면', '전면', '외면', '내면', '방면', '지면', '수면', '체면', '안면', '대면', '라면', '가면', '단면', '평면', '곡면', '양면', '일면', '이면', '서면', '면', '냉면', '국수면', '사면', '당면', '직면', '전면'}
NOUN_UI = {'거의', '회의', '주의', '의의', '동의', '정의', '논의', '합의', '문의', '강의', '예의', '토의', '건의', '협의', '결의', '모의', '편의', '호의', '적의', '경의', '본의', '고의', '신의', '성의', '상의', '하의', '내의', '탈의', '의', '수의', '창의', '대의', '열의', '사의', '민의', '이의', '질의', '제의', '발의', '무의', '유의', '임의', '자의', '타의', '저의', '심의', '혐의', '항의', '부의', '조의', '축의', '여의', '쟁의', '의논의', '건의'}


def is_frag(s):
    t = s.rstrip('”’"\' ')
    if t.endswith('?'):
        return False
    core = re.sub(r'[^가-힣A-Za-z0-9]+$', '', t)
    if not core:
        return True
    last = core[-1]
    return last not in '다요죠'


def clause_links(s):
    ws = toks(s)
    n = 0
    for i, w in enumerate(ws):
        nxt = ws[i + 1] if i + 1 < len(ws) else ''
        if w.endswith('고') and len(w) >= 2 and not w.endswith(('라고', '다고', '냐고', '자고', '하고', '이라고')):
            if not re.match(r'^(있|싶|말|나|보|계|들|만|싶|앉|서)', nxt):
                n += 1
                continue
        if w.endswith(('며', '면서', '면서도', '지만', '는데', '은데', '던데', '인데', '는데도', '은데도', '더니', '자마자', '느라', '느라고', '거나', '든지', '도록', '려고', '으려고', '수록', '다가', '니까', '으니', '어서', '아서', '여서', '해서', '워서', '와서', '져서', '쳐서', '겨서', '려서', '혀서', '봐서', '돼서', '줘서')):
            n += 1
            continue
        if w.endswith('면') and len(w) >= 2 and w not in NOUN_MYEON and not any(w.endswith(x) for x in NOUN_MYEON if len(x) >= 2):
            n += 1
            continue
        if w.endswith('자') and len(w) >= 2 and w not in NOUN_JA and not any(w.endswith(x) for x in NOUN_JA):
            n += 1
    return n


def cv(xs):
    if len(xs) < 2:
        return 0.0
    m = statistics.mean(xs)
    return statistics.pstdev(xs) / m if m else 0.0


def subj_stem(s):
    ws = s.split()
    if not ws:
        return None
    w = TOK_CLEAN.sub('', ws[0])
    m = re.fullmatch(r'([가-힣]{1,5}?)(은|는|이|가)', w)
    if not m:
        return None
    return m.group(1)


FIRST_P = re.compile(r'(?<![가-힣])(?:나는|내가|나를|나의|나도|나에게|나한테|내게|나와|나만|내 |나 역시|우리는|우리가)')


def person_of(d):
    """서술 문장 가운데 1인칭 표지('‘ ’' 속생각 제외)가 든 문장이 12% 이상이면 1인칭. 기성작가 38편에서 3인칭은 9.7% 이하, 1인칭은 14.6% 이상이었다
    (따옴표 없는 대사가 많은 3인칭 원고가 7~10%까지 나온다)."""
    ns = [re.sub(r'‘[^’]*’', '', s) for s in d.narr_sents]
    f = sum(1 for s in ns if FIRST_P.search(s))
    return 1 if f >= 0.12 * max(1, len(ns)) else 3


# ---------------------------------------------------------------- 계량

def measure(d, person=None):
    M, H = {}, {}
    nc, fc = max(1, d.narr_chars), max(1, d.full_chars)
    ns, alls = d.narr_sents, d.all_sents
    nn, na = max(1, len(ns)), max(1, len(alls))
    person = person or person_of(d)
    M['person'] = person
    per10k = lambda c: round(10000 * c / nc, 3)

    def hits(pat, text_units, key):
        out = []
        for s in text_units:
            for m in pat.finditer(s):
                out.append((m.group(0), s))
        H[key] = out
        return len(out)

    for k, pat in LEX.items():
        M[k + '_10k'] = per10k(hits(pat, ns, k))
    for k, pat in ZERO.items():
        units = alls if k == 'straight_quote' else ns
        if k == 'straight_quote':
            c = len(re.findall(r"[\"']", d.full)) if d.path.suffix.lower() == '.txt' else 0
            H[k] = [(q, '') for q in re.findall(r"[\"']", d.full)] if d.path.suffix.lower() == '.txt' else []
            M[k + '_cnt'] = c
            continue
        M[k + '_cnt'] = hits(pat, units, k)
    # 전체 분모 표현
    M['banmyeon_10k_full'] = round(10000 * len(re.findall(r'반면', d.full)) / fc, 3)
    H['banmyeon'] = [('반면', s) for s in alls if '반면' in s]
    # 길이와 문장
    L = [len(s) for s in alls]
    M['n_sents'] = len(alls)
    M['mean_len'] = round(statistics.mean(L), 3) if L else 0
    M['len_cv'] = round(cv(L), 3)
    for t in (50, 70, 80):
        M['over%d_pct' % t] = round(100 * sum(1 for x in L if x > t) / na, 3)
    M['comma_per1k'] = round(1000 * d.full.count(',') / fc, 3)
    # 파편, 복문, 의문
    frag = [s for s in ns if is_frag(s)]
    M['clean_frag_pct'] = round(100 * len(frag) / nn, 3)
    H['clean_frag'] = [('', s) for s in frag]
    modfrag = [s for s in frag if len(s.split()) >= 2 and any((jong(w[-1]) in (4, 8) or w.endswith(('는', '은', '던', '을', '의'))) for w in toks(s)[:-1] if w)]
    M['np_frag_mod_10k'] = per10k(len(modfrag))
    cl = [clause_links(s) + 1 for s in ns]
    M['clause3_pct'] = round(100 * sum(1 for c in cl if c >= 3) / nn, 3)
    M['clause4_pct'] = round(100 * sum(1 for c in cl if c >= 4) / nn, 3)
    M['end_question_pct'] = round(100 * sum(1 for s in ns if s.rstrip('”’"\' ').endswith('?')) / nn, 3)
    # 연결어미(서술)
    cnt = Counter()
    for s in ns:
        for w in toks(s):
            if w.endswith(('면서', '면서도')):
                cnt['myeonseo'] += 1
            elif w.endswith('며') and len(w) >= 2:
                cnt['myeo'] += 1
            if w.endswith('자마자'):
                cnt['jamaja'] += 1
            elif w.endswith('자') and len(w) >= 2 and w not in NOUN_JA and not any(w.endswith(x) for x in NOUN_JA):
                cnt['ja'] += 1
            if w.endswith(('더니', '더니만')):
                cnt['deoni'] += 1
            core = w[:-1] if w.endswith(('도', '요')) else w
            if re.search(r'(?:는데|은데|던데|인데)$', core) or (core.endswith('데') and len(core) >= 2 and jong(core[-2]) == 4):
                cnt['neunde'] += 1
            if w.endswith('의') and w not in NOUN_UI and not w.endswith('주의') and len(w) >= 2:
                cnt['ui'] += 1
    for k in ('myeo', 'myeonseo', 'ja', 'deoni', 'neunde'):
        M['conn_%s_10k' % k] = per10k(cnt[k])
    M['jamaja_cnt'] = cnt['jamaja']
    M['genitive_ui_10k'] = per10k(cnt['ui'])
    # ~한 채
    hc = []
    for s in ns:
        ws = toks(s)
        for i, w in enumerate(ws):
            if i and w in ('채', '채로', '채였다', '채였고', '채이다') and jong(ws[i - 1][-1]) == 4:
                if ws[i - 1] == '한' and i >= 2 and re.search(r'(?:집|건물|아파트|빌라|가옥|오두막|움막|초가|기와집|주택)$', ws[i - 2]):
                    continue
                hc.append((ws[i - 1] + ' ' + w, s))
    H['han_chae'] = hc
    M['han_chae_10k'] = per10k(len(hc))
    # 문두 접속
    def initial(words):
        c = 0
        for s in alls:
            t = s.lstrip('“‘"\' ')
            if any(t.startswith(w + ' ') or t.startswith(w + ',') for w in words):
                c += 1
        return round(100 * c / na, 3)
    M['conj_hajiman_100s'] = initial(['하지만'])
    M['conj_geurigo_100s'] = initial(['그리고'])
    M['conj_geureona_100s'] = initial(['그러나'])
    M['conj_geureonde_100s'] = initial(['그런데'])
    M['conj_add_100s'] = initial(['게다가', '더구나', '더욱이'])
    M['geureoja_ieo_100s'] = initial(['그러자', '그러더니', '그러고는', '이어'])
    M['daesin_initial_100s'] = initial(['대신', '그 대신'])
    # 문단 구조(서술 문단: 대사가 없는 문단)
    sc = [len(P['narr']) for P in d.np]
    ch = [len(P['text']) for P in d.np]
    nnp = max(1, len(sc))
    M['n_paras'] = len(d.P)
    M['np_n'] = len(sc)
    M['np_scount_mean'] = round(statistics.mean(sc), 3) if sc else 0
    M['np_chars_mean'] = round(statistics.mean(ch), 3) if ch else 0
    M['np_5plus_pct'] = round(100 * sum(1 for x in sc if x >= 5) / nnp, 3)
    M['np_1sent_pct'] = round(100 * sum(1 for x in sc if x == 1) / nnp, 3)
    M['np_scount_cv'] = round(cv(sc), 3)
    M['np_chars_cv'] = round(cv(ch), 3)
    M['time_open_para_pct'] = round(100 * sum(1 for P in d.np if TIME_OPEN.search(P['narr'][0])) / nnp, 3)
    H['time_open_para'] = [('', P['narr'][0]) for P in d.np if TIME_OPEN.search(P['narr'][0])]
    tf = [s for s in ns if len(s) <= 25 and is_frag(s)
          and re.search(r'(?:요일|시|분|반|정각|새벽|아침|저녁|밤|낮|오후|오전|정오|자정|날|무렵|녘|월|일|년)[.…]*$', s.rstrip('”’"\' '))
          and re.search(r'요일|\d+\s?시|(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|열한|열두) 시|새벽|아침|저녁|밤|오후|오전|정오|자정|이튿날|다음 ?날|그날|\d+월|\d+일|무렵|녘', s)]
    M['timestamp_frag_10k'] = per10k(len(tf))
    H['timestamp_frag'] = [('', s) for s in tf]
    last = [P['narr'][-1] for P in d.np]
    M['para_end_thesis_pct'] = round(100 * sum(1 for s in last if THESIS_END.search(s)) / nnp, 3)
    H['para_end_thesis'] = [('', s) for s in last if THESIS_END.search(s)]
    M['para_end_gaze_pct'] = round(100 * sum(1 for s in last if GAZE_END.search(s)) / nnp, 3)
    M['para_end_ieotda_pct'] = round(100 * sum(1 for s in last if IEOTDA_END.search(s)) / nnp, 3)
    M['buffer_end_100s'] = round(100 * sum(1 for s in alls if BUFFER_END.search(s)) / na, 3)
    # 대화 구조
    beat, pre = 0, 0
    run = mx = 0
    for P in d.P:
        sp = P['spans']
        dpos = [i for i, (k, t) in enumerate(sp) if k == 'd']
        if len(dpos) >= 2:
            between = ''.join(t for k, t in sp[dpos[0] + 1:dpos[-1]] if k == 'n')
            if re.search(r'[가-힣]{2,}.*[.?!]', between):
                beat += 1
        if dpos and dpos[0] > 0 and re.search(r'[가-힣]{2,}[^“"]*[.?!…]\s*$', sp[0][1]):
            pre += 1
        bare = P['is_dial'] and not re.search(r'[가-힣]', ''.join(t for k, t in sp if k == 'n'))
        run = run + 1 if bare else 0
        mx = max(mx, run)
    M['beat_split_per100p'] = round(100 * beat / max(1, len(d.P)), 3)
    M['pretag_dial_pct'] = round(100 * pre / max(1, len(d.dp)), 3)
    M['max_bare_q_run'] = mx
    M['dial_para_pct'] = round(100 * len(d.dp) / max(1, len(d.P)), 3)
    # 서술 안 작은따옴표
    sq = d.narr.count('‘') + d.narr.count("'") / 2
    M['single_q_10k'] = per10k(sq)
    # 주어·지시
    pron = sum(1 for s in ns if re.search(B + r'(?:그|그녀)(?:는|가|도)(?=[\s,])', s))
    M['pron3_subj_pct'] = round(100 * pron / nn, 3)
    stems = [subj_stem(s) for s in ns]
    cnt_st = Counter(x for x in stems if x and x not in STOP_SUBJ)
    top3 = [w for w, _ in cnt_st.most_common(3)]
    M['top3_subj'] = top3
    M['top3_subj_noun_pct'] = round(100 * sum(1 for x in stems if x in top3) / nn, 3)
    adj_subj = 0
    adj_head, pairs = 0, 0
    dup_hits = []
    for P in d.P:
        seq = P['narr']
        for a, b in zip(seq, seq[1:]):
            pairs += 1
            ha, hb = (a.split() or [''])[0], (b.split() or [''])[0]
            if ha and ha == hb:
                adj_head += 1
            sa, sb = subj_stem(a), subj_stem(b)
            if sa and sa == sb:
                adj_subj += 1
                dup_hits.append((sa, a[:40] + ' / ' + b[:40]))
    M['adj_same_head_pct'] = round(100 * adj_head / max(1, pairs), 3)
    M['adj_same_subj_10k'] = per10k(adj_subj)
    H['adj_same_subj'] = dup_hits
    # 문단 안 인접 중복(같은 낱말 두 번 잇달아, 같은 두 어절이 8어절 안에 되풀이)
    dp = []
    for P in d.P:
        ws = toks(P['text'])
        for i in range(1, len(ws)):
            if ws[i] == ws[i - 1] and len(ws[i]) >= 2:
                dp.append((ws[i] + ' ' + ws[i], P['text'][:60]))
        bg = [(ws[i], ws[i + 1]) for i in range(len(ws) - 1)]
        seen = {}
        for i, g in enumerate(bg):
            if all(len(x) >= 2 for x in g) and g in seen and i - seen[g] <= 8 and i - seen[g] >= 2:
                dp.append((' '.join(g) + ' … ' + ' '.join(g), P['text'][:60]))
            seen[g] = i
    M['dup_para_cnt'] = len(dp)
    H['dup_para'] = dp
    # 맨 '마디'(손을 피하려고 쓴 몸의 마디. 말 한마디·노래 한 마디·손마디는 뺀다)
    bm = []
    for s in ns:
        ws = toks(s)
        for i, w in enumerate(ws):
            if re.fullmatch(r'마디(?:가|를|에|의|는|도|만|마다|끝)?', w) and not (i and ws[i - 1] in ('한', '두', '세', '몇', '말', '노래', '한두', '첫', '몇몇')):
                bm.append((w, s))
    H['bare_madi'] = bm
    M['bare_madi_cnt'] = len(bm)
    # 같은 양태 부사 되풀이
    advc = Counter(m.group(0) for s in ns for m in LEX['adv_ai'].finditer(s))
    M['adv_ai_repeat'] = {k: v for k, v in advc.items() if v >= 2}
    # 개별 상투 동사·수식어 수(개정후보 C5의 편당 상한 대상)
    C5 = {'살폈': r'살폈|살펴|살피', '맞춰': r'맞춰|맞추', '또박또박': r'또박또박', '참이었다': r'참이었다', '찰나였다': r'찰나였다', '판이었다': r'판이었다',
          '열었다': r'열었다', '남았다': r'남았다', '짚/집었': r'짚었|집었', '짧은/짧게': r'짧은|짧게', '작은/작게': r'작은|작게', '다음': B + r'다음' + E, '낡은': r'낡은'}
    M['c5_counts'] = {k: len(re.findall(v, d.narr)) for k, v in C5.items()}
    # 연어 점검 목록(L4-R2): 행위·단계 동사가 추상 명사를 목적어로 받는 자리
    COL = {'닫': r'([가-힣]+)(?:을|를) 닫(?:았|고|는|은|을|아|기|자|으)', '거두': r'([가-힣]+)(?:을|를) (?:거두|거뒀|거둬|거둔)', '빚': r'([가-힣]+)(?:을|를) 빚(?:었|어|는|은|다|어내)',
           '울리': r'([가-힣]+)(?:이|가) 울(?:렸|리)', '재(추상)': r'([가-힣]+)(?:을|를) (?:쟀|재었|재고|재는|재던|재며|재어|재 보|잰)', '죽이': r'([가-힣]+)(?:을|를) 죽(?:였|이)', '그치': r'([가-힣]+)(?:을|를) 그(?:쳤|치)'}
    PHYS = {'닫': {'문', '창', '창문', '뚜껑', '입', '눈', '가게', '서랍', '커튼', '책', '노트북', '병', '상자', '덮개', '대문', '현관', '셔터', '문짝', '방문', '차문', '지퍼', '수첩', '공책', '파일', '창고', '금고', '장부'},
            '거두': {'시선', '눈길', '곡식', '열매', '빨래', '이불', '자리', '손'}, '울리': {'종', '전화', '벨', '초인종', '알람', '경보', '휴대전화', '사이렌', '종소리', '소리', '북', '징', '경적', '휴대폰'},
            '재(추상)': {'키', '길이', '체온', '혈압', '열', '맥', '무게', '거리', '시간', '치수', '온도', '깊이', '폭', '높이', '둘레'}}
    colh = []
    for k, pat in COL.items():
        for s in ns:
            for m in re.finditer(pat, s):
                obj = m.group(1)
                obj = re.sub(r'(?:을|를|이|가)$', '', obj)
                if obj in PHYS.get(k, set()):
                    continue
                colh.append((k + ':' + obj, s))
    H['collocation'] = colh
    M['collocation_cnt'] = len(colh)
    return M, H


# ---------------------------------------------------------------- 기준과 판정

PERSON_DEP = {'pron3_subj_pct', 'top3_subj_noun_pct', 'jagi_10k', 'adj_same_subj_10k', 'np_frag_mod_10k', 'para_end_thesis_pct'}
SKIP = {'person', 'top3_subj', 'adv_ai_repeat', 'c5_counts', 'n_sents', 'n_paras', 'np_n', 'straight_quote_cnt', 'collocation_cnt', 'dup_para_cnt', 'dial_para_pct'}
GROUP = [
    ('A 대화·시각·물성·부사(루프1)', ['beat_split_per100p', 'time_open_para_pct', 'timestamp_frag_10k', 'clock_10k', 'color_10k', 'material_10k', 'simile_10k', 'prop_action_10k', 'k_hands_eyes_10k', 'body_cliche_10k', 'adv_ai_10k', 'han_chae_10k', 'banmyeon_10k_full', 'daesin_initial_100s', 'para_end_thesis_pct', 'buffer_end_100s', 'ordinal_10k', 'pron3_subj_pct', 'top3_subj_noun_pct']),
    ('A11 길이·호흡', ['mean_len', 'len_cv', 'over50_pct', 'over70_pct', 'over80_pct', 'comma_per1k']),
    ('B 무대 좌표·대화 태그·문단(루프2)', ['clean_frag_pct', 'clause3_pct', 'clause4_pct', 'adj_same_head_pct', 'spatial_10k', 'loc_prep_10k', 'stative_passive_10k', 'ai_adj_10k', 'pretag_dial_pct', 'np_scount_cv', 'np_chars_cv', 'single_q_10k', 'geureoja_ieo_100s', 'naranhi_10k', 'hand_all_10k', 'gaze_verbs_10k', 'sino_verbs_10k', 'para_end_gaze_pct', 'para_end_ieotda_pct']),
    ('C 문단 밀도·연결어미·과소 복원(루프3)', ['np_scount_mean', 'np_5plus_pct', 'np_chars_mean', 'np_1sent_pct', 'conn_myeo_10k', 'conn_ja_10k', 'conn_deoni_10k', 'conn_neunde_10k', 'conn_myeonseo_10k', 'prog_go_iss_10k', 'end_question_pct', 'genitive_ui_10k', 'two_num_det_10k', 'conj_hajiman_100s', 'conj_geurigo_100s', 'conj_geureona_100s', 'conj_geureonde_100s', 'conj_add_100s', 'ai_adv2_10k']),
    ('L4 과교정·서류·계량·기계동작(루프4)', ['pal_noun_10k', 'hand_sub_10k', 'keut_time_10k', 'missing_ui_body_10k', 'comma_after_simile_10k', 'office_doc_10k', 'measure_verbs_10k', 'vv_jae_10k', 'mech_verbs_10k', 'ai_adv_l4_10k', 'jagi_10k', 'adj_same_subj_10k', 'np_frag_mod_10k', 'max_bare_q_run', 'malkkeut_10k', 'hal_il_anieot_10k']),
    ('L5 대체어 풍선효과·직역·상투 연어(루프5)', ['gaunde_all_10k', 'l5_repl_10k', 'chaengi_10k', 'col_body_10k', 'col_ip_10k', 'ol_col_10k', 'rhet_q_10k']),
]


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    return xs[f] if f == c else xs[f] + (xs[c] - xs[f]) * (k - f)


def summarize(vals):
    return {'n': len(vals), 'min': round(min(vals), 3), 'p10': round(pct(vals, .1), 3), 'med': round(pct(vals, .5), 3),
            'p90': round(pct(vals, .9), 3), 'max': round(max(vals), 3), 'mean': round(statistics.mean(vals), 3),
            'df': sum(1 for v in vals if v > 0)}


PARA_DEP = {'np_scount_mean', 'np_5plus_pct', 'np_chars_mean', 'np_1sent_pct', 'np_scount_cv', 'np_chars_cv', 'time_open_para_pct',
            'para_end_thesis_pct', 'para_end_gaze_pct', 'para_end_ieotda_pct', 'beat_split_per100p', 'pretag_dial_pct', 'max_bare_q_run',
            'dial_para_pct', 'adj_same_head_pct', 'n_paras', 'np_n'}


def build_ref(folder, outp):
    works = sorted(Path(folder).rglob('*.md'))
    rows = []
    for w in works:
        d = Doc(w)
        M, H = measure(d)
        rows.append({'work': w.parent.name + '/' + w.stem, 'person': M['person'], 'para_reliable': d.para_reliable,
                     'narr_chars': d.narr_chars, 'full_chars': d.full_chars,
                     'M': {k: v for k, v in M.items() if isinstance(v, (int, float))}})
    keys = sorted({k for r in rows for k in r['M']})
    stats = {}
    for k in keys:
        base = [r for r in rows if r['para_reliable']] if k in PARA_DEP else rows
        for grp, sel in (('all', base), ('1p', [r for r in base if r['person'] == 1]), ('3p', [r for r in base if r['person'] == 3])):
            vals = [r['M'][k] for r in sel if k in r['M']]
            if vals:
                stats.setdefault(k, {})[grp] = summarize(vals)
    ref = {'note': '기성작가 %d편을 ai_style_census.py의 정의로 잰 분포. 개정후보(하이드로젠)의 수치와 정의가 달라 직접 대조하지 않는다. ' % len(rows) +
                   '*_cnt는 편당 개수, df는 1회 이상 나온 편 수. 문단 지표(PARA_DEP)는 문단 경계를 믿을 수 있는 편만 넣었다(para_reliable).',
           'source_folder': str(folder), 'n_works': len(rows),
           'person_split': {'1p': sum(1 for r in rows if r['person'] == 1), '3p': sum(1 for r in rows if r['person'] == 3)},
           'para_unreliable': [r['work'] for r in rows if not r['para_reliable']],
           'works': rows, 'stats': stats}
    Path(outp).write_text(json.dumps(ref, ensure_ascii=False, indent=1), encoding='utf-8')
    print('wrote', outp, 'works', len(rows), ref['person_split'])


def judge(k, v, ref, person):
    st = ref['stats'].get(k)
    if not st:
        return None, '참조 없음'
    g = ('1p' if person == 1 else '3p') if k in PERSON_DEP and (('1p' if person == 1 else '3p') in st) else 'all'
    s = st[g]
    if v > s['max']:
        tag = '과다(최댓값 초과)'
    elif v > s['p90']:
        tag = '과다(P90 초과)'
    elif v < s['p10'] and k in FLOOR_OFF:
        tag = '참고(하한 없음)'
    elif v < s['min']:
        tag = '과소(최솟값 미만)'
    elif v < s['p10']:
        tag = '과소(P10 미만)'
    else:
        tag = '안'
    return (g, s), tag


def zero_rule(k, ref):
    st = ref['stats'].get(k + '_cnt', {}).get('all')
    if not st:
        return '0건(참조 없음)'
    n = ref.get('n_works', st.get('n', 0))
    if st['df'] == 0:
        return '0건(%d편 0/%d)' % (n, n)
    rule = '%d편 %d/%d, 편당 최대 %g' % (n, st['df'], n, st['max'])
    if k in ZERO_CAP:
        rule += '. 지침: 편당 %d회 이하' % ZERO_CAP[k]
    return rule


def report(path, outp=None, person=None):
    d = Doc(path)
    M, H = measure(d, person)
    ref = json.loads(REF.read_text(encoding='utf-8')) if REF.exists() else None
    out = ['원고: %s / 문단 %d(서술 문단 %d) / 문장 %d(서술 %d) / 본문 %d자(서술 %d자) / 인칭 %d%s' % (
        Path(path).name, len(d.P), len(d.np), len(d.all_sents), len(d.narr_sents), d.full_chars, d.narr_chars, M['person'],
        '' if person is None else '(지정)')]
    if not ref:
        out.append('참조 파일 %s이 없다. --build-ref로 먼저 만든다.' % REF.name)
    nref = '%d편' % ref['n_works'] if ref else '기준'
    n_hi = n_lo = n_off = 0
    rows = []
    for title, keys in GROUP:
        out.append('')
        out.append('## ' + title)
        out.append('지표 | 값 | %s P10~P90 [최소~최대] (기준) | 판정' % nref)
        for k in keys:
            v = M.get(k)
            if v is None:
                continue
            if ref:
                gs, tag = judge(k, v, ref, M['person'])
                if gs:
                    g, s = gs
                    rng = '%g~%g [%g~%g] (%s)' % (s['p10'], s['p90'], s['min'], s['max'], {'all': nref, '1p': '1인칭', '3p': '3인칭'}[g])
                else:
                    rng = '-'
            else:
                tag, rng = '-', '-'
            if tag.startswith('과다'):
                n_hi += 1
            elif tag.startswith('과소'):
                n_lo += 1
            elif tag.startswith('참고(하한'):
                n_off += 1
            out.append('%s | %g | %s | %s' % (k, v, rng, tag))
            rows.append((k, v, tag))
    out.append('')
    out.append('## 0건·편당 1회 원칙 항목(개정후보 L4·L5·Hard-5). 기준 편 실측으로 원칙을 다시 적었다')
    n_zero = 0
    for k in ZERO:
        c = M[k + '_cnt']
        rule = zero_rule(k, ref) if ref else '-'
        lim1 = k in ('moksori_natchu', 'dorieo')
        flag = ''
        if (lim1 and c > 1) or (k in ZERO_CAP and c > ZERO_CAP[k]) or (not lim1 and k not in ZERO_CAP and c > 0 and (rule.startswith('0건'))):
            flag = '  ← 읽고 판정'
            n_zero += 1
        out.append('%s: %d (%s)%s' % (k, c, rule, flag))
    out.append('rhet_q 편당: %d (원칙: 편당 1회 이하)' % len(H.get('rhet_q', [])))
    out.append('bare_madi(맨 마디) 편당: %d (원칙: 1회 이하)' % M['bare_madi_cnt'])
    out.append('jamaja(~자마자) 편당: %d (원칙: 1회 이하)' % M['jamaja_cnt'])
    out.append('같은 양태 부사 2회 이상: %s' % (M['adv_ai_repeat'] or '없음'))
    out.append('개정후보 C5 편당 개수: ' + ', '.join('%s %d' % kv for kv in M['c5_counts'].items()))
    out.append('3인칭 이름 주어 상위 셋: %s' % ', '.join(M['top3_subj']))
    out.append('')
    out.append('요약: 범위 밖 과다 %d, 과소 %d, 0건 원칙 적중 항목 %d, 연어 점검 후보 %d, 문단 안 인접 중복 후보 %d, 참고(하한 없음) %d' % (n_hi, n_lo, n_zero, M['collocation_cnt'], M['dup_para_cnt'], n_off))
    # 적중 목록
    show = ['han_chae', 'adv_ai', 'color', 'material', 'prop_action', 'body_cliche', 'spatial', 'stative_passive', 'ai_adj', 'gaze_verbs', 'sino_verbs',
            'time_open_para', 'timestamp_frag', 'clock', 'para_end_thesis', 'banmyeon', 'ordinal', 'two_num_det', 'ai_adv2', 'pal_noun', 'hand_sub', 'keut_time',
            'missing_ui_body', 'office_doc', 'vv_jae', 'mech_verbs', 'ai_adv_l4', 'gaunde_all', 'l5_repl', 'col_body', 'col_ip', 'ol_col', 'rhet_q',
            'collocation', 'dup_para', 'adj_same_subj', 'bare_madi'] + list(ZERO)
    for k in show:
        hs = H.get(k) or []
        if not hs:
            continue
        out.append('')
        out.append('### %s: %d' % (k, len(hs)))
        for surf, s in hs[:60]:
            out.append('  [%s] %s' % (surf, s[:120]))
    s = '\n'.join(out) + '\n'
    if outp:
        Path(outp).write_text(s, encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    print('\n'.join(l for l in out if not l.startswith('  [') and not l.startswith('### ')))


def table(paths, outp=None):
    ref = json.loads(REF.read_text(encoding='utf-8')) if REF.exists() else None
    files = []
    for a in paths:
        p = Path(a)
        files += sorted(x for x in p.iterdir() if x.suffix in ('.txt', '.md')) if p.is_dir() else [p]
    keys = [k for _, ks in GROUP for k in ks]
    lines = ['work\tperson\t' + '\t'.join(keys) + '\tOUT_hi\tOUT_lo']
    for f in files:
        d = Doc(f)
        M, _ = measure(d)
        cells, hi, lo = [], 0, 0
        for k in keys:
            v = M.get(k, '')
            tag = ''
            if ref and v != '':
                _, t = judge(k, v, ref, M['person'])
                tag = '+' if t.startswith('과다') else ('-' if t.startswith('과소') else '')  # 참고(하한 없음)은 표시하지 않는다
                hi += tag == '+'
                lo += tag == '-'
            cells.append('%s%s' % (v, tag))
        lines.append('%s\t%d\t%s\t%d\t%d' % (f.name, M['person'], '\t'.join(map(str, cells)), hi, lo))
    s = '\n'.join(lines) + '\n'
    if outp:
        Path(outp).write_text(s, encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    for l in lines:
        c = l.split('\t')
        print(c[0][:28], c[1], c[-2], c[-1])


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(0)
    if a[0] == '--build-ref':
        build_ref(a[1], a[2] if len(a) > 2 else REF)
    elif a[0] == '--table':
        outp = None
        if '--out' in a:
            i = a.index('--out')
            outp = a[i + 1]
            a = a[:i] + a[i + 2:]
        table(a[1:], outp)
    else:
        person = None
        if '--person' in a:
            i = a.index('--person')
            person = int(a[i + 1])
            a = a[:i] + a[i + 2:]
        report(a[0], a[1] if len(a) > 1 else None, person)
