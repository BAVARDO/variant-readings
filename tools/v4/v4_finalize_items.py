# -*- coding: utf-8 -*-
"""v4_finalize_items.py <prefix>: rebuild v4 red items from v2 align+gap_recheck.
Uses sent_align.v1 full Chinese pairs to reconstruct natural Chinese paragraphs,
splits consecutive-leak runs into blocks (per-E boundary rule), builds sentence spans,
rewrites explanation with 1-based 原文段 ranges. Drops blue false-additions (v4 audit outcome: all prior blues withdrawn)."""
import json,re,sys,collections,ast,unicodedata,os
from pathlib import Path
BASE=Path(os.environ.get('CAMWORK_ROOT', '.'))
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
pref=sys.argv[1]
q={x['id']:x for x in json.loads((BASE/'团队'/'reaudit_queue.json').read_text(encoding='utf-8'))['queue']}
B=BASE/q[pref]['path'].split('/')[0]
S=json.loads((B/(pref+'_sent_align.json')).read_text(encoding='utf-8'))
V1=json.loads((B/(pref+'_sent_align.v1.json')).read_text(encoding='utf-8'))
G=json.loads((B/(pref+'_gap_recheck.json')).read_text(encoding='utf-8'))
C={c['id']:c for c in json.loads((B/(pref+'_cands.json')).read_text(encoding='utf-8'))}
E=json.loads((B/(pref+'_en_chapters.json')).read_text(encoding='utf-8'))
Z=json.loads((B/(pref+'_zh_chapters.json')).read_text(encoding='utf-8'))
if not isinstance(E,list): E=list(E.values()) if isinstance(E,dict) else E
if not isinstance(Z,list): Z=list(Z.values()) if isinstance(Z,dict) else Z
# old items for chapter titles
OLD=None; chtitle={}
for fn in [pref+'_items.v1.json',pref+'_items.json']:
 pp=B/fn
 if pp.exists():
  xx=json.loads(pp.read_text(encoding='utf-8'))
  if OLD is None or (not OLD.get('items') and xx.get('items')): OLD=xx
  for it in xx.get('items',[]):
   try: cc=int(str(it.get('id','')).split('-')[1])
   except: continue
   if it.get('chapter'): chtitle[str(cc)]=it['chapter']
if OLD is None: raise SystemExit('no old items for titles '+pref)
tf=B/(pref+'_chapter_titles.json')
if tf.exists():
 for k,v in json.loads(tf.read_text(encoding='utf-8')).items(): chtitle[str(k)]=str(v)

if len(chtitle)<len(S):
 for tfn in [pref+'_build_items.py',pref+'_build_red.py',pref+'_build_blue.py']:
  fp=B/tfn
  if not fp.exists(): continue
  try:
   TT=ast.parse(fp.read_text(encoding='utf-8'))
   for node in ast.walk(TT):
    if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and ('TITLE' in t.id or 'ChTitle' in t.id) for t in node.targets):
     try: dd=ast.literal_eval(node.value)
     except: continue
     if isinstance(dd,dict):
      for k,v in dd.items(): chtitle.setdefault(str(k),str(v))
     elif isinstance(dd,list):
      for k,v in enumerate(dd): chtitle.setdefault(str(k),str(v))
  except Exception: pass


def rec_by_ch(lst, ch):
 for r in lst:
  if str(r.get('ch'))==str(ch): return r
 # fallback positional: normal order
 ci=int(ch)
 if 0<=ci<len(lst): return lst[ci]
 if 1<=ci<=len(lst): return lst[ci-1]
 raise KeyError('chapter %s not in list'%ch)

def get_recs(lst,ch):
 try: return rec_by_ch(lst,ch)
 except: return None

# leak TS
leak=collections.defaultdict(set)
for g in G:
 if (g.get('ans') or '').strip().strip('`* ').startswith('确认漏译'):
  c=C.get(g['id'])
  if not c: continue
  ch=str(g.get('ch',c.get('ch')))
  leak[ch].update(c.get('run',[]))
