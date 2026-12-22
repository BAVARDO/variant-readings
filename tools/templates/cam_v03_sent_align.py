# -*- coding: utf-8 -*-
# 剑桥中国秦汉史 Vol1：句级对齐（Qwen 译文 T ↔ 中文 v01 正文句；同为中文 bigram Jaccard）
# 用法: python3 cam_v03_sent_align.py [ch ...]   (不给=全部 17 章; 可断点：按章并入已有 json)
import json, re, time, sys
from pathlib import Path

B = Path(__file__).resolve().parent
E = json.loads((B / 'cam_v03_en_chapters.json').read_text(encoding='utf-8'))
Z = json.loads((B / 'cam_v03_zh_chapters.json').read_text(encoding='utf-8'))
T = json.loads((B / 'cam_v03_en_zh.json').read_text(encoding='utf-8'))
OUT = B / 'cam_v03_sent_align.json'
out = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}

def split(t):
    t = t.replace('\n', ' ')
    return [s.strip() for s in re.split(r'(?<=[。！？!?])', t) if s.strip()]

def bg(s):
    s = re.sub(r'[^\u4e00-\u9fff]', '', s)
    if not s: return set()
    return set(s[i:i+2] for i in range(len(s)-1)) or {s}



def align_ch(TS, ZS, gap=0.06):
    N = len(TS); M = len(ZS)
    TB = [bg(s) for _, s in TS]; ZB = [bg(s) for _, s in ZS]
    W = max(60, int(0.12 * max(N, M)))
    NEG = -1e9
    dp = [[NEG] * (M + 1) for _ in range(N + 1)]
    bt = [bytearray(M + 1) for _ in range(N + 1)]
    dp[0][0] = 0.0
    for i in range(1, N + 1): dp[i][0] = -gap * i; bt[i][0] = 1
    for j in range(1, M + 1): dp[0][j] = -gap * j; bt[0][j] = 2
    for i in range(1, N + 1):
        js = max(1, int(i * M / N) - W); je = min(M, int(i * M / N) + W)
        dpi = dp[i]; dpp = dp[i - 1]; bti = bt[i]; tb = TB[i - 1]
        for j in range(js, je + 1):
            zb = ZB[j - 1]
            inter = len(tb & zb)
            s = inter / max(1, len(tb) + len(zb) - inter) if (tb or zb) else 0.0
            c0 = dpp[j - 1] + s; c1 = dpp[j] - gap; c2 = dpi[j - 1] - gap
            if c0 >= c1 and c0 >= c2: dpi[j] = c0; bti[j] = 0
            elif c1 >= c2: dpi[j] = c1; bti[j] = 1
            else: dpi[j] = c2; bti[j] = 2
    i, j = N, M; pairs = []; et = []; zt = []
    while i > 0 or j > 0:
        k = bt[i][j]
        if k == 0: pairs.append((i - 1, j - 1)); i -= 1; j -= 1
        elif k == 1: et.append(i - 1); i -= 1
        else: zt.append(j - 1); j -= 1
    pairs.reverse(); et.reverse(); zt.reverse()
    return {'pairs': pairs, 'et': et, 'zt': zt, 'TS': [list(x) for x in TS], 'ZS': [list(x) for x in ZS]}


def main():
    want = [int(x) for x in sys.argv[1:]] or [c['ch'] for c in E]
    t0 = time.time()
    for ch in want:
        ci = ch - 1
        ep = E[ci]['paras']; zp = Z[ci]['paras']
        TS = []
        for i in range(len(ep)):
            t = T.get(f'{ch}|{i}', '')
            for s in split(t): TS.append((i, s))
        ZS = []
        for j, z in enumerate(zp):
            for s in split(z): ZS.append((j, s))
        if len(TS) == 0:
            print('ch%-2d SKIP: T empty' % ch, flush=True); continue
        tt0 = time.time()
        out[str(ch)] = align_ch(TS, ZS)
        n = out[str(ch)]
        print('ch%-2d Tss %5d Zss %5d pairs %5d et %4d zt %4d  %.0fs' % (ch, len(TS), len(ZS), len(n['pairs']), len(n['et']), len(n['zt']), time.time() - tt0), flush=True)
        OUT.write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    print('saved', OUT, '%.0fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
