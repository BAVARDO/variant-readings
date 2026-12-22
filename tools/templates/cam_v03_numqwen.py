# -*- coding: utf-8 -*-
# 债 5000年债务史：段级数字候选 → Qwen 判定
import json, os, sys, time
from collections import Counter
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / '脚本'))
import qwen_worker as qw

B = HERE
C = json.loads((B / 'cam_v03_numcands_filt.json').read_text(encoding='utf-8'))
outp = B / 'cam_v03_num_judg.json'

def ts(): return datetime.now().strftime('%H:%M:%S')

P = '''下面 A 是英文原段落的机器直译，B 是中文译本的对应段落。
请判断：两段里的数字是否实质不一致（漏了数字、改了数字、数量级错）。单位换算（英尺↔米、英寸↔厘米）、中文数字写法（五年↔5年）、脚注编号、意译（两倍↔三倍、十几万↔10万）不算不一致。
只回一行：「一致」或「不一致：<一句话说明>」。

A: %s

B: %s'''

def save(out):
    tmp = str(outp) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, outp)

def main():
    out = json.loads(outp.read_text(encoding='utf-8')) if outp.exists() else []
    valid = {(c['ch'], c['ei']) for c in C}
    out = [r for r in out if (r['ch'], r['ei']) in valid]
    done = {(r['ch'], r['ei']) for r in out}
    todo = [c for c in C if (c['ch'], c['ei']) not in done]
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    if lim: todo = todo[:lim]
    print('[%s] numcands=%d todo=%d' % (ts(), len(C), len(todo)), flush=True)
    t0 = time.time()
    for c in todo:
        if not qw.health():
            print('[%s] health DOWN → wait' % ts(), flush=True)
            qw.wait_until_health(max_wait=1800, interval=15)
        p = P % (c['t'][:1500], c['z'][:900])
        r = qw.ask_ex(p, max_tokens=160, label='cam_v03_num %d-%d' % (c['ch'], c['ei']))
        a = r['text'].strip() if r['ok'] else 'ERR'
        out.append({'ch': c['ch'], 'ei': c['ei'], 'ans': a})
        save(out)
        if a.startswith('不一致'):
            print('[%s] %d/%d ch%d ei%d -> %s' % (ts(), len(out), len(C), c['ch'], c['ei'], a.replace('\n',' ')[:150]), flush=True)
    print('[%s] DONE %d dist=%s %.0fs' % (ts(), len(out), Counter(x['ans'][:2] for x in out), time.time()-t0), flush=True)

if __name__ == '__main__':
    main()
