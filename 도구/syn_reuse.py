"""원고 수정 후, 문장 텍스트가 완전히 같은 단위만 기존 수동 주석을 이어 쓰고 바뀐/새 단위는 '??'로 남긴다.
python syn_reuse.py <이전 syn_sealed.json> <새 syn_draft.json> <출력 주석파일>
바뀐 문장에 옛 라벨을 옮기지 않는다(지침 방법/구문 5절). '??' 줄은 사람이 문맥을 읽고 채운다.
"""
import sys
sys.dont_write_bytecode = True
import json, sys, difflib
from pathlib import Path
old = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))['rows']
new = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))['rows']
ot = [r['text'] for r in old]; nt = [r['text'] for r in new]
sm = difflib.SequenceMatcher(a=ot, b=nt, autojunk=False)
lab = [None] * len(new)
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == 'equal':
        for k in range(i2 - i1):
            lab[j1 + k] = old[i1 + k]
out = ['# new_id STRUCT subtypes PRIMARY secondary ds  (R=동일문장 재사용, ??=새로 주석 필요)']
need = 0
for r, o in zip(new, lab):
    if o is None:
        need += 1
        out.append(f"{r['id'][1:]} ?? ?? ?? ?? ??   # P{r['paragraph']} {r['text']}")
    else:
        sub = ''.join(o['subtypes']) or '-'
        sec = ','.join(o['secondary_functions']) or '-'
        out.append(f"{r['id'][1:]} {o['structure']} {sub} {o['function_primary']} {sec} {'y' if o['direct_speech'] else 'n'}")
Path(sys.argv[3]).write_text('\n'.join(out) + '\n', encoding='utf-8')
print('rows', len(new), 'reused', len(new) - need, 'need', need)
for line in out:
    if '??' in line and not line.startswith('#'):
        print(line)
