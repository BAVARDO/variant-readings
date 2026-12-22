# -*- coding: utf-8 -*-
"""Vol3 Part 1 英文（bbox-layout）→ 10 章 JSON。字体高度阈值 9.4 + 缩进切段，段跨页合并。"""
import json, re
import xml.etree.ElementTree as ET
from pathlib import Path

B = Path(__file__).resolve().parent
NS = '{http://www.w3.org/1999/xhtml}'
ROOT = ET.parse(str(B / '英文' / 'v03p1_bbox.html')).getroot()
PAGES = ROOT.findall('.//' + NS + 'page')

TITLES = {
 1: 'INTRODUCTION',
 2: 'THE SUI DYNASTY (581-617)',
 3: "THE FOUNDING OF THE T'ANG DYNASTY: KAO-TSU (REIGN 618-26)",
 4: "T'AI-TSUNG (REIGN 626-49) THE CONSOLIDATOR",
 5: 'KAO-TSUNG (REIGN 649-83) AND THE EMPRESS WU: THE INHERITOR AND THE USURPER',
 6: 'THE REIGNS OF THE EMPRESS WU, CHUNG-TSUNG AND JUI-TSUNG (684-712)',
 7: 'HSUAN-TSUNG (REIGN 712-56)',
 8: "COURT AND PROVINCE IN MID- AND LATE T'ANG",
 9: "COURT POLITICS IN LATE T'ANG TIMES",
 10: "THE END OF THE T'ANG",
}

def norm(s): return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()

def term(s):
    t = re.sub(r'[\d\s\)\]]+$', '', s.strip())
    return bool(re.search(r'[.!?]["”\')\]]*$', t))

def build_chunks():
    chunks = []
    for pi, pg in enumerate(PAGES):
        lines = []
        for b in pg.findall('.//' + NS + 'block'):
            ws = b.findall('.//' + NS + 'word')
            wh = [float(w.get('yMax')) - float(w.get('yMin')) for w in ws]
            txt = ' '.join((w.text or '') for w in ws).strip()
            if not txt or 'Cambridge Histories Online' in txt: continue
            if max(wh) < 9.4 and not re.match(r'^CHAPTER\s+\d+\s*$', txt.strip()): continue
            for ln in b.findall('.//' + NS + 'line'):
                lw = ln.findall('.//' + NS + 'word')
                lt = ' '.join((w.text or '') for w in lw).strip()
                if lt: lines.append((float(ln.get('xMin')), lt))
        if not lines: continue
        minx = min(x for x, _ in lines); cur = None
        for x, lt in lines:
            if x > minx + 5 or cur is None:
                if cur is not None: chunks.append({'page': pi, 'text': cur})
                cur = lt
            else: cur = cur + ' ' + lt
        if cur is not None: chunks.append({'page': pi, 'text': cur})
    return chunks

def main():
    chunks = build_chunks()
    marks = []
    for i, c in enumerate(chunks):
        m = re.match(r'^CHAPTER\s+(\d+)\s*$', c['text'].strip())
        if m: marks.append((i, int(m.group(1)), c['page']))
    print('chunks', len(chunks), 'marks', [(m[1], m[2]) for m in marks])
    out = []
    for k, (mi, ch, pg) in enumerate(marks):
        end = marks[k+1][0] if k+1 < len(marks) else len(chunks)
        seg = [c['text'].strip() for c in chunks[mi+1:end]]
        segpg = [c['page'] for c in chunks[mi+1:end]]
        seg = [s for s in seg if not re.match(r'^\s*PART\s+[IVXL]+\b', s)]
        # strip chapter title (word-count based)
        wt = norm(TITLES[ch]).split(); need = len(wt); got = 0; ok = True
        for j, s in enumerate(seg):
            ws = norm(s).split()
            if got + len(ws) < need:
                got += len(ws); seg[j] = ''; continue
            take = need - got
            mm = list(re.finditer(r'[A-Za-z0-9]+', s))
            if take <= 0 or len(mm) < take: ok = False; break
            pos = mm[take-1].end()
            seg[j] = s[pos:].lstrip(' .,:;-—')
            got = need; break
        if got != need: print('  !! title strip failed ch', ch, 'got', got, need, seg[:3])
        merged = []; mph = []
        for si, s in enumerate(seg):
            if not s: continue
            if merged and not term(merged[-1]): merged[-1] += ' ' + s
            else: merged.append(s); mph.append(segpg[si])
        print('ch%-2d page %3d paras %4d chars %7d (raw %3d) nonterm %d' % (ch, pg, len(merged), sum(len(x) for x in merged), end-mi-1, sum(1 for x in merged if not term(x))))
        out.append({'ch': ch, 'key': 'ch%d' % ch, 'title': TITLES[ch], 'paras': merged, 'pages': mph})
    (B / 'cam_v03_en_chapters.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    print('total paras', sum(len(x['paras']) for x in out))
    for c in out[:1]:
        for i,p in enumerate(c['paras'][:2]): print('SAMPLE', c['ch'], i, repr(p[:120]))

if __name__ == '__main__':
    main()
