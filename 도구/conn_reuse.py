"""접속 후보 판정 재사용: 같은 문단·같은 표층·같은 문장 텍스트(문장 안 몇 번째 출현까지 동일)인 후보만 이전 판정을 잇는다.
python conn_reuse.py <이전 conn_review_done.json> <새 conn_review.json> <출력 M_decisions.txt>
문장이 바뀐 후보는 '??'로 남겨 사람이 다시 읽고 판정한다.
"""
import sys
sys.dont_write_bytecode = True
import json, sys
from pathlib import Path
old = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
new = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))
def keyed(d):
    S = {s['sid']: s for s in d['sentences']}
    out = {}
    for m in d['markers']:
        s = S[m['sid']]
        nth = s['text'][:m['start'] - s['start']].count(m['surface'])
        out[(m['p'], m['surface'], s['text'], nth)] = m
    return out, S
ok, _ = keyed(old)
nk, NS = keyed(new)
lines = []; need = 0
for m in new['markers']:
    s = NS[m['sid']]
    nth = s['text'][:m['start'] - s['start']].count(m['surface'])
    o = ok.get((m['p'], m['surface'], s['text'], nth))
    if o:
        lines.append(f"{m['id']} {o['category']}{' U' if o.get('classification_uncertainty') else ''} | {o['reason']}")
    else:
        need += 1
        a = m['start'] - s['start']
        lines.append(f"{m['id']} ?? | P{m['p']} {s['text'][max(0,a-15):a]}[{m['surface']}]{s['text'][a+len(m['surface']):a+len(m['surface'])+15]}")
Path(sys.argv[3]).write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('markers', len(new['markers']), 'need', need)
for l in lines:
    if ' ?? ' in l:
        print(l)
