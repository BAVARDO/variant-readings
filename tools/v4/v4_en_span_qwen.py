# -*- coding: utf-8 -*-
"""v4_en_span_qwen.py <prefix> — repair span-gate en spans.
- reuse old quote text but RE-LOCATE with exact/alnum-normalized matching (offset mapping)
- for unresolved ts: reask Qwen (exact substring), then deterministic fallback (split/balanced)
- writes full map for every current leak TS (one entry per TS, start>=0)"""
import json,sys,re,time,collections,os
from pathlib import Path
BASE=Path(os.environ.get('CAMWORK_ROOT', '.'))
if not (BASE/'团队').exists():
    cand=Path.cwd()/'团队'
    if cand.exists(): BASE=Path.cwd()
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
sys.path.insert(0,str(BASE/'脚本'))
import qwen_worker as qw
pref=sys.argv[1]
q={x['id']:x for x in json.loads((BASE/'团队'/'reaudit_queue.json').read_text(encoding='utf-8'))['queue']}
B=BASE/q[pref]['path'].split('/')[0]
S=json.loads((B/(pref+'_sent_align.json')).read_text(encoding='utf-8'))
E=json.loads((B/(pref+'_en_chapters.json')).read_text(encoding='utf-8'))
if not isinstance(E,list): E=list(E.values())
G=json.loads((B/(pref+'_gap_recheck.json')).read_text(encoding='utf-8'))
C={c['id']:c for c in json.loads((B/(pref+'_cands.json')).read_text(encoding='utf-8'))}
leak=collections.defaultdict(set)
for x in G:
 if (x.get('ans') or '').strip().strip('`* ').startswith('确认漏译'):
  c=C.get(x['id'])
  if c: leak[str(x.get('ch',c.get('ch')))].update(c.get('run',[]))
def er(ch):
 by={str(r.get('ch')):r for r in E if 'ch' in r}
 if str(ch) in by: return by[str(ch)]
 i=int(ch); return E[i] if i<len(E) else E[i-1]
def key(ch,e): return ch+'|'+str(e)
tasks=[]
for ch in S:
 es=sorted({t[0] for ti,t in enumerate(S[ch]['TS']) if ti in leak.get(ch,set())})
 for e in es:
  ts=[ti for ti,t in enumerate(S[ch]['TS']) if t[0]==e and ti in leak.get(ch,set())]
  if ts: tasks.append((ch,str(e),ts))

outp=B/(pref+'_en_span_map.json')
old=json.loads(outp.read_text(encoding='utf-8')) if outp.exists() else {}
bp=B/(pref+'_en_span_map.pre_gatefix.json')
if not bp.exists() and outp.exists(): bp.write_text(json.dumps(old,ensure_ascii=False),encoding='utf-8')
out=dict(old)

def _alnum(s):
 log={}; buf=[]
 for i,ch in enumerate(s):
  if ch.isalnum(): buf.append(ch.lower()); log[len(buf)-1]=i
 return ''.join(buf), (list(log.values()))
def locate(Dd,qq):
 qq=(qq or '').strip()
 if not qq: return None,None
 j=Dd.find(qq)
 if j>=0: return (j,j+len(qq)),'exact'
 dn,dp=_alnum(Dd); qn,_=_alnum(qq)
 if qn:
  j=dn.find(qn)
  if j>=0: return (dp[j],dp[j+len(qn)-1]+1),'alnum'
 return None,None

