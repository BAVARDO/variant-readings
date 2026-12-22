# -*- coding: utf-8 -*-
"""Vol15 gap 候选（增补/漏译）二轮确认：用英文原文（c['en']，不是 T）+ 中文原句。"""
import json, os, sys, time
from collections import Counter
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / '脚本'))
import qwen_worker as qw
B = HERE
C = json.loads((B / 'cam_v03_cands.json').read_text(encoding='utf-8'))
CD = {c['id']: c for c in C}
J0 = json.loads((B / 'cam_v03_cand_judg.json').read_text(encoding='utf-8'))
def cat(a):
    a = (a or '').strip().strip('*').strip()
    for k in ('有对应', '漏译', '增补'):
        if a.startswith(k): return k
    return '其他'
TARGET = [x for x in J0 if cat(x['ans']) != '有对应']
outp = B / 'cam_v03_gap_recheck.json'

def ts(): return datetime.now().strftime('%H:%M:%S')

P_ET = '''下面 A 是英文原书的原文（OCR，可能有个别错字），B 是中文译本相邻位置的原文。
第一轮判断：有一段英文在中文里没译出（漏译）。请复核：A 的这段意思，在 B 中是否真的没有？
可改写、打散、合并、意译都算有对应；脚注编号/页码不算漏译。
只回一行：「确认漏译」或「否：有对应」或「不确定：<短说明>」。

A: %s

B: %s'''

P_ZT = '''下面 A 是英文原书对应位置的原文（OCR，可能有个别错字），B 是中文译本的一段。
第一轮判断：这段中文是英文原文里没有的（增补）。请复核：B 是否确实在 A 中没有对应？
可改写、合并、意译、译注都算有对应；脚注编号/页码不算增补。
只回一行：「确认增补」或「否：有对应」或「不确定：<短说明>」。

A: %s

B: %s'''

def save(out):
    tmp = str(outp) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, outp)

def main():
    out = json.loads(outp.read_text(encoding='utf-8')) if outp.exists() else []
    done = {r['id'] for r in out}
    todo = [x for x in TARGET if x['id'] not in done]
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    if lim: todo = todo[:lim]
    print('[%s] gap recheck todo=%d / %d' % (ts(), len(todo), len(TARGET)), flush=True)
    for x in todo:
        c = CD[x['id']]
        kind = c['kind']
        if kind == 'et':
            p = P_ET % ((c.get('en') or '')[:1500], (c.get('zh') or '')[:1500])
        else:
            p = P_ZT % ((c.get('en') or '')[:1500], (c.get('zh') or '')[:1500])
        r = qw.ask_ex(p, max_tokens=180, label='cam_v03_gapre %s' % x['id'])
        ans = r['text'].strip() if r['ok'] else 'ERR'
        if 'Content Exists Risk' in ans:
            print('[%s] CONTENT_EXISTS_RISK -> STOP' % ts(), flush=True); sys.exit(9)
        out.append({'id': x['id'], 'ch': x['ch'], 'kind': kind, 'ans': ans})
        save(out)
        c0 = ans.split('：')[0].split(':')[0].strip().split('\n')[0][:12]
        print('[%s] %d/%d %s -> %s' % (ts(), len(out), len(TARGET), x['id'], c0), flush=True)
    print('[%s] DONE %d/%d' % (ts(), len(out), len(TARGET)), flush=True)

if __name__ == '__main__':
    main()
