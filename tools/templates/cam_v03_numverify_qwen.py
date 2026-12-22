# -*- coding: utf-8 -*-
"""Vol15 数字不一致 50 条 → 对英文原页复核（第二轮 Qwen）。输出 cam_v03_numverify.json"""
import json, os, sys, time, re
from collections import Counter
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / '脚本'))
import qwen_worker as qw

B = HERE
E = json.loads((B / 'cam_v03_en_chapters.json').read_text(encoding='utf-8'))
ED = {c['ch']: c for c in E}
C = json.loads((B / 'cam_v03_numcands_sent.json').read_text(encoding='utf-8'))
CD = {(c['ch'], c['ti'], c['zj']): c for c in C}
J0 = json.loads((B / 'cam_v03_num_judg_sent.json').read_text(encoding='utf-8'))
CUR = [x for x in J0 if '不一致' in (x.get('ans') or '')[:30]]
outp = B / 'cam_v03_numverify.json'

def ts(): return datetime.now().strftime('%H:%M:%S')

P = '''下面 A 是英文原书句子（PDF OCR，可能有错字），B 是中文译本对应句（原书 PDF 第 %d 页附近）。
第一轮判断说「数字不一致」。请复核：
- 只有英文与中文的数字实质不同（漏了、改了、数量级错）才回「确认」。
- 以下不算实质不一致：单位换算、中文数字写法、世纪年代换算（20世纪70年代↔1970s）、脚注编号、页码、引书卷次。
- 若英文数字疑似 OCR 错字（3↔5、0↔O、字间多空格、断行），请剔除并说明。
只回一行：「确认」或「剔除：<原因>」或「不确定」。

A: %s

B: %s'''

def en_hits(en, diff):
    sents = re.split(r'(?<=[.!?])\s+', en)
    hits = []
    for s in sents:
        plain = s.replace(',', '').replace(' ', '')
        if any(str(int(v)) in plain for v in diff): hits.append(s)
    if hits: return ' '.join(hits)[:1200]
    return en[:1200]

def save(out):
    tmp = str(outp) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, outp)

def main():
    out = json.loads(outp.read_text(encoding='utf-8')) if outp.exists() else []
    done = {(r['ch'], r['ti'], r['zj']) for r in out}
    todo = [x for x in CUR if (x['ch'], x['ti'], x['zj']) not in done]
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    if lim: todo = todo[:lim]
    print('[%s] verify todo=%d (of %d)' % (ts(), len(todo), len(CUR)), flush=True)
    for x in todo:
        c = CD[(x['ch'], x['ti'], x['zj'])]
        pg = ED[c['ch']]['pages'][c['ei']] + 1
        p = P % (pg, en_hits(c['en'], set(c['diff'])), c['z'][:700])
        r = qw.ask_ex(p, max_tokens=160, label='cam_v03_numverify %d-%d' % (x['ch'], x['ti']))
        ans = r['text'].strip() if r['ok'] else 'ERR'
        if 'Content Exists Risk' in ans:
            print('[%s] CONTENT_EXISTS_RISK -> STOP' % ts(), flush=True); sys.exit(9)
        out.append({'ch': x['ch'], 'ti': x['ti'], 'zj': x['zj'], 'page': pg, 'ans': ans})
        save(out)
        cat0 = ans.split('：')[0].split(':')[0].strip()[:12]
        print('[%s] %d/%d ch%d ti%d p%d -> %s' % (ts(), len(out), len(CUR), x['ch'], x['ti'], pg, cat0), flush=True)
    print('[%s] DONE %d/%d' % (ts(), len(out), len(CUR)), flush=True)

if __name__ == '__main__':
    main()