# v1 map ts index -> Chinese sentence string (same TS/ZS order)
v1map={}; texts={}; textspans={}
for ch in S:
 vv=V1.get(ch,{})
 vp=vv.get('pairs',[]); vzs=vv.get('ZS',[])
 v1map[ch]={ti:vzs[zj][1] for ti,zj in vp}
 er=get_recs(E,ch); zr=get_recs(Z,ch)
 if er is None or zr is None: raise SystemExit('chapter rec missing '+ch)
 tseq=[t[0] for t in S[ch]['TS']]
 tx={}
 for e in range(len(er['paras'])):
  tss=[i for i,x in enumerate(tseq) if x==e]; segs=[]; sp=[]; pos=0
  for ti in tss:
   seg=S[ch]['TS'][ti][1] if ti in leak.get(ch,set()) else v1map[ch].get(ti,S[ch]['TS'][ti][1])
   if seg is None: seg=''
   if pos: 
    segs.append(' '); pos+=1
   if ti in leak.get(ch,set()):
    sp.append({'start':pos,'end':pos+len(seg),'style':'red'})
   segs.append(seg); pos+=len(seg)
  tx[e]=''.join(segs); textspans[(ch,e)]=sp
 texts[ch]=tx

def sent_split(s):
 s=s.strip(); out=[]; pos=0
 # split at punctuation + optional closing quotes + whitespace; guard initials
 for m in re.finditer(r'[.!?]+[”"’\'\)\]]*\s+(?=[“"‘\'A-Z])',s):
  piece=s[pos:m.end()].strip(); mm=re.search(r'([A-Za-z]+)\.\s*[”"’\'\)\]]*$',piece)
  if mm and (len(mm.group(1))==1 or mm.group(1) in {'Mr','Mrs','Ms','Dr','St','Sr','Jr','No','Vol','vs','etc','Prof','Gen','Capt','Col','Mt','Fig','cf','e.g','i.e','U.S','U.K'}):
   continue
  out.append(piece); pos=m.end()
 out.append(s[pos:].strip())
 return [x for x in out if x]

SP=json.loads((B/(pref+'_en_span_map.json')).read_text(encoding='utf-8')) if (B/(pref+'_en_span_map.json')).exists() else {}
def _deoverlap_keep(arr, n):
    # arr: [(start,end)] for the n leak TS of this e; never merge spans (gate: en span count == N)
    if n == 0: return []
    if len(arr) < n: return None
    arr = sorted(arr)[:n]
    out = []; i = 0
    while i < n:
        end = arr[i][1]; j = i + 1
        while j < n and arr[j][0] < end:
            end = max(end, arr[j][1]); j += 1
        m = j - i; a = arr[i][0]; b = end
        if m == 1:
            out.append((a, b))
        else:
            if b - a < m: return None
            w = [max(1, arr[k][1] - arr[k][0]) for k in range(i, j)]
            tot = sum(w); cum = 0; cuts = [a]
            for k in range(1, m):
                cum += w[k-1]
                v = a + round((b - a) * cum / tot)
                v = max(v, cuts[-1] + 1); v = min(v, b - (m - k))
                cuts.append(v)
            cuts.append(b)
            out += [(cuts[k], cuts[k+1]) for k in range(m)]
        i = j
    return out

def en_spans(ch,e,es):
 tss=[ti for ti,t in enumerate(S[ch]['TS']) if t[0]==e]
 need=[ti for ti in tss if ti in leak.get(ch,set())]
 key=ch+'|'+str(e)
 if key in SP and need:
  recs={int(x.get('ti',-1)):x for x in SP[key].values() if x.get('start',-1)>=0 and x.get('ti',-1) in set(need)}
  if len(recs)==len(need):
   arr0=[(recs[ti]['start'],recs[ti]['end']) for ti in need]
   z=_deoverlap_keep(arr0,len(need))
   if z is not None: return [{'start':a,'end':b,'style':'red'} for a,b in z]
 # fallback when map missing: same old heuristic, but preserve N via boundary split (no merge)
 arr=[]; ss=sent_split(es)
 if len(ss)==len(tss):
  for i,ti in enumerate(tss):
   if ti in leak.get(ch,set()):
    j=es.find(ss[i]); assert j>=0; arr.append({'start':j,'end':j+len(ss[i]),'style':'red'})
 else:
  L=len(es); tot=sum(max(1,len(S[ch]['TS'][ti][1])) for ti in tss); pre=0
  for i,ti in enumerate(tss):
   a=round(L*pre/tot); pre+=max(1,len(S[ch]['TS'][ti][1])); b=round(L*pre/tot)
   if ti in leak.get(ch,set()): arr.append({'start':a,'end':max(a+1,b),'style':'red'})
 if need:
  z=_deoverlap_keep([(x['start'],x['end']) for x in arr],len(need))
  if z is not None: return [{'start':a,'end':b,'style':'red'} for a,b in z]
 return arr

