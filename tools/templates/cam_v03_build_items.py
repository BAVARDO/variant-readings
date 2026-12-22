# -*- coding: utf-8 -*-
"""Vol15 items 构建：13 number + 14 red（漏译连块） + 26 blue（增补连段）。
只从已二轮确认的条目建；不确认的不入。
"""
import json, re
from pathlib import Path
from collections import defaultdict

B = Path(__file__).resolve().parent
E = json.loads((B / 'cam_v03_en_chapters.json').read_text(encoding='utf-8'))
Z = json.loads((B / 'cam_v03_zh_chapters.json').read_text(encoding='utf-8'))
S = json.loads((B / 'cam_v03_sent_align.json').read_text(encoding='utf-8'))
A = json.loads((B / 'cam_v03_para_align.json').read_text(encoding='utf-8'))
ED = {c['ch']: c for c in E}
ZD = {c['ch']: c for c in Z}
CANDS = {c['id']: c for c in json.loads((B / 'cam_v03_cands.json').read_text(encoding='utf-8'))}
GAPRE = json.loads((B / 'cam_v03_gap_recheck.json').read_text(encoding='utf-8'))
GAPJ = {x['id']: x for x in json.loads((B / 'cam_v03_cand_judg.json').read_text(encoding='utf-8'))}
NUMC = {(c['ch'], c['ti'], c['zj']): c for c in json.loads((B / 'cam_v03_numcands_sent.json').read_text(encoding='utf-8'))}
NUMJ = {(x['ch'], x['ti'], x['zj']): x for x in json.loads((B / 'cam_v03_num_judg_sent.json').read_text(encoding='utf-8'))}
NUMV = json.loads((B / 'cam_v03_numverify.json').read_text(encoding='utf-8'))

EN_TITLE = {1:'INTRODUCTION',2:'THE SUI DYNASTY (581-617)',3:"THE FOUNDING OF THE T'ANG DYNASTY: KAO-TSU (REIGN 618-26)",
4:"T'AI-TSUNG (REIGN 626-49) THE CONSOLIDATOR",5:'KAO-TSUNG (REIGN 649-83) AND THE EMPRESS WU: THE INHERITOR AND THE USURPER',
6:'THE REIGNS OF THE EMPRESS WU, CHUNG-TSUNG AND JUI-TSUNG (684-712)',7:'HSUAN-TSUNG (REIGN 712-56)',
8:"COURT AND PROVINCE IN MID- AND LATE T'ANG",9:"COURT POLITICS IN LATE T'ANG TIMES",10:"THE END OF THE T'ANG"}
ZH_TITLE = {1:'导言',2:'隋朝（581—617年）',3:'唐王朝的建立：夺取政权的经过',4:'唐政权的巩固者唐太宗',
5:'高宗（649—683年在位）与武后：继承者和篡夺者',6:'武后、中宗和睿宗的统治',7:'玄宗（712—756年在位）',
8:'中唐和晚唐的宫廷和地方',9:'晚唐的宫廷政治',10:'唐朝之灭亡'}
CH_TITLE = {ch: '第%d章 %s｜%s' % (ch, EN_TITLE[ch], ZH_TITLE[ch]) for ch in range(1,11)}

def clean_ans(a):
    return (a or '').strip().strip('*').strip()

def body_of(a, heads):
    a = clean_ans(a).replace('**', '').strip()
    for h in heads:
        if a.startswith(h):
            return a[len(h):].lstrip('：: ').strip()
    return a

def span(text, sub, style):
    i = text.find(sub)
    if i < 0: return None
    return {'start': i, 'end': i + len(sub), 'style': style}

def p(lang, role, text, spans=None, color=None, highlight=False):
    d = {'lang': lang, 'role': role, 'text': text}
    if spans: d['spans'] = spans
    if color: d['color'] = color
    if highlight: d['highlight'] = True
    return d

def numeric_spans_en(text, diff):
    """Highlight sentences (incl. numbers) in English text."""
    spans = []
    for m in re.finditer(r'[^.!?]+(?:[.!?]+["\')\]]*|$)', text):
        seg = m.group(0)
        plain = seg.replace(',', '').replace(' ', '')
        if any(str(int(v)) in plain for v in diff):
            s0 = len(seg) - len(seg.lstrip()); e0 = len(seg.rstrip())
            if e0 > s0: spans.append({'start': m.start()+s0, 'end': m.start()+e0, 'style': 'highlight'})
    if spans: return spans
    for m in re.finditer(r'[0-9][0-9,\.]*', text):
        try: v = float(m.group(0).replace(',', ''))
        except: continue
        if v in diff: spans.append({'start': m.start(), 'end': m.end(), 'style': 'highlight'})
    return spans

def pairs_for(ch):
    return [tuple(x) for x in A[str(ch)]['pairs']]

items = []

