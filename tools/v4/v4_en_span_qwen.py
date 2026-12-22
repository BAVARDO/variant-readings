# -*- coding: utf-8 -*-
import json,sys,re,time,collections,os
from pathlib import Path
BASE=Path(os.environ.get('CAMWORK_ROOT', r'F:\camwork\工作文件'))
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
pref=sys.argv[1]
q={x['id']:x for x in json.loads((BASE/'团队'/'reaudit_queue.json').read_text(encoding='utf-8'))['queue']}
B=BASE/q[pref]['path'].split('/')[0]
sys.path.insert(0,str(BASE/'脚本')); import qwen_worker as qw
S=json.loads((B/(pref+'_sent_align.json')).read_text(encoding='utf-8'))
E=json.loads((B/(pref+'_en_chapters.json')).read_text(encoding='utf-8'))
if not isinstance(E,list): E=list(E.values())
G=json.loads((B/(pref+'_gap_recheck.json')).read_text(encoding='utf-8')); C={c['id']:c for c in json.loads((B/(pref+'_cands.json')).read_text(encoding='utf-8'))}
leak=collections.defaultdict(set)
for x in G:
 if (x.get('ans') or '').strip().strip('`* ').startswith('确认漏译'):
  c=C.get(x['id']);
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
outp=B/(pref+'_en_span_map.json'); out=json.loads(outp.read_text(encoding='utf-8')) if outp.exists() else {}
PROMPT='''下面 D 是一段英文原文。请为后面每个中文译句编号，在 D 里逐字找出它对应的英文原文片段。
- 片段必须是 D 中原文的连续字串，不可改动文字（含标点与引号）。
- 中文可能把英文两句合并，取覆盖其信息的最小连续片段即可。
- 找不到对应就填 ""。只返回JSON对象：{"0":"原文片段","1":"..."}，不要解释。

D：%s

中文句：
%s'''
for ch,es,ts in tasks:
 k=key(ch,es)
 if k in out: continue
 Dd=er(ch)['paras'][int(es)]
 lines='\n'.join('%d：%s'%(i,S[ch]['TS'][ti][1]) for i,ti in enumerate(ts))
 p=PROMPT%(Dd,lines)
 r=qw.ask_ex(p,max_tokens=600,label='v4_span %s %s'%(pref,k)); ans=r['text'].strip() if r['ok'] else ''
 m=re.search(r'\{.*\}',ans,re.S); rec=None
 try: rec=json.loads(m.group(0)) if m else None
 except: rec=None
 if not isinstance(rec,dict): print('FAIL parse',pref,k,ans[:150]); continue
 d={}
 for i,ti in enumerate(ts):
  qq=rec.get(str(i),rec.get(i,''))
  if not isinstance(qq,str): qq=''
  pos=Dd.find(qq) if qq else -1
  d[str(i)]={'ti':ti,'text':qq,'start':pos,'end':pos+len(qq) if pos>=0 else -1}
 out[k]=d; outp.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
 print('[%s] %s %s n=%d found=%d'%(time.strftime('%H:%M:%S'),pref,k,len(ts),sum(1 for x in d.values() if x['start']>=0)),flush=True)
print('done',pref,len(out),'tasks',len(tasks))
