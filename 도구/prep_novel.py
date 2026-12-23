"""원고에서 측정 입력을 만든다.
python prep_novel.py <원고.txt> <출력폴더>
- 제목(첫 줄)과 구획표지(＊)는 본문 분모에서 제외하고 excluded.json에 기록
- body.json: 접속·길이 스캐너/디테일 도구용 문단 목록
- body.txt: 구문 도구 prepare용(문단당 한 줄)
"""
import sys
sys.dont_write_bytecode = True
import json, re, sys, hashlib
from pathlib import Path
src = Path(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
raw = src.read_bytes(); text = raw.decode('utf-8-sig')
lines = text.split('\n')
body, excluded = [], []
first_nonempty_seen = False
for i, line in enumerate(lines, 1):
    s = line.strip()
    if not s:
        continue
    if not first_nonempty_seen:
        first_nonempty_seen = True
        if s.startswith('#') or (len(s) <= 32 and not re.search(r'[.?!…”"\'’…]$', s)):
            excluded.append({'line': i, 'text': s, 'reason': 'title'}); continue
    if s in ('＊', '***', '---') or s.isdigit():
        excluded.append({'line': i, 'text': s, 'reason': 'section separator'}); continue
    if s.startswith('* '):
        excluded.append({'line': i, 'text': s, 'reason': 'footnote'}); continue
    body.append({'text': s, 'source_line': i})
(out / 'body.json').write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding='utf-8')
(out / 'body.txt').write_text('\n'.join(p['text'] for p in body) + '\n', encoding='utf-8')
(out / 'excluded.json').write_text(json.dumps({'manuscript': str(src), 'manuscript_sha256': hashlib.sha256(raw).hexdigest(),
    'excluded': excluded, 'body_paragraphs': len(body), 'body_chars': sum(len(p['text']) for p in body),
    'file_chars_including_newlines': len(text)}, ensure_ascii=False, indent=1), encoding='utf-8')
print('paragraphs', len(body), 'body_chars', sum(len(p['text']) for p in body), 'sha', hashlib.sha256(raw).hexdigest()[:16])
