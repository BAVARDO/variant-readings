# -*- coding: utf-8 -*-
# 剑桥中国秦汉史 Vol1：段对数字集合比对（T 译文 vs 中文）
import json, re, unicodedata
from pathlib import Path
B = Path(__file__).resolve().parent
E = json.loads((B / 'cam_v03_en_chapters.json').read_text(encoding='utf-8'))
Z = json.loads((B / 'cam_v03_zh_chapters.json').read_text(encoding='utf-8'))
T = json.loads((B / 'cam_v03_en_zh.json').read_text(encoding='utf-8'))
A = json.loads((B / 'cam_v03_para_align.json').read_text(encoding='utf-8'))

CN = {'零':0,'〇':0,'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
def cn2int(s):
    total = 0; sec = 0; num = 0
    for ch in s:
        if ch in CN: num = CN[ch]
        elif ch in '十百千万亿':
            u = {'十':10,'百':100,'千':1000,'万':10000,'亿':100000000}[ch]
            if u >= 10000:
                sec = (sec + num) * u if (sec + num) else u; total += sec; sec = 0
            else:
                if num == 0: num = 1
                sec += num * u
            num = 0
        else: return None
    return total + sec + num

def nums_all(s):
    s = unicodedata.normalize('NFKC', s).replace(',', '').replace('，', '').replace(' ', '')
    out = set()
    for m in re.finditer(r'百分之([0-9]+(?:\.[0-9]+)?)', s): out.add(round(float(m.group(1)) / 100, 6))
    for m in re.finditer(r'([0-9]+(?:\.[0-9]+)?)(万|亿|千)?', s):
        x = float(m.group(1)); u = m.group(2)
        if u == '万': x *= 1e4
        elif u == '亿': x *= 1e8
        elif u == '千': x *= 1e3
        out.add(round(x, 6))
    for m in re.finditer(r'[零〇一二两三四五六七八九十百千万亿]{1,8}', s):
        t = m.group(0)
        if len(t) == 1 and t in '一二十百千万亿': continue
        v = cn2int(t)
        if v and 0 < v < 1e12: out.add(round(float(v), 6))
    return out

out = []
for ci in range(len(E)):
    ch = E[ci]['ch']
    if str(ch) not in A: continue
    for ei, zi in A[str(ch)]['pairs']:
        t = T.get(f'{ch}|{ei}', ''); z = Z[ci]['paras'][zi]
        a = nums_all(t); b = nums_all(z)
        if a != b:
            out.append({'ch': ch, 'ei': ei, 'zi': zi, 'nt': sorted(a), 'nz': sorted(b), 't': t, 'z': z})
print('para-pair num cands', len(out))
(B / 'cam_v03_numcands.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
from collections import Counter
print(Counter(x['ch'] for x in out))
keep = []
for x in out:
    a = set(x['nt']); b = set(x['nz'])
    if {v for v in a - b if v > 40} or {v for v in b - a if v > 40}: keep.append(x)
print('keep>40', len(keep))
(B / 'cam_v03_numcands_filt.json').write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding='utf-8')
print(Counter(x['ch'] for x in keep))
for x in keep[:20]:
    print('-' * 90); print('ch', x['ch'], 'ei', x['ei'], 'zi', x['zi'], 'Tonly', sorted(set(x['nt']) - set(x['nz']))[:8], 'Zonly', sorted(set(x['nz']) - set(x['nt']))[:8])
    print(' T:', x['t'][:120].replace('\n', ' ')); print(' Z:', x['z'][:120].replace('\n', ' '))
