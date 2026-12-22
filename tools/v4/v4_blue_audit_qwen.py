# -*- coding: utf-8 -*-
import json,sys,re,time,collections,os
from pathlib import Path
BASE=Path(os.environ.get('CAMWORK_ROOT', r'F:\camwork\工作文件'))
sys.path.insert(0,str(Path(__file__).resolve().parent.parent)); pref=sys.argv[1]
q={x['id']:x for x in json.loads((BASE/'团队'/'reaudit_queue.json').read_text(encoding='utf-8'))['queue']}
B=BASE/q[pref]['path'].split('/')[0]
sys.path.insert(0,str(BASE/'脚本')); import qwen_worker as qw
G=json.loads((B/(pref+'_gap_recheck.json')).read_text(encoding='utf-8'))
C={c['id']:c for c in json.loads((B/(pref+'_cands.json')).read_text(encoding='utf-8'))}
S=json.loads((B/(pref+'_sent_align.json')).read_text(encoding='utf-8'))
E=json.loads((B/(pref+'_en_chapters.json')).read_text(encoding='utf-8'))
if not isinstance(E,list): E=list(E.values())
def er(ch):
 by={str(r.get('ch')):r for r in E if 'ch' in r}
 if str(ch) in by: return by[str(ch)]
 i=int(ch); return E[i] if i<len(E) else E[i-1]
outp=B/(pref+'_blue_audit.json'); out=json.loads(outp.read_text(encoding='utf-8')) if outp.exists() else {}
PROMPT='''下面 B 是判为“中文译者增补”的一段。候选A是同一外文邻段里**所有**句子的中文机器直译（含被判漏译的 et 句、也包括已成对的句）：
%s

请逐句判断 B 是否其实是这些候选A句的译文/转述（允许改写）。如果不属于增补：
回一行：非增补|对应候选编号=<逗号列表>|B逐字quote
若真的是原文里没有的增补：
回一行：增补|<简短理由>
不要受“以前判为增补”的影响，只看内容是否对得上。

B：
%s'''
target=[g for g in G if (g.get('ans') or '').strip().strip('`* ').startswith('确认增补')]
print('blue targets',pref,len(target),flush=True)
for g in target:
 id=g['id']
 if id in out: continue
 c=C.get(id)
 if not c: continue
 ch=str(g.get('ch',c.get('ch')))
 cts=c.get('text') or c.get('zh') or ''
 ep=er(ch)['paras']; found=set()
 # find E paragraphs that make up c['en']
 en=c.get('en') or ''
 for i,p in enumerate(ep):
  if p and len(p)>20 and p.strip() in en: found.add(i)
 if not found:
  # try short prefix match
  for i,p in enumerate(ep):
   if p[:60] and p[:60] in en: found.add(i)
 e=min(found) if found else None
 cands=[]
 if e is not None:
  for ee in [e-1,e,e+1]:
   for ti,t in enumerate(S[ch]['TS']):
    if t[0]==ee: cands.append((ti,t[1]))
 lines='\n'.join('%d. %s'%(ti,tx[:300]) for ti,tx in cands) or (en[:4000])
 p=PROMPT%(lines,cts[:3000]); t=time.time(); r=qw.ask_ex(p,max_tokens=400,label='v4_blue_audit %s %s'%(pref,id)); ans=(r['text'].strip() if r['ok'] else 'ERR')
 out[id]={'ch':ch,'e':e,'ans':ans[:1000],'ts_cands':[ti for ti,_ in cands]}
 outp.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
 print('[%s] %s -> %s (%.1fs)'%(time.strftime('%H:%M:%S'),id,ans.replace('\n',' ')[:150],time.time()-t),flush=True)
print('DONE',pref,len(out))
