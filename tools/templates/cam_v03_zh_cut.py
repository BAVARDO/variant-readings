# -*- coding: utf-8 -*-
"""剑桥中国史 中文 v03（隋唐史上）→ 10 章；剔脚注段（①②…）与译者后记。"""
import json, re
from pathlib import Path
B=Path(__file__).resolve().parent
Z=json.loads((B/'cam_zh_volumes.json').read_text(encoding='utf-8'))[1]
bl=Z['blocks']; FN=re.compile(r'^\s*[①-⑳㉑-㉟]')
idx=[i for i,b in enumerate(bl) if b['k']=='h' and re.match(r'^\s*第\s*[一二三四五六七八九十]+\s*章',b['t'])]
assert len(idx)==10,len(idx)
last_end=len(bl)
for j in range(idx[-1]+1,len(bl)):
    if bl[j]['k']=='h' and bl[j]['t'].strip()=='后记': last_end=j; break
out=[]
for k,i in enumerate(idx):
    j=idx[k+1] if k+1<len(idx) else last_end
    paras=[]; heads=[]; nfn=0
    for x in bl[i+1:j]:
        if x['k']=='h': heads.append(x['t'])
        elif FN.match(x['t']): nfn+=1
        else: paras.append(x['t'])
    out.append({'ch':k+1,'key':'ch%d'%(k+1),'title':bl[i]['t'],'paras':paras,'heads':heads})
    print('ch%-2d paras %4d (fn %3d) heads %2d chars %7d'%(k+1,len(paras),nfn,len(heads),sum(len(x) for x in paras)))
(B/'cam_v03_zh_chapters.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
print('total body paras',sum(len(c['paras']) for c in out))
