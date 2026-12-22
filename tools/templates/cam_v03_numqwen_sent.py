# -*- coding: utf-8 -*-
# 剑桥中国秦汉史 Vol1：句级数字候选（过滤后）→ Qwen 判（英文原句 + 中文句）
import json, os, sys, time, re
from collections import Counter
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / '脚本'))
import qwen_worker as qw

B = HERE
C = json.loads((B / 'cam_v03_numcands_sent.json').read_text(encoding='utf-8'))
outp = B / 'cam_v03_num_judg_sent.json'

def ts(): return datetime.now().strftime('%H:%M:%S')

P = '''下面 A 是英文原文对应的一句（OCR 得来，可能有错字），B 是中文译本的对应一句。
请判断：两处数字是否实质不一致（漏了数字、改了数字、数量级错）？
单位换算（英尺↔米）、中文数字写法（五年↔5年）、世纪年代换算（20世纪70年代↔1970s）、脚注编号/页码/引书卷数不算不一致。
只回一行：「一致」或「不一致：<一句话说明>」。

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
    valid = {c['ch']*10**9 + c['ti']*10**6 + c['zj'] for c in C}
    out = [r for r in out if (r['ch']*10**9 + r['ti']*10**6 + r['zj']) in valid and r.get('ans') != 'ERR']
    done = {(r['ch'], r['ti'], r['zj']) for r in out}
    todo = [c for c in C if (c['ch'], c['ti'], c['zj']) not in done]
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    if lim: todo = todo[:lim]
    print('[%s] sent numcands=%d existing=%d todo=%d' % (ts(), len(C), len(out), len(todo)), flush=True)
    t0 = time.time()
    for c in todo:
        if not qw.health():
            print('[%s] health DOWN → wait' % ts(), flush=True)
            qw.wait_until_health(max_wait=1800, interval=15)
        a = en_hits(c['en'], set(c['diff']))
        p = P % (a[:1200], c['z'][:700])
        r = qw.ask_ex(p, max_tokens=160, label='cam_v03_numsent %d-%d-%d' % (c['ch'], c['ti'], c['zj']))
        ans = r['text'].strip() if r['ok'] else 'ERR'
        out.append({'ch': c['ch'], 'ti': c['ti'], 'zj': c['zj'], 'ei': c['ei'], 'zi': c['zi'], 'ans': ans})
        save(out)
        if ans.startswith('不一致'):
            print('[%s] %d/%d ch%d ti%d -> %s' % (ts(), len(out), len(C), c['ch'], c['ti'], ans.replace('\n', ' ')[:160]), flush=True)
    print('[%s] DONE %d/%d dist=%s %.0fs' % (ts(), len(out), len(C), Counter((x.get('ans') or '')[:2] for x in out), time.time()-t0), flush=True)

if __name__ == '__main__':
    main()
