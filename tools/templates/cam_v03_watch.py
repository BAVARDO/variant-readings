# -*- coding: utf-8 -*-
"""Vol1 流水线看门狗：某章机译齐全 → 句级对齐 → 候选 → Qwen 判（一个接一个）。"""
import json, subprocess, time, sys, traceback
from pathlib import Path

B = Path(__file__).resolve().parent

def load(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception:
        return default

def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def main():
    done = set()
    while True:
        E = load(B / 'cam_v03_en_chapters.json', [])
        T = load(B / 'cam_v03_en_zh.json', {}) or {}
        newdone = []
        for ci, c in enumerate(E):
            ch = c['ch']
            if ch in done: continue
            if all(f'{ch}|{i}' in T for i in range(len(c['paras']))):
                S = load(B / 'cam_v03_sent_align.json', {}) or {}
                if str(ch) not in S:
                    rc = subprocess.run([sys.executable, str(B / 'cam_v03_sent_align.py'), str(ch)], cwd=str(B)).returncode
                    if rc != 0:
                        log('sent_align fail ch', ch, rc); continue
                newdone.append(ch); done.add(ch); log('chapter T complete -> aligned', ch)
        if newdone:
            subprocess.run([sys.executable, str(B / 'cam_v03_cand_build.py')], cwd=str(B))
            log('cand_build done; Qwen cand judgement PAUSED per lead (05:20 -> v14_15 first)')
        if len(done) >= len(E):
            log('ALL DONE 17 chapters')
            break
        time.sleep(20)

if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
