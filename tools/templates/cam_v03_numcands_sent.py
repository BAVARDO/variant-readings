# -*- coding: utf-8 -*-
"""Vol1 数字候选（句级、加强过滤）：
  - 用句级对齐 pairs（比段对更准）
  - 数字串归一：千分位/全角/中文数字（含 八五=85、一九八=198 的数字串）
  - 句子相似度 >=0.15（滤掉错配）
  - 英文原文感知：差异数至少一个出现在 E[ei] 的英文数字里
输出 cam_v03_numcands_sent.json
"""
import json, re, unicodedata
from pathlib import Path
from collections import Counter
B = Path(__file__).resolve().parent
E = json.loads((B / 'cam_v03_en_chapters.json').read_text(encoding='utf-8'))
S = json.loads((B / 'cam_v03_sent_align.json').read_text(encoding='utf-8'))

CN = {'零':0,'〇':0,'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
def cn2int(s):
    if not any(c in '十百千万亿' for c in s):
        try: return int(''.join(str(CN[c]) for c in s))
        except: return None
    total=0; sec=0; num=0
    for ch in s:
        if ch in CN: num=CN[ch]
        elif ch in '十百千万亿':
            u={'十':10,'百':100,'千':1000,'万':10000,'亿':100000000}[ch]
            if u>=10000:
                sec=(sec+num)*u if (sec+num) else u; total+=sec; sec=0
            else:
                if num==0: num=1
                sec+=num*u
            num=0
        else: return None
    return total+sec+num

def nums_all(s):
    s=unicodedata.normalize('NFKC',s).replace(',','').replace('，','').replace(' ','')
    out=set()
    for m in re.finditer(r'百分之([0-9]+(?:\.[0-9]+)?)',s): out.add(round(float(m.group(1))/100,6))
    for m in re.finditer(r'([0-9]+(?:\.[0-9]+)?)(万|亿|千)?',s):
        x=float(m.group(1)); u=m.group(2)
        if u=='万': x*=1e4
        elif u=='亿': x*=1e8
        elif u=='千': x*=1e3
        out.add(round(x,6))
    for m in re.finditer(r'[零〇一二两三四五六七八九十百千万亿]{1,8}',s):
        t=m.group(0)
        if len(t)==1 and t in '一二十百千万亿': continue
        v=cn2int(t)
        if v and 0<v<1e12: out.add(round(float(v),6))
    return out

def bg(s):
    s=re.sub(r'[^\u4e00-\u9fff]','',s); return set(s[i:i+2] for i in range(len(s)-1)) or ({s} if s else set())

SIM_MIN=0.15
out=[]
for c0 in E:
    ch=c0['ch']
    if str(ch) not in S: continue
    V=S[str(ch)]; TS=V['TS']; ZS=V['ZS']; ep=c0['paras']
    NE=[nums_all(x) for x in ep]
    n=0
    for ti,zj in V['pairs']:
        t=TS[ti][1]; z=ZS[zj][1]; ei=TS[ti][0]
        if len(t)<15 or len(z)<15: continue
        a=nums_all(t); b=nums_all(z)
        dv={v for v in a-b if v>40}|{v for v in b-a if v>40}
        if not dv: continue
        sim=len(bg(t)&bg(z))/max(1,len(bg(t)|bg(z)))
        if sim<SIM_MIN: continue
        if not (dv & NE[ei]): continue
        out.append({'ch':ch,'ti':ti,'zj':zj,'ei':ei,'zi':ZS[zj][0],'sim':round(sim,3),
                    'nt':sorted(a),'nz':sorted(b),'diff':sorted(dv),
                    't':t,'z':z,'en':ep[ei]})
        n+=1
    print('ch%-2d filtered numcands %3d'%(ch,n), flush=True)
(B/'cam_v03_numcands_sent.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL',len(out),Counter(x['ch'] for x in out))