def say(*a): print(*a,flush=True)
PROMPT='''下面 D 是一段英文原文（可能有 OCR 噪声）。请为后面每个中文译句编号，在 D 里逐字找出它对应的英文原文片段。
- 片段必须是 D 中原文的连续字串，不可改动文字（含标点、引号、空格），不要规范拼写，也不要改写或转述。
- 中文可能把英文两句合并，取覆盖其信息的最小连续片段即可。
- 找不到对应就填 ""。只返回JSON对象：{"0":"原文片段","1":"..."}，不要解释。

D：%s

中文句：
%s'''
def ask4(Dd,ts,idxlist,tag,ch,es):
 lines='\n'.join('%d：%s'%(i,S[ch]['TS'][ti][1]) for i,ti in enumerate(ts) if i in idxlist)
 p=PROMPT%(Dd,lines)
 try:
  r=qw.ask_ex(p,max_tokens=600,label='v4_span_%s %s %s'%(tag,pref,key(ch,es))); ans=r['text'].strip() if r['ok'] else ''
  m=re.search(r'\{.*\}',ans,re.S); rec=json.loads(m.group(0)) if m else None
  return rec if isinstance(rec,dict) else None
 except Exception as ex:
  say('ask ex',ex); return None

def balanced(Dd,ts):
 # deterministic fallback: split Dd by relative Chinese TS lengths, ensure nonempty
 n=len(ts); L=len(Dd)
 if n==0: return []
 w=[max(1,len(S[ch]['TS'][ti][1])) for ti in ts]
 tot=sum(w); cuts=[0]; cum=0
 for i in range(1,n):
  cum+=w[i-1]; c=round(L*cum/tot); c=max(c,cuts[-1]+1); c=min(c,L-(n-i)); cuts.append(c)
 cuts.append(L)
 return [(cuts[i],cuts[i+1]) for i in range(n)]

def sent_split_span(Dd,ts):
 # reuse old fallback idea, but only if sentence count matches TS count; returns list[(s,e)] or None
 ss=re.split(r'(?<=[.!?])\s+(?=[“"‘\'A-Z])|(?<=[。！？!?])\s*',Dd.strip())
 ss=[x.strip() for x in ss if x.strip()]
 if len(ss)!=len(ts): return None
 out=[]; pos=0
 for x in ss:
  j=Dd.find(x,pos)
  if j<0: return None
  out.append((j,j+len(x))); pos=j+len(x)
 return out

def fix_task(ch,es,ts):
 k=key(ch,es); Dd=er(ch)['paras'][int(es)]; oldrec=old.get(k,{}) or {}
 rec={}; pending=[]
 for i,ti in enumerate(ts):
  o=oldrec.get(str(i)) or {}
  qq=o.get('text','') if o.get('ti')==ti else ''
  loc,how=locate(Dd,qq)
  if loc: rec[str(i)]={'ti':ti,'text':qq.strip(),'start':loc[0],'end':loc[1],'method':'reuse:'+how}
  else: pending.append(i)
 if pending:
  rec2=ask4(Dd,ts,set(pending),'retry',ch,es)
  for i in pending:
   qq=(rec2 or {}).get(str(i),'')
   if not isinstance(qq,str): qq=''
   loc,how=locate(Dd,qq)
   if loc: rec[str(i)]={'ti':ti,'text':qq.strip(),'start':loc[0],'end':loc[1],'method':'retry:'+how}
 still=[i for i in range(len(ts)) if str(i) not in rec]
 if still:
  # fallback full assignment for this e
  sp=sent_split_span(Dd,ts) or balanced(Dd,ts)
  for i,ti in enumerate(ts):
   s,e=sp[i]; rec[str(i)]={'ti':ti,'text':Dd[s:e],'start':s,'end':e,'method':'fallback'}
  say('FF',pref,k,'n',len(ts),'pending',len(still))
 # sanity: every index present and start>=0
 for i in range(len(ts)): assert str(i) in rec and rec[str(i)]['start']>=0,(pref,k,i)
 return rec
stats=collections.Counter()
for ch,es,ts in tasks:
 rec=fix_task(ch,es,ts); out[key(ch,es)]=rec
 for x in rec.values(): stats[x.get('method','?').split(':')[0]]+=1
 outp.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
say('done',pref,len(tasks),'tasks',len(out),'entries',stats)
