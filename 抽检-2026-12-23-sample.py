# 复现 2026-12-23 的随机抽检样本（30/1304）
#   python3 抽检-2026-12-23-sample.py
import json, random, hashlib

pop = json.load(open('抽检-2026-12-23-population.json'))   # [[book, id, kind], ...] x 1304
print('population:', len(pop), 'sha256:', hashlib.sha256(open('抽检-2026-12-23-population.json','rb').read()).hexdigest())

random.seed(20261223)
s = random.sample(pop, 30)

out = json.load(open('抽检-2026-12-23.json'))
want = {(r['book'], r['id']) for r in out}
got = {(b, i) for b, i, k in s}
assert got == want, got ^ want          # 记录按 (book,id) 排序，集合与抽样一致
print('OK: reproduce 30 sampled items')

# 结果：ok 16 / span 8 / bad 4 / maybe 2   (30)
# 严格通过 16/30=53.3% · 事实成立(含 span 缺陷) 24/30=80.0% · 明确误报 4/30=13.3%
