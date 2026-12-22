# -*- coding: utf-8 -*-
# 剑桥中国秦汉史 Vol1：由句级对齐生成缺口候选（et 连续未配 T 句=疑漏译 / zt 连续未配中文句=疑增补）
import json, re
from pathlib import Path
B = Path(__file__).resolve().parent
E = json.loads((B / 'cam_v03_en_chapters.json').read_text(encoding='utf-8'))
Z = json.loads((B / 'cam_v03_zh_chapters.json').read_text(encoding='utf-8'))
S = json.loads((B / 'cam_v03_sent_align.json').read_text(encoding='utf-8'))

def runs(a):
    out = []
    for x in a:
        if out and x == out[-1][-1] + 1: out[-1].append(x)
        else: out.append([x])
    return out

cands = []
MIN = 40
for ci in range(len(E)):
    ch = E[ci]['ch']
    if str(ch) not in S: continue
    v = S[str(ch)]; TS = v['TS']; ZS = v['ZS']; pairs = v['pairs']
    ep = E[ci]['paras']; zp = Z[ci]['paras']
    for kind in ('et', 'zt'):
        for r in runs(v[kind]):
            txt = ''.join((TS if kind == 'et' else ZS)[i][1] for i in r)
            if len(txt) < MIN: continue
            if kind == 'et':
                eis = sorted(set(TS[i][0] for i in r))
                ti0 = r[0]; ti1 = r[-1]
                prev = [p for p in pairs if p[0] < ti0]; nxt = [p for p in pairs if p[0] > ti1]
                za = prev[-1][1] if prev else 0
                zb = nxt[0][1] if nxt else len(ZS) - 1
                zh = ''.join(ZS[k][1] for k in range(za, zb + 1))
                en = ' '.join(ep[i] for i in eis)
                cands.append({'id': f'et-{ch}-{r[0]}', 'ch': ch, 'kind': 'et', 'run': r, 'text': txt, 'en': en, 'zh': zh, 'eis': eis})
            else:
                j0 = r[0]; j1 = r[-1]
                prev = [p for p in pairs if p[1] < j0]; nxt = [p for p in pairs if p[1] > j1]
                ta = prev[-1][0] if prev else 0
                tb = nxt[0][0] if nxt else len(TS) - 1
                en = ' '.join(TS[k][1] for k in range(ta, tb + 1))
                ei = sorted(set(TS[k][0] for k in range(ta, tb + 1)))
                en2 = ' '.join(ep[i] for i in ei)
                cands.append({'id': f'zt-{ch}-{j0}', 'ch': ch, 'kind': 'zt', 'run': r, 'text': txt, 'en': en2, 'zh': txt, 'eis': ei})
(B / 'cam_v03_cands.json').write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding='utf-8')
from collections import Counter
print('cands', len(cands), Counter(x['kind'] for x in cands))
print(Counter(x['ch'] for x in cands))