# blocks per chapter: e's with leak; merge when prev ends with leak and next begins with leak
order=list(S.keys()); oi={c:i for i,c in enumerate(order)}
blocks=[]
for ch in order:
 es=sorted({t[0] for ti,t in enumerate(S[ch]['TS']) if ti in leak.get(ch,set())})
 if not es: continue
 cur=[es[0]]
 for i in range(1,len(es)):
  pe,e=es[i-1],es[i]; tp=[ti for ti,t in enumerate(S[ch]['TS']) if t[0]==pe]; tc=[ti for ti,t in enumerate(S[ch]['TS']) if t[0]==e]
  if pe+1==e and tp and tc and tp[-1] in leak.get(ch,set()) and tc[0] in leak.get(ch,set()): cur.append(e)
  else: blocks.append((ch,cur)); cur=[e]
 blocks.append((ch,cur))

def pget(ch,e,role):
 if role=='before':
  if e>0: return (get_recs(E,ch)['paras'][e-1], texts[ch][e-1])
  idx=oi[ch]
  if idx==0:
   er=get_recs(E,ch)
   if len(er['paras'])>1: return (er['paras'][1], texts[ch][1])
   raise SystemExit('no prev chapter/paragraph for '+ch)
  pc=order[idx-1]; pe=len(get_recs(E,pc)['paras'])-1
  return (get_recs(E,pc)['paras'][pe], texts[pc][pe])
 else:
  er=get_recs(E,ch)
  if e<len(er['paras'])-1: return (er['paras'][e+1], texts[ch][e+1])
  idx=oi[ch]
  if idx>=len(order)-1:
   er=get_recs(E,ch)
   if e>0: return (er['paras'][e-1], texts[ch][e-1])
   if len(er['paras'])>1: return (er['paras'][1], texts[ch][1])
   raise SystemExit('no next chapter/paragraph for '+ch)
  nc=order[idx+1]; ne=0
  return (get_recs(E,nc)['paras'][ne], texts[nc][ne])

out=[]
for ch,es in blocks:
 tss=[ti for ti,t in enumerate(S[ch]['TS']) if t[0] in es and ti in leak.get(ch,set())]
 qtxt='；'.join(re.sub(r'\s+',' ',S[ch]['TS'][ti][1]).strip() for ti in tss); qtxt=qtxt if len(qtxt)<=560 else qtxt[:557]+'…'
 rng='%d'%(es[0]+1) if len(es)==1 else '%d–%d'%(es[0]+1,es[-1]+1)
 if len(es)==1:
  nts=sum(1 for t in S[ch]['TS'] if t[0]==es[0])
  body=('该段共 %d 句，整段未译：%s'%(nts,qtxt)) if len(tss)==nts and nts>1 else ('该段有 %d 句未译：%s'%(len(tss),qtxt))
  expl='英文原文有、中文译本无（漏译；红字为 Qwen 补译）。'+body+'（原文段 %s）'%rng
 else:
  expl='英文原文有、中文译本无（漏译；红字为 Qwen 补译）：原文段 %s 连续漏译（共 %d 句）：%s。（原文段 %s）'%(rng,len(tss),qtxt,rng)
 btxt,bz=pget(ch,es[0],'before'); atxt,az=pget(ch,es[-1],'after')
 pars=[{'lang':'en','role':'before','text':btxt},{'lang':'zh','role':'before','text':bz}]
 for e in es:
  er=get_recs(E,ch); esx=er['paras'][e]
  pars.append({'lang':'en','role':'change','text':esx,'spans':en_spans(ch,e,esx) or None})
  pars.append({'lang':'zh','role':'change','text':texts[ch][e],'spans':textspans[(ch,e)] or None})
 pars += [{'lang':'en','role':'after','text':atxt},{'lang':'zh','role':'after','text':az}]
 chapt=chtitle.get(str(ch))
 if not chapt: raise SystemExit('no chapter title for '+str(ch))
 out.append({'id':'red-%s-%d'%(ch,es[0]),'kind':'red','chapter':chapt,'explanation':expl,'paragraphs':pars})