# ---------- number items ----------
for v in NUMV:
    if not clean_ans(v['ans']).startswith('确认'): continue
    key = (v['ch'], v['ti'], v['zj'])
    c = NUMC[key]; ch = v['ch']
    ps = pairs_for(ch)
    try:
        k = ps.index((c['ei'], c['zi']))
        before = ps[k-1] if k > 0 else None
        after = ps[k+1] if k + 1 < len(ps) else None
    except ValueError:
        bb = [q for q in ps if q[0] < c['ei']]; aa = [q for q in ps if q[0] > c['ei']]
        before = max(bb, key=lambda t: t[0]) if bb else None
        after = min(aa, key=lambda t: t[0]) if aa else None
        print('  num fallback ctx', ch, c['ti'], 'ei', c['ei'], bool(before), bool(after))
    pars = []
    if before:
        eb, zb = before
        pars.append(p('en', 'before', ED[ch]['paras'][eb]))
        pars.append(p('zh', 'before', ZD[ch]['paras'][zb]))
    en = ED[ch]['paras'][c['ei']]; zh = ZD[ch]['paras'][c['zi']]
    diff = set(c['diff'])
    ses = numeric_spans_en(en, diff)
    szs = span(zh, c['z'], 'highlight')
    if szs is None:
        # fallback: numeric tokens in zh sentence
        pass
    pars.append(p('en', 'change', en, spans=ses if ses else None))
    pars.append(p('zh', 'change', zh, spans=[szs] if szs else None))
    if after:
        ea, za = after
        pars.append(p('en', 'after', ED[ch]['paras'][ea]))
        pars.append(p('zh', 'after', ZD[ch]['paras'][za]))
    vb = body_of(v['ans'], ['确认'])
    jb = body_of(NUMJ[key]['ans'], ['不一致'])
    expl = vb if len(vb) > 2 else jb
    expl = re.sub(r'(?<![A-Za-z])A(?![A-Za-z])', '英文原文', expl)
    expl = re.sub(r'(?<![A-Za-z])B(?![A-Za-z])', '中文译本', expl)
    expl = re.sub(r'^[；;，,\s]+', '', expl).strip()
    if not expl: expl = '英文原文与中文译本数字不一致。'
    expl = expl + '（原书 PDF 第%d页）' % v['page']
    items.append({'id': 'num-%d-%d' % (ch, c['ti']), 'kind': 'number', 'chapter': CH_TITLE[ch],
                  'explanation': expl, 'paragraphs': pars})

# ---------- gap groups ----------
zt = [x for x in GAPRE if clean_ans(x['ans']).startswith('确认增补')]
et = [x for x in GAPRE if clean_ans(x['ans']).startswith('确认漏译')]

def grp_by_zis(xs):
    byc = defaultdict(set)
    for x in xs:
        c = CANDS[x['id']]
        for i in c['run']: byc[x['ch']].add(S[str(x['ch'])]['ZS'][i][0])
    out = []
    for ch, zs in byc.items():
        zz = sorted(zs); runs = []; cur = []
        for q in zz:
            if cur and q == cur[-1] + 1: cur.append(q)
            else:
                if cur: runs.append(cur)
                cur = [q]
        if cur: runs.append(cur)
        for r in runs: out.append((ch, r))
    return out

# blue
for ch, zis in grp_by_zis(zt):
    zset = set(zis)
    cs = [CANDS[x['id']] for x in zt if CANDS[x['id']]['ch'] == ch and any(S[str(ch)]['ZS'][i][0] in zset for i in CANDS[x['id']]['run'])]
    ps = pairs_for(ch)
    before = [pq for pq in ps if pq[1] < min(zis)]
    after = [pq for pq in ps if pq[1] > max(zis)]
    pars = []
    if before:
        eb, zb = max(before, key=lambda t: t[1])
        pars.append(p('en','before', ED[ch]['paras'][eb])); pars.append(p('zh','before', ZD[ch]['paras'][zb]))
    # per-zi blue spans from runs
    byzi = defaultdict(list)
    for c in cs:
        for i in c['run']:
            zi = S[str(ch)]['ZS'][i][0]
            if zi in zset: byzi[zi].append(S[str(ch)]['ZS'][i][1])
    for zi in zis:
        ztext = ZD[ch]['paras'][zi]
        sps = []; cursor = 0
        for piece in byzi.get(zi, []):
            j = ztext.find(piece, cursor)
            if j < 0: j = ztext.find(piece)
            if j < 0: continue
            sps.append({'start': j, 'end': j + len(piece), 'style': 'blue'})
            cursor = j + len(piece)
        # dedupe
        seen = set(); sps2 = []
        for sp in sps:
            kk = (sp['start'], sp['end'])
            if kk in seen: continue
            seen.add(kk); sps2.append(sp)
        # sort and drop overlapping (keep first)
        sps2.sort(key=lambda x: x['start']); merged = []
        for sp in sps2:
            if merged and sp['start'] < merged[-1]['end']: continue
            merged.append(sp)
        pars.append(p('zh', 'change', ztext, spans=merged if merged else None))
    if after:
        ea, za = min(after, key=lambda t: t[1])
        pars.append(p('en','after', ED[ch]['paras'][ea])); pars.append(p('zh','after', ZD[ch]['paras'][za]))
    expl_parts = [body_of(GAPJ[x['id']]['ans'], ['增补']) for x in zt if CANDS[x['id']]['ch'] == ch and any(S[str(ch)]['ZS'][i][0] in zset for i in CANDS[x['id']]['run'])]
    expl = '中文译本有英文原文所无的内容（增补）。' + ' '.join(e for e in expl_parts if e)[:800]
    items.append({'id': 'blue-%d-%d' % (ch, zis[0]), 'kind': 'blue', 'chapter': CH_TITLE[ch],
                  'explanation': expl, 'paragraphs': pars})

