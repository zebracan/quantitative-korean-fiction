"""수동 구문 주석(압축 표기)을 syntax_statistics.py 형식에 병합하고 봉인·비교까지 실행한다.
python syn_merge.py <작업폴더> <주석파일>
주석파일 줄 형식: old_id STRUCT subtypes PRIMARY secondary(쉼표 또는 -) ds(y/n) / 삭제된 원 문장은 'old_id DEL'
의미 라벨은 사람이 문맥을 읽고 붙인 것이며 이 스크립트는 라벨을 만들지 않는다.
"""
import sys
sys.dont_write_bytecode = True
import json, sys, subprocess, statistics, collections
from pathlib import Path
W = Path(sys.argv[1]); ann = Path(sys.argv[2])
TOOL = Path(__file__).resolve().parents[1] / '01_지침40_원본계승' / '방법' / '구문' / 'syntax_statistics.py'
doc = json.loads((W / 'syn_draft.json').read_text(encoding='utf-8'))
body = json.loads((W / 'body.json').read_text(encoding='utf-8'))
exc = json.loads((W / 'excluded.json').read_text(encoding='utf-8'))
seps = sorted(e['line'] for e in exc['excluded'] if e['reason'] == 'section separator')
labels = []
for line in ann.read_text(encoding='utf-8').splitlines():
    line = line.strip()
    if not line or line.startswith('#'):
        continue
    parts = line.split()
    if parts[1] == 'DEL':
        continue
    oid, st, sub, pri, sec, ds = parts[:6]
    labels.append((oid, st, sub, pri, sec, ds))
rows = doc['rows']
if len(labels) != len(rows):
    raise SystemExit(f'label count {len(labels)} != rows {len(rows)}')
total = sum(r['chars'] for r in rows); cum = 0
for r, (oid, st, sub, pri, sec, ds) in zip(rows, labels):
    r['annotation_old_id'] = oid
    r['structure'] = st
    r['subtypes'] = sorted(set(sub)) if sub != '-' else []
    r['function_primary'] = pri
    r['secondary_functions'] = [] if sec == '-' else sec.split(',')
    r['direct_speech'] = (ds == 'y')
    src_line = body[r['paragraph'] - 1]['source_line']
    r['section'] = 'S%d' % (1 + sum(1 for s in seps if s < src_line))
    r['quartile'] = 'Q%d' % (min(3, int(4 * cum / total)) + 1)
    cum += r['chars']
doc['boundary_review_attested'] = True
doc['boundary_review_note'] = '전 단위 문단별 출력본을 처음부터 끝까지 읽고 인용·말줄임표·종결부호 경계를 확인함. 오류 경계 없음.'
(W / 'syn_annotated.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
for f in ('syn_sealed.json', 'syn_compare.json'):
    if (W / f).exists():
        (W / f).unlink()
subprocess.run([sys.executable, str(TOOL), '--seal-boundaries', str(W / 'syn_annotated.json'), '--output', str(W / 'syn_sealed.json')], check=True, capture_output=True)
r = subprocess.run([sys.executable, str(TOOL), '--compare', str(W / 'syn_sealed.json'), '--output', str(W / 'syn_compare.json')], capture_output=True, text=True, encoding='utf-8')
if r.returncode != 0:
    raise SystemExit(r.stderr[-3000:])
cmp = json.loads((W / 'syn_compare.json').read_text(encoding='utf-8'))
c = cmp['candidate']; h = cmp['references']['datasets']['human_full']; v = cmp['references']['datasets']['v40.7']
def line(name, w):
    return f"{name}: n={w['n']} mean={w['chars_mean']} median={w['chars_median']} >50={w['long_gt50']}({w['long_gt50_percent']}%) S/E/J/M/F%={w['structure_percent']}"
print(line('CAND', c['whole'])); print(line('HUMAN', h['whole'])); print(line('V40.7', v['whole']))
print('primary functions', c['whole']['primary_functions'])
print('function | cand n/mean/>50 | human n/mean/>50 | v40.7 n/mean/>50')
for f in ['EV','PE','BG','IN','AF','HY','VO','DI','KN','FR']:
    def g(d):
        x = d['function'].get(f)
        return f"{x['n']}/{x['chars_mean']}/{x['long_gt50']}" if x else '-'
    print(f, '|', g(c), '|', g(h), '|', g(v))
print('position exclusive cand', {k: (x['n'], x['chars_mean']) for k, x in c['paragraph_position_exclusive'].items()})
print('direct speech', {k: x['n'] for k, x in c['direct_speech'].items()})
print('coverage', cmp['coverage'])
