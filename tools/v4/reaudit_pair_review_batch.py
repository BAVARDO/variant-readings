# -*- coding: utf-8 -*-
"""reaudit_pair_review_batch.py <prefix> [batchsize=20] — 全量 Qwen 语义审 sent_align pairs（batch, resume）."""
import json, os, sys, time, re, math
from pathlib import Path
from datetime import datetime
BASE=Path(os.environ.get('CAMWORK_ROOT', r'F:\camwork\工作文件'))
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
sys.path.insert(0,str(BASE/'脚本'))
import qwen_worker as qw
pref=sys.argv[1]
BATCH=int(sys.argv[2]) if len(sys.argv)>2 else 20

def find(x):
 c=[p for p in BASE.rglob(x) if 'bak' not in str(p).lower() and p.name==x]
 if not c: raise SystemExit('not found '+x)
 return c[0]
sp=find(pref+'_sent_align.json'); B=sp.parent
S=json.loads(sp.read_text(encoding='utf-8'))
outp=B/(pref+'_pair_review.json')
out=json.loads(outp.read_text(encoding='utf-8')) if outp.exists() else []

def cls(a):
 a=(a or '').strip()
 if a.startswith('不一致'): return '不一致'
 if a.startswith('一致'): return '一致'
 if a=='ERR': return 'ERR'
 return '其他'

done={(int(x['ch']),x['k']) for x in out if cls(x.get('ans'))!='ERR'}
allp=[]
for ch in S:
 for k,(ti,zj) in enumerate(S[ch]['pairs']): allp.append((int(ch),k,ti,zj))
todo=[x for x in allp if (x[0],x[1]) not in done]
print('[%s] %s pairs=%d done=%d todo=%d batch=%d'%(datetime.now().strftime('%H:%M:%S'),pref,len(allp),len(done),len(todo),BATCH),flush=True)

PROMPT='''你是翻译对齐审核员。下面有 %d 个编号对，A 是原文的中文机器直译，B 是中文译本原句。
逐对判断 B 是否表达了 A 的同一陈述：允许改写、语序调整、专名音译差异；但人物/主体、数量、时间、地点、因果、动作必须对得上。
不要因为两句都出现同一个词或人名就判一致；只是同一话题、上文猜测、邻句，或只译了半句，都判不一致。
只输出 JSON 数组，列出判为不一致的编号（如 [2,7]）。其余默认一致；全一致输出 []。不要解释。

%s'''

def save(out):
 tmp=str(outp)+'.tmp'; open(tmp,'w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False)); os.replace(tmp,outp)

def one_by_one(chunk):
 bad=set()
 for j,(ch,k,ti,zj) in enumerate(chunk):
  a=S[str(ch)]['TS'][ti][1]; b=S[str(ch)]['ZS'][zj][1]
  p=('判断以下两句是否表达同一陈述（可改写，但人物/数量/时间/因果要对应）：\nA：%s\nB：%s\n只回：一致 或 不一致'%(a[:500],b[:500]))
  res=None
  for _try in range(3):
   r=qw.ask_ex(p,max_tokens=20,label='pair_fallback %s/%d'%(pref,k)); ans=r['text'].strip() if r['ok'] else ''
   if '不一致' in ans[:12]: res=False; break
   if ans.startswith('一致') or ans.startswith('同') or '一致' in ans[:8]: res=True; break
   print(' fallback retry %d ans=%r'%(_try,ans[:80]),flush=True)
  if res is None: return None
  if not res: bad.add(j+1)
 return bad

t0=time.time(); nb=0
for st in range(0,len(todo),BATCH):
 chunk=todo[st:st+BATCH]; n=len(chunk)
 lines=[]
 for i,(ch,k,ti,zj) in enumerate(chunk,1):
  a=S[str(ch)]['TS'][ti][1]; b=S[str(ch)]['ZS'][zj][1]
  lines.append('%d) A：%s\n   B：%s'%(i,a[:400],b[:400]))
 p=PROMPT%(n,'\n'.join(lines)); tt=time.time(); r=qw.ask_ex(p,max_tokens=2000,label='pairbatch %s %d'%(pref,st))
 ans=r['text'].strip() if r['ok'] else ''
 m=re.search(r'\[[\d,\s]*\]',ans)
 bad=None
 if m:
  try: vals=json.loads(m.group(0)); bad={int(v) for v in vals if 1<=int(v)<=n}
  except: bad=None
 if bad is None:
  try:
   zz=re.sub(r'^```(?:json)?\s*|\s*```$','',ans.strip())
   arr=json.loads(zz)
   if isinstance(arr,list):
    vals=[]
    for e in arr:
     if isinstance(e,(int,float)): vals.append(int(e))
     elif isinstance(e,dict):
      for kk in ('id','编号','pair','index','编号对'):
       if kk in e: vals.append(int(e[kk])); break
    bad={v for v in vals if 1<=v<=n}
  except Exception: bad=None
 if bad is None and re.search(r'全[部都]?一致|没有不一致|无[一-龥]{0,3}不一致',ans): bad=set()
 if bad is None:
  print('[%s] parsefail %s st=%d ans=%r -> fallback'%(datetime.now().strftime('%H:%M:%S'),pref,st,ans[:200]),flush=True); bad=one_by_one(chunk)
 if bad is None:
  print(' FALLBACK FAIL; stop for now',flush=True); break
 for i,(ch,k,ti,zj) in enumerate(chunk,1):
  out.append({'ch':int(ch),'k':k,'ti':ti,'zj':zj,'ans':'不一致' if i in bad else '一致'})
 save(out); nb+=1
 print('[%s] %s %d/%d batch %d..%d  bad=%d  %.1fs'%(datetime.now().strftime('%H:%M:%S'),pref,st+n,len(todo),st+1,st+n,len(bad),time.time()-tt),flush=True)
print('[%s] DONE %s reviewed %d/%d in %.0fs'%(datetime.now().strftime('%H:%M:%S'),pref,len(out),len(allp),time.time()-t0),flush=True)