# red
# group eis via candidates' eis
et_by_ch = defaultdict(set)
for x in et:
    et_by_ch[CANDS[x['id']]['ch']].update(CANDS[x['id']]['eis'])
for ch, eis_all in et_by_ch.items():
    eis = sorted(eis_all); runs = []; cur = []
    for q in eis:
        if cur and q == cur[-1] + 1: cur.append(q)
        else:
            if cur: runs.append(cur)
            cur = [q]
    if cur: runs.append(cur)
    for r in runs:
        rset = set(r)
        cs = [CANDS[x['id']] for x in et if CANDS[x['id']]['ch'] == ch and set(CANDS[x['id']]['eis']) & rset]
        cs.sort(key=lambda c: c['run'][0])
        ps = pairs_for(ch)
        before = [pq for pq in ps if pq[0] < min(r)]
        after = [pq for pq in ps if pq[0] > max(r)]
        pars = []
        if before:
            eb, zb = max(before, key=lambda t: t[0])
            pars.append(p('en','before', ED[ch]['paras'][eb])); pars.append(p('zh','before', ZD[ch]['paras'][zb]))
        for i in r:
            pars.append(p('en', 'change', ED[ch]['paras'][i], color='red'))
        bi = ' '.join(c['text'] for c in cs)
        pars.append(p('zh', 'change', bi, color='red'))
        if after:
            ea, za = min(after, key=lambda t: t[0])
            pars.append(p('en','after', ED[ch]['paras'][ea])); pars.append(p('zh','after', ZD[ch]['paras'][za]))
        expl_parts = [body_of(GAPJ[x['id']]['ans'], ['漏译']) for x in et if CANDS[x['id']]['ch'] == ch and set(CANDS[x['id']]['eis']) & rset]
        expl = '英文原文有、中文译本无（漏译；红字为 Qwen 补译）。' + ' '.join(e for e in expl_parts if e)[:800]
        pg0 = ED[ch]['pages'][min(r)] + 1; pg1 = ED[ch]['pages'][max(r)] + 1
        items.append({'id': 'red-%d-%d' % (ch, min(r)), 'kind': 'red', 'chapter': CH_TITLE[ch],
                      'explanation': expl + '（原书 PDF 第%d–%d页）' % (pg0, pg1), 'paragraphs': pars})

out = {'schema': 'gbt7714-2025-clip/items-v1',
       'book': {'title': '剑桥中国隋唐史（589—906年）',
                'refs': [
 'Twitchett D, ed. The Cambridge History of China, Volume 3: Sui and T\'ang China, 589–906, Part One[M]. Cambridge: Cambridge University Press, 1979. ISBN 0-521-21446-7.',
 '崔瑞德, 编. 剑桥中国隋唐史（589—906年）[M]. 中国社会科学院历史研究所西方汉学研究课题组, 译. 北京: 中国社会科学出版社, 1990. ISBN 7-5004-0561-8.']},
       'layout': {'heading_mode': 'each', 'block_rule': True, 'explanation_prefix': '说明：'},
       'items': items}

# DengXian 缺字修复（等长 1:1，不破坏 span 下标）：U+E41C→勣；↔→—
for it in items:
    if 'explanation' in it: it['explanation'] = it['explanation'].replace('\ue41c', '勣').replace('↔', '—')
    for pp in it['paragraphs']:
        pp['text'] = pp['text'].replace('\ue41c', '勣').replace('↔', '—')
(B / 'cam_v03_items.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
from collections import Counter
print('items', len(items), Counter(x['kind'] for x in items))
print('paras', sum(len(x['paragraphs']) for x in items))
# sanity: check spans/quote bounds and text non-empty
bad = 0
for it in items:
    for pp in it['paragraphs']:
        if not pp['text']: bad += 1
        for sp in pp.get('spans') or []:
            if not (0 <= sp.get('start',-1) < sp.get('end',0) <= len(pp['text'])): bad += 1
print('bad spans/empty', bad)
