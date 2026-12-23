# 复现 2026-12-24 新 seed 分层抽检（25 number + 25 blue + 30 red = 80/1323）
#   python3 抽检-2026-12-24-sample.py
import json, random, hashlib
pop = json.load(open('抽检-2026-12-24-population.json'))
meta = json.load(open('抽检-2026-12-24-bookmeta.json'))
old = json.load(open('抽检-2026-12-23.json'))
oldkeys = {(r['book'], r['id']) for r in old}
assert len(pop) == 1323
assert len(oldkeys) == 30
elig = [x for x in pop if (x[0], x[1]) not in oldkeys]
rng = random.Random(20261224)
out = []
for kind, n in [('number', 25), ('blue', 25), ('red', 30)]:
    arr = sorted([x for x in elig if x[2] == kind], key=lambda x: (x[0], x[1]))
    out += rng.sample(arr, n)
out = [{'i': j + 1, 'book': b, 'title': meta.get(b, ''), 'id': i, 'kind': k,
        'verdict': '', 'note': ''} for j, (b, i, k) in enumerate(out)]
# 写抽样脚本时不覆盖已有复核结果；首次生成用 dump
existing = json.load(open('抽检-2026-12-24.json'))
assert {(x['book'], x['id']) for x in existing} == {(x['book'], x['id']) for x in out}
assert len(existing) == 80
print('OK: reproduce 80 sampled items (verdicts kept)')
print('number', sum(x['kind']=='number' for x in existing), 'blue', sum(x['kind']=='blue' for x in existing), 'red', sum(x['kind']=='red' for x in existing))