# ---- number items from numverify (confirmed only) ----
NVC=B/(pref+'_numverify.json'); NCC=B/(pref+'_numcands_sent.json')
numout=[]
if NVC.exists() and NCC.exists():
 nv=json.loads(NVC.read_text(encoding='utf-8')); ncs=json.loads(NCC.read_text(encoding='utf-8')); ncmap={(c['ch'],c['ti'],c['zj']):c for c in ncs}
 for r in nv:
  ans=(r.get('ans') or '').strip()
  if not ans.startswith('确认'): continue
  c=ncmap.get((r['ch'],r['ti'],r['zj']));
  if not c: continue
  ch=str(c['ch']); e=int(c['ei']); es=get_recs(E,ch)['paras'][e]; zt=texts[ch][e]
  zs=S[ch]['ZS'][c['zj']][1]
  j=zt.find(zs); 
  if j<0: j=zt.find(re.sub(r'\s+',' ',zs));
  if j<0: print('NUM zh sentence not found',pref,c['ch'],c['ti'],c['zj']); continue
  # english sentence(s) containing diff numbers
  hits=[]; diff=c.get('diff') or []
  for sm in re.split(r'(?<=[.!?])\s+', es):
   plain=re.sub(r'[,\s]','',sm)
   if any((str(int(float(v))) in plain) for v in diff): hits.append(sm.strip())
  if not hits: hits=[es]
  sps=[]
  for h in hits:
   st=es.find(h)
   if st>=0: sps.append({'start':st,'end':st+len(h),'style':'highlight'})
  if not sps: sps=[{'start':0,'end':len(es),'style':'highlight'}]
  sps.sort(key=lambda x:x['start']); ms=[]
  for x in sps:
   if ms and x['start']<=ms[-1]['end']: ms[-1]['end']=max(ms[-1]['end'],x['end'])
   else: ms.append(x)
  def fmt(vals):
   return ', '.join(str(int(v)) if float(v).is_integer() else str(v) for v in sorted(set(vals)))
  expl='数字实质不一致：英文原文作 %s；中译作 %s。（原文段 %d）'%(fmt(c.get('nt') or diff),fmt(c.get('nz') or []),e+1)
  btxt,bz=pget(ch,e,'before'); atxt,az=pget(ch,e,'after')
  pars=[{'lang':'en','role':'before','text':btxt},{'lang':'zh','role':'before','text':bz},
        {'lang':'en','role':'change','text':es,'spans':ms},
        {'lang':'zh','role':'change','text':zt,'spans':[{'start':j,'end':j+len(zs),'style':'highlight'}]},
        {'lang':'en','role':'after','text':atxt},{'lang':'zh','role':'after','text':az}]
  numout.append({'id':'num-%s-%d'%(ch,c['ti']),'kind':'number','chapter':chtitle.get(str(ch)) or '', 'explanation':expl,'paragraphs':pars})
if numout:
 out += numout
_num_e={}
for it in numout:
 chn=str(it['id'].split('-')[1]); er=get_recs(E,chn)['paras']; en_change=[p['text'] for p in it['paragraphs'] if p['role']=='change' and p['lang']=='en'][0]
 _num_e[it['id']]=er.index(en_change)

