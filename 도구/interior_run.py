# -*- coding: utf-8 -*-
"""문단 내면 라벨(E/I/M/D/O/Q 및 선택 기능 :N/:P/:T/:S)을 03_원고검수표 형식으로 만들고 주석집계.py를 실행한다.
python -X utf8 -I -B interior_run.py <작업폴더> <라벨파일>
라벨파일:
  # pov: 1인칭 당사자   (선택 헤더; 없으면 00_의도명세.json 또는 '작중 초점'으로 자동 결정)
  S1: 1E 2M:P 3I:N ...  (:N 새정보 / :P 의도우선순위변경 / :T 자기해석변경 / :S 같은뜻요약)
라벨은 작업자가 문맥을 읽고 붙인 것이며 이 스크립트는 라벨을 자동 생성하지 않는다.
"""
import sys
sys.dont_write_bytecode = True
import json
import re
import subprocess
from pathlib import Path

W = Path(sys.argv[1])
lab = Path(sys.argv[2])
TOOL = Path(__file__).resolve().parents[1] / '01_지침40_원본계승' / '방법' / '인물과서사' / '주석집계.py'
body = json.loads((W / 'body.json').read_text(encoding='utf-8'))

rows = {}
notes = []
pov = ''
for raw_line in lab.read_text(encoding='utf-8').splitlines():
    line = raw_line.strip()
    if not line:
        continue
    if line.startswith('#'):
        txt = line[1:].strip()
        if txt.lower().startswith('pov:'):
            pov = txt.split(':', 1)[1].strip()
        else:
            notes.append(txt)
        continue
    scene, items = line.split(':', 1)
    for it in items.split():
        m = re.fullmatch(r'(\d+)([EIMDOQ])(?::([NPTS](?:,[NPTS])*))?', it)
        if not m:
            raise SystemExit('bad item ' + it)
        p = int(m.group(1))
        fns = m.group(3).split(',') if m.group(3) else []
        rows[p] = {
            'paragraph_id': p,
            'scene_id': scene.strip(),
            'characters': len(body[p - 1]['text']),
            'label': m.group(2),
            'reason': '문맥 독해 라벨',
            'ambiguous_alternative': None,
            'information_functions': fns,
        }

if not pov:
    intent_p = W / '00_의도명세.json'
    if intent_p.is_file():
        try:
            ic_txt = intent_p.read_text(encoding='utf-8')
            if '1인칭' in ic_txt:
                pov = '1인칭 초점'
            elif '3인칭' in ic_txt:
                pov = '3인칭 초점'
        except Exception:
            pass
if not pov:
    pov = '작중 초점'

sorted_pids = sorted(rows)
s_repeats = []
for a, b in zip(sorted_pids, sorted_pids[1:]):
    if b == a + 1 and 'S' in rows[a]['information_functions'] and 'S' in rows[b]['information_functions']:
        s_repeats.append((a, b))

doc = {
    'schema_version': '1.0',
    'template_only': False,
    'work': {
        'title': W.name,
        'point_of_view': pov,
        'manuscript_sha256': json.loads((W / 'excluded.json').read_text(encoding='utf-8'))['manuscript_sha256'],
        'body_inclusion_rule': '제목과 구획표지 제외',
        'paragraph_n': len(body),
        'character_count_definition': '각 본문 문단 text의 len 합산, 공백·문장부호 포함, 문단 구분문자 제외',
    },
    'annotation_rows': [rows[k] for k in sorted_pids],
    'labeling_notes': notes,
}
(W / 'interior_annotation.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
r = subprocess.run([sys.executable, '-X', 'utf8', '-I', '-B', str(TOOL), str(W / 'interior_annotation.json')], capture_output=True, text=True, encoding='utf-8')
(W / 'interior_result.json').write_text(r.stdout, encoding='utf-8')
res = json.loads(r.stdout)
if res['status'] != 'arithmetic_complete':
    raise SystemExit(r.stdout)
ww = res['whole_work']
print('whole', {k: ww[k] for k in ww if k != 'label_counts'}, ww['label_counts'], 'pov=' + pov)
if s_repeats:
    print('  [주의: 인접 문단 같은 뜻 요약(:S) 중복]', s_repeats)
for s, a in res['by_scene'].items():
    print(' ', s, 'n', a['n'], 'I+M', a['inner_containing_n'], a['inner_containing_pct'], 'pureIchars%', a['pure_I_context_chars_pct'], 'IMchars%', a['I_M_context_chars_pct'])
