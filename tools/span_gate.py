#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""span_gate.py — 重出前的强制 gate：说明句数 == en 红 span 数 == zh 红 span 数

用法:
    python3 tools/span_gate.py <items.json> [...]
    python3 tools/span_gate.py <dir>/*.json

对每个 `kind == red` 的条目：
    说明里的「共 N 句 / 有 N 句未译」== 该条 en 段 span 数 == zh 段 span 数

- 任一条不过 → exit code 1（不许重出）。
- 说明里没有句数 → 记 `no-count`（也 fail，得先改说明）。
- number / blue 只做存在性提醒，不在这条 gate 里。
"""
import json
import re
import sys
from pathlib import Path

_COUNT_RE = re.compile(r'共\s*(\d+)\s*句|有\s*(\d+)\s*句未译')


def count_from_expl(expl):
    m = _COUNT_RE.search(expl or '')
    if not m:
        return None
    return int(m.group(1) or m.group(2))


def _span_count(it, lang):
    return sum(
        1
        for p in it.get('paragraphs', [])
        if p.get('lang') == lang
        for _ in (p.get('spans') or [])
    )


def check_items(path):
    """返回 (n_red, failures, warnings)。failures: dict 列表。"""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    items = data.get('items', []) if isinstance(data, dict) else data
    pref = Path(path).name.replace('_items.json', '')
    failures, warnings, nred = [], [], 0
    for it in items:
        if it.get('kind') != 'red':
            continue
        nred += 1
        n = count_from_expl(it.get('explanation', ''))
        en = _span_count(it, 'en')
        zh = _span_count(it, 'zh')
        if n is None:
            failures.append((pref, it.get('id'), 'no-count', en, zh))
        elif en != n or zh != n:
            failures.append((pref, it.get('id'), n, en, zh))
    return nred, failures, warnings


def main(argv):
    paths = [Path(x) for x in argv[1:]]
    if not paths:
        print(__doc__)
        return 2
    total = fails = 0
    allf = []
    for p in paths:
        n, f, w = check_items(p)
        total += n
        fails += len(f)
        allf += f
        if f:
            print('%s: %d/%d red fail' % (p.name, len(f), n))
    print('span_gate: red=%d pass=%d fail=%d' % (total, total - fails, fails))
    for x in allf[:40]:
        print('  FAIL', *x)
    if fails:
        print('→ gate FAIL: fix en/zh spans (v4_en_span) and re-run before 重出')
        return 1
    print('→ gate PASS')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
