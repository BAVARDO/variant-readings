# -*- coding: utf-8 -*-
# 债 5000年债务史：缺口候选 → Qwen 判定（et=疑漏译 / zt=疑增补）
import json, os, sys, time
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / '脚本'))
import qwen_worker as qw

B = HERE
C = json.loads((B / 'cam_v03_cands.json').read_text(encoding='utf-8'))
outp = B / 'cam_v03_cand_judg.json'

def ts(): return datetime.now().strftime('%H:%M:%S')
def cut(s, n): return s if len(s) <= n else s[:n] + ' …（截断）'

P_ET = '''下面是一句话（是某句英文的机器直译），以及它在中文译本中相邻位置的中文原文。
请判断：这句话的意思，在中文译本这段里是否已经译出（可改写、打散、合并）？
只回一行：「有对应」或「漏译：<一句话说明>」。

这句话（机器直译）：
%s

中文译本（相邻位置）：
%s'''

P_ZT = '''下面是一段中文译文，以及英文原文对应位置附近的英文。
请判断：这段中文是否英文原文里没有的内容（增补/译者加话）？还是只是译法差异/有对应？
只回一行：「有对应」或「增补：<一句话说明>」。

中文：
%s

英文（相邻）：
%s'''

def cat(a):
    a = (a or '').strip()
    if a == 'ERR': return 'ERR'
    if a.startswith('有对应'): return '有对应'
    if a.startswith('漏译'): return '漏译'
    if a.startswith('增补'): return '增补'
    return '其他'

def save(out):
    tmp = str(outp) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, outp)

def build_prompt(c):
    if c['kind'] == 'et':
        return P_ET % (cut(c['text'], 800), cut(c['zh'], 1500))
    return P_ZT % (cut(c['zh'], 2000), cut(c['en'], 3500))

def main():
    out = json.loads(outp.read_text(encoding='utf-8')) if outp.exists() else []
    valid = {c['id'] for c in C}
    out = [r for r in out if r.get('id') in valid and r.get('ans') != 'ERR']
    seen = set(); out = [r for r in out if not (r['id'] in seen or seen.add(r['id']))]
    done = {x['id'] for x in out}
    todo = [c for c in C if c['id'] not in done]
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    if lim: todo = todo[:lim]
    print('[%s] cands=%d existing=%d todo=%d' % (ts(), len(C), len(out), len(todo)), flush=True)
    t0 = time.time()
    for c in todo:
        if not qw.health():
            print('[%s] Qwen health DOWN before %s → wait_until_health...' % (ts(), c['id']), flush=True)
            qw.wait_until_health(max_wait=1800, interval=15)
        p = build_prompt(c)
        tt = time.time()
        r = qw.ask_ex(p, max_tokens=200, label='cam_v03_cand %s' % c['id'])
        el = time.time() - tt
        a = r['text'].strip() if r['ok'] else 'ERR'
        out.append({'id': c['id'], 'ch': c['ch'], 'kind': c['kind'], 'ans': a})
        save(out)
        print('[%s] %s -> %s (%.1fs)' % (ts(), c['id'], a.replace('\n', ' ')[:120], el), flush=True)
    dist = Counter(cat(x.get('ans')) for x in out)
    bykind = {k: dict(Counter(cat(x.get('ans')) for x in out if x.get('kind') == k)) for k in ('et', 'zt')}
    print('[%s] DONE %d/%d %.0fs dist=%s by_kind=%s' % (ts(), len(out), len(C), time.time() - t0, dict(dist), bykind), flush=True)

if __name__ == '__main__':
    main()