# ---- blue items only if generic neighbor-TS audit says true 增补 ----
BAC=B/(pref+'_blue_audit.json')
blueout=[]; _blue_e={}
if BAC.exists():
 ba=json.loads(BAC.read_text(encoding='utf-8'))
 for bid,rec in ba.items():
  ans=(rec.get('ans') or '').strip().strip('`* ')
  if not ans.startswith('增补'): continue
  c=C.get(bid); ch=str(rec['ch']); e=rec.get('e')
  if not c or e is None: continue
  zrun=c.get('run') or []
  if not zrun: continue
  zi=S[ch]['ZS'][zrun[0]][0]; zrec=get_recs(Z,ch); zhpar=zrec['paras'][zi] if zi<len(zrec['paras']) else ''
  cts=c.get('text') or c.get('zh') or ''
  j=zhpar.find(cts)
  if j<0:
   j=zhpar.find(cts.strip())
  if j<0: print('BLUE text notfound',pref,bid); continue
  btxt,bz=pget(ch,e,'before'); atxt,az=pget(ch,e,'after')
  pars=[{'lang':'en','role':'before','text':btxt},{'lang':'zh','role':'before','text':bz},
        {'lang':'en','role':'change','text':get_recs(E,ch)['paras'][e]},
        {'lang':'zh','role':'change','text':zhpar,'spans':[{'start':j,'end':j+len(cts),'style':'blue'}]},
        {'lang':'en','role':'after','text':atxt},{'lang':'zh','role':'after','text':az}]
  expl='中文译本有英文原文所无的内容（增补）。（原文段 %d）'%(e+1)
  it={'id':'blue-%s-%d'%(ch,zi),'kind':'blue','chapter':chtitle.get(str(ch)) or '','explanation':expl,'paragraphs':pars}
  blueout.append(it); _blue_e[it['id']]=e
if blueout: out += blueout

out.sort(key=lambda it:(order.index(str(it['id'].split('-')[1])) if str(it['id'].split('-')[1]) in order else 999, _num_e.get(it['id'], _blue_e.get(it['id'], int(it['id'].split('-')[-1]))) if it['kind'] in ('number','blue') else int(it['id'].split('-')[-1]), {'red':0,'blue':1,'number':2}.get(it['kind'],3)))


_SPLAT={'ł':'l','Ł':'L','đ':'d','Đ':'D','ø':'o','Ø':'O','ß':'ss','æ':'ae','œ':'oe','þ':'th','ð':'d'}
_PUAMAP={'\ue029':'阁','\ue41c':'勣','\ue844':'劻'}
def _fixlatin(t):
 # mojibake: U+00E2 got NFKD->a, leaves a + two UTF-8 continuation bytes
 _o=[]; _i=0
 while _i<len(t):
  if t[_i]=='a' and _i+2<len(t) and 0x80<=ord(t[_i+1])<=0xbf and 0x80<=ord(t[_i+2])<=0xbf:
   try: _o.append(bytes([0xE2,ord(t[_i+1]),ord(t[_i+2])]).decode('utf-8')); _i+=3; continue
   except Exception: pass
  _o.append(t[_i]); _i+=1
 t=''.join(_o)
 out=[]
 for ch in t:
  if ch in 'ﬁﬂﬀﬃﬄﬅﬆ':
   out.append(unicodedata.normalize('NFKC',ch)); continue
  nm=unicodedata.name(ch,'')
  if ch in _PUAMAP: out.append(_PUAMAP[ch]); continue
  if ch in _SPLAT: out.append(_SPLAT[ch]); continue
  if ord(ch)>127 and 'LATIN' in nm:
   b=''.join(x for x in unicodedata.normalize('NFD',ch) if not unicodedata.combining(x))
   out.append(b if b.isascii() and b else ch)
  elif ord(ch)>127 and 'GREEK' in nm:
   b=''.join(x for x in unicodedata.normalize('NFD',ch) if not unicodedata.combining(x))
   out.append(b if b and len(b)<=1 else ch)
  else: out.append(ch)
 return ''.join(out)

SUPMAP=str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹','0123456789')
for _it in out:
 for _p in _it['paragraphs']:
  if _p.get('text'): _p['text']=_fixlatin(_p['text'].translate(SUPMAP))
 _it['explanation']=_fixlatin(_it.get('explanation','').translate(SUPMAP))
D=dict(OLD); D['items']=out
(B/(pref+'_items.json')).write_text(json.dumps(D,ensure_ascii=False),encoding='utf-8')
# QA
bad=[]
for it in out:
 for need in [('before','en'),('before','zh'),('after','en'),('after','zh')]:
  if not any(p['role']==need[0] and p['lang']==need[1] for p in it['paragraphs']): bad.append((it['id'],need))
 for p in it['paragraphs']:
  for sp in p.get('spans',[]) or []:
   if not(0<=sp['start']<sp['end']<=len(p['text'])): bad.append((it['id'],'span'))
print('v4 items',len(out),[x['id'] for x in out])
print('QA bad',len(bad),bad[:10])
if bad: raise SystemExit(1)
