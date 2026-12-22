# -*- coding: utf-8 -*-
# 剑桥中国秦汉史 Vol1：段级对齐（Qwen 译文段落 bg ↔ 中文 v01 正文段 bg）
import json, re
from pathlib import Path
B = Path(__file__).resolve().parent
E = json.loads((B / 'cam_v03_en_chapters.json').read_text(encoding='utf-8'))
Z = json.loads((B / 'cam_v03_zh_chapters.json').read_text(encoding='utf-8'))
T = json.loads((B / 'cam_v03_en_zh.json').read_text(encoding='utf-8'))
def bg(s):
    s = re.sub(r'[^\u4e00-\u9fff]', '', s); return set(s[i:i+2] for i in range(len(s)-1)) or ({s} if s else set())
import sys
want = [int(x) for x in sys.argv[1:]] or [c['ch'] for c in E]
if 'cam_v03_para_align.json' in [x.name for x in Path(__file__).parent.iterdir()]:
    out = json.loads((B / 'cam_v03_para_align.json').read_text(encoding='utf-8'))
else:
    out = {}
for ci in range(len(E)):
    ch = E[ci]['ch']; ep = E[ci]['paras']; zp = Z[ci]['paras']; n = len(ep); m = len(zp)
    if ch not in want: continue
    if any(f'{ch}|{i}' not in T for i in range(n)):
        print('ch%2d SKIP incomplete T' % ch); continue
    tb = [bg(T.get(f'{ch}|{i}', '')) for i in range(n)]; zb = [bg(z) for z in zp]
    W = max(20, int(0.2 * max(n, m))); gap = 0.07
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]; bt = [bytearray(m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1): dp[i][0] = -gap * i; bt[i][0] = 1
    for j in range(1, m + 1): dp[0][j] = -gap * j; bt[0][j] = 2
    for i in range(1, n + 1):
        js = max(1, int(i * m / n) - W); je = min(m, int(i * m / n) + W)
        dpi = dp[i]; dpp = dp[i - 1]; bti = bt[i]; t = tb[i - 1]
        for j in range(js, je + 1):
            z = zb[j - 1]; inter = len(t & z); s = inter / max(1, len(t) + len(z) - inter)
            c0 = dpp[j - 1] + s; c1 = dpp[j] - gap; c2 = dpi[j - 1] - gap
            if c0 >= c1 and c0 >= c2: dpi[j] = c0; bti[j] = 0
            elif c1 >= c2: dpi[j] = c1; bti[j] = 1
            else: dpi[j] = c2; bti[j] = 2
    i, j = n, m; pairs = []; eg = []; zg = []
    while i > 0 or j > 0:
        k = bt[i][j]
        if k == 0: pairs.append((i - 1, j - 1)); i -= 1; j -= 1
        elif k == 1: eg.append(i - 1); i -= 1
        else: zg.append(j - 1); j -= 1
    pairs.reverse(); eg.reverse(); zg.reverse()
    out[str(ch)] = {'pairs': pairs, 'eg': eg, 'zg': zg}
    print('ch%2d E%3d Z%3d pairs %3d eg %2d zg %2d' % (ch, n, m, len(pairs), len(eg), len(zg)), flush=True)
(B / 'cam_v03_para_align.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
