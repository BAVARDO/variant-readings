#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""剑桥中国秦汉史 Vol 1：英文段落 → Qwen 中译（对齐用 T），落 cam_v03_en_zh.json，断点续跑。
key: "ch|i"   （ch = cam_v03_en_chapters.json 的 ch: 0 序,1 前言,2..14 第1..13章,15 后记）
"""
import json, re, sys, time
from pathlib import Path

B = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '脚本'))
from qwen_worker import ask_ex, health

EN = json.loads((B / 'cam_v03_en_chapters.json').read_text(encoding='utf-8'))
OUT = B / 'cam_v03_en_zh.json'
store = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}

def need_paras():
    out = []
    for c in EN:
        ch = c['ch']
        for i, p in enumerate(c['paras']):
            k = f'{ch}|{i}'
            if k not in store or not store[k] or store[k].startswith('ERR'):
                out.append((k, p))
    return out

def build_batches(items, cap=1400, maxn=6):
    bs = []; cur = []; cc = 0
    for k, p in items:
        if cur and (cc + len(p) > cap or len(cur) >= maxn):
            bs.append(cur); cur = []; cc = 0
        cur.append((k, p)); cc += len(p)
        if len(p) > cap:
            bs.append(cur); cur = []; cc = 0
    if cur: bs.append(cur)
    return bs

def parse(text, n):
    parts = re.split(r'【\s*(\d+)\s*】', text.strip())
    got = {}
    for i in range(1, len(parts) - 1, 2):
        try: idx = int(parts[i])
        except: continue
        got[idx] = parts[i + 1].strip()
    if len(got) != n or any(not got.get(i) for i in range(1, n + 1)):
        return None
    return [got[i] for i in range(1, n + 1)]

def do_one(k, p):
    r = ask_ex("把下面这段英文译成中文（忠实直译，保留数字、人名、专名；不要解释、不要省略；只输出译文）：\n\n" + p,
               max_tokens=min(1400, int(len(p) * 0.9) + 200))
    if r['ok'] and r['text'].strip():
        store[k] = r['text'].strip(); return True
    store[k] = 'ERR'; return False

t0 = time.time()
todo = need_paras()
print('todo', len(todo), 'have', len(store), flush=True)
batches = build_batches(todo)
for bi, batch in enumerate(batches):
    if any(k not in store for k, _ in batch) is False: continue
    n = len(batch)
    prompt = ("把下面%d段英文译成中文（忠实直译，保留数字、人名、专名；不要解释、不要省略）。"
              "按原顺序输出，每段前加【1】【2】…标记，只输出译文。\n\n" % n)
    for i, (k, p) in enumerate(batch, 1):
        prompt += f'【{i}】{p}\n\n'
    r = ask_ex(prompt, max_tokens=min(1800, int(sum(len(p) for _, p in batch) * 0.7) + 200))
    ok = False
    if r['ok'] and r['text']:
        got = parse(r['text'], n)
        if got:
            for (k, _), t in zip(batch, got):
                store[k] = t
            ok = True
    if not ok:
        print('batch fail n=%d fallback per-para' % n, flush=True)
        for k, p in batch:
            if k in store and store[k] and not store[k].startswith('ERR'): continue
            do_one(k, p); time.sleep(0.3)
    json.dump(store, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    if (bi + 1) % 5 == 0 or bi == len(batches) - 1:
        print('batch %d/%d done, store %d, %.0fs' % (bi + 1, len(batches), len(store), time.time() - t0), flush=True)
print('DONE', len(store), flush=True)
