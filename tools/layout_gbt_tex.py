#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""layout_gbt_tex.py — GBT 7714-2025 剪贴本 LaTeX 排版器（items JSON → .tex → xelatex → PDF）。

与 layout_gbt.py（docx→LibreOffice）共用 **同一份 items JSON schema**（契约_layout.md，
`gbt7714-2025-clip/items-v1`）与同一套校验函数（直接 import layout_gbt）。
用途：用户 2026-12-18 18:50 决定「Word 不要了，以后只交 PDF；已出 PDF 用 LaTeX 重做」。

用法：
    python3 layout_gbt_tex.py ITEMS.json --outdir OUTDIR --name NAME
    python3 layout_gbt_tex.py ITEMS.json --outdir test_layout_tex --name gh26_tex --report gh26_tex_report.json
    python3 layout_gbt_tex.py ITEMS.json --tex-out a.tex --pdf-out a.pdf

环境：/Library/TeX/texbin/xelatex（TeX Live 2026 basic + ctex/xeCJK/fontspec/xcolor/xeCJKfntef/
accsupp；soul 装了但 CJK 不能用 → 用 xeCJKfntef 的 \CJKunderline 加厚黄线当荧光笔，见 §高亮）；
等线字体 DengXian（~/Library/Fonts/Deng.ttf，无 bold → AutoFakeBold=2.0）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True  # 不要把 __pycache__ 写进 脚本/（只读别人的目录）
import layout_gbt as LG  # noqa: E402  共用 schema 校验 / span / footnote 解析

SCHEMA_ID = LG.SCHEMA_ID

# --------------------------------------------------------------------------- #
# 版式常量（从 docx→LibreOffice 成品实测：11pt 行距 16.65pt，10.5pt→15.95pt，9.5pt→14.40pt）
# --------------------------------------------------------------------------- #
FS_TITLE = "18bp"
BS_TITLE = "21.7bp"
TITLE_GAP = 16.94          # 书名后空一行（≈11pt Normal 行高 16.65pt）——实测调
REFS_FS, REFS_BS = "9.5bp", "14.4bp"
REFS_AFTER = 2.0
RULE_BEFORE = 14.7          # 块间黑线前留白（→ 实测 ~14pt）；与下留白对称
RULE_AFTER = 14.0           # 黑线后留白 ~14pt（用户 18:50：黑线居中，别贴标题）
REFS_RULE_BEFORE = 12.0     # 著录后的文首黑线：另有 REFS_AFTER 2pt → 上留白也 ~14pt
RULE_HEIGHT = "1.5pt"
HEAD_FS, HEAD_BS = "14bp", "17.5bp"
HEAD_AFTER = 5.39
EXPL_FS, EXPL_BS = "9.5bp", "14.4bp"
EXPL_AFTER = 4.0
EN_FS, EN_BS = "11bp", "16.65bp"
ZH_FS, ZH_BS = "10.5bp", "15.95bp"
TOPSKIP = "19.63"          # 首行基线距页顶文字区：LO 实测 title baseline 90.50 - top margin 70.87
MARGIN_TOP = "2.5cm"
MARGIN_BOTTOM = "2.5cm"
MARGIN_LEFT = "2.8cm"
MARGIN_RIGHT = "2.8cm"

_PREAMBLE = r"""\documentclass[11pt,fontset=none]{ctexart}
\usepackage[a4paper,top=@@MTOP@@,bottom=@@MBOT@@,left=@@MLEFT@@,right=@@MRIGHT@@,nohead,footskip=13mm]{geometry}
\usepackage{fancyhdr}
\usepackage{fontspec}
\usepackage{xcolor}
\usepackage{xeCJKfntef}
\usepackage{needspace}  % 标题/块首前检查本页剩余高度，避免章标题孤行在页底
\definecolor{gbtgrey}{HTML}{333333}
\definecolor{gbtred}{HTML}{FF0000}
\definecolor{gbtblue}{HTML}{0000FF}
\definecolor{gbtyellow}{HTML}{FFFF00}
\setmainfont{@@FONT@@}[Ligatures=TeXOff,AutoFakeBold=2.0]
\setCJKmainfont{@@FONT@@}[AutoFakeBold=2.0]
\IfFontExistsTF{Helvetica}{\newfontfamily\gbthyph{Helvetica}}{\IfFontExistsTF{Arial}{\newfontfamily\gbthyph{Arial}}{\newfontfamily\gbthyph{Latin Modern Roman}}}
% 数字改动高亮：不使用 soul（与 xeCJK 冲突：Reconstruction failed），改用 xeCJKfntef 的
% \CJKunderline 机制：把下划线加粗到 1.05em、上移到 baseline 之上 → 黄色荧光笔色带（文字仍在上面，黑字）。
\newcommand{\gbtHL}[1]{\CJKunderline[format={\color{gbtyellow}},thickness=1.05em,depth=-0.92em,sep=0.05em]{#1}}
\linespread{1}\selectfont  % ctexart 默认 1.3 倍行距；我们的 \fontsize{}{} 已直接给 exact baselineskip
\setlength{\parindent}{0pt}
\setlength{\parskip}{0pt}
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}
\fancyfoot[C]{\fontsize{7.5pt}{9pt}\selectfont\color{gbtgrey}研究性引用，版权归原作者/出版社}
\xeCJKsetup{CJKspace=true}  % 保留中文之间的显式空格（如章标题「第二十六章 欧洲…」）；Word/LO 也保留
\hyphenpenalty=10000
\exhyphenpenalty=10000
\widowpenalty=10000
\clubpenalty=10000
\tolerance=3000
\emergencystretch=3em
% 保留 xeCJK 默认 CJK 类 + CJKecglue（中西文间自动间距，观感同 LO）。
% 英文撇号 don’t 可能被 xeCJK 当 CJK 标点、在 ’ 后断行 → 生成时用 \mbox 包住含撇号的英文单词。
% dashes/quotes 不做 Default 声明（否则 CJK 邻接时会多出 0.25em 间隙，LO 没有）。
\renewcommand{\footnotesize}{\fontsize{9pt}{11pt}\selectfont}
\setlength{\topskip}{@@TOPSKIP@@pt}
\begin{document}
\thispagestyle{fancy}
"""

_COLOR_NAME = {"grey": "gbtgrey", "black": "black", "red": "gbtred", "blue": "gbtblue"}

# LaTeX 特殊字符；另外把 ASCII '-' 与 U+2011(‑) 输出到 Helvetica/Arial 的 hyphen 字形
# （DengXian 的 '-' 会被 XeTeX 反查成 U+2010，而 docx→LO 的 pdftotext 是 U+002D → 逐字比对会差）。
_TEX_SPECIAL = {
    "\\": r"\textbackslash{}",
    "{": r"\{", "}": r"\}",
    "$": r"\$", "&": r"\&", "#": r"\#", "%": r"\%", "_": r"\_",
    "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
    "<": r"\textless{}", ">": r"\textgreater{}", "|": r"\textbar{}",
    "-": r"{\gbthyph -}", "\u2011": r"{\gbthyph -}",
    "\u00a0": "~",
}


def tex_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch in _TEX_SPECIAL:
            out.append(_TEX_SPECIAL[ch])
        elif ch in "\n\r\t":
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


_APOS_WORD = re.compile(r"[A-Za-z]+(?:[\u2019'][A-Za-z]+)+")


def _protect_apostrophes(e: str) -> str:
    """xeCJK 把 U+2019 当 CJK 标点 → 英文 don’t 可在 ’ 后断行（don’ / t）。
    把含撇号的英文单词包 \\mbox，禁止在 ’ 后断行（对中文引号无影响：只有字母夹撇号才匹配）。"""
    return _APOS_WORD.sub(lambda m: r"\mbox{" + m.group(0) + "}", e)


def _fontsize(fs, bs):
    return r"\fontsize{%s}{%s}\selectfont" % (fs, bs)


def _preamble(font="DengXian"):
    rep = {
        "@@MTOP@@": MARGIN_TOP, "@@MBOT@@": MARGIN_BOTTOM,
        "@@MLEFT@@": MARGIN_LEFT, "@@MRIGHT@@": MARGIN_RIGHT,
        "@@FONT@@": font, "@@TOPSKIP@@": TOPSKIP,
    }
    s = _PREAMBLE
    for k, v in rep.items():
        s = s.replace(k, v)
    return s


def _rule_tex(before=None, after=None):
    b = RULE_BEFORE if before is None else before
    a = RULE_AFTER if after is None else after
    return "\\par\\vspace{%.2fpt}\n\\hrule height %s\n\\nopagebreak[4]\\vspace{%.2fpt}\n" % (b, RULE_HEIGHT, a)


def _render_segment(seg, style, base_hl):
    """one text chunk (already split by span/footnote boundaries) -> LaTeX."""
    e = _protect_apostrophes(tex_escape(seg))
    if style is None:
        if base_hl:
            return r"{\color{black}\gbtHL{%s}}" % e
        return e
    if style == "red":
        return r"\textcolor{gbtred}{%s}" % e
    if style == "blue":
        return r"\textcolor{gbtblue}{%s}" % e
    if style == "grey":
        return r"\textcolor{gbtgrey}{%s}" % e
    if style == "black":
        return r"\textcolor{black}{%s}" % e
    if style == "highlight":
        return r"{\color{black}\gbtHL{%s}}" % e
    raise LG.LayoutError("unknown span style %r" % (style,))


def _footnote_tex(txt):
    # 黑字、真脚注、上标：\footnote 的 mark 是 superscript；包 {\color{black}...} 避免继承正文灰/红
    return r"{\color{black}\footnote{\textcolor{black}{%s}}}" % tex_escape(txt)


def _render_paragraph(spec, where, diag: LG._Diag, stats):
    """Return (tex_string, role, info dict for warnings)."""
    text = spec.get("text")
    if not isinstance(text, str):
        raise LG.LayoutError(f"{where}: text 必须是字符串")
    lang = spec.get("lang")
    if lang not in ("en", "zh"):
        raise LG.LayoutError(f"{where}: lang 必须是 'en' 或 'zh'（拿到 {lang!r}）")
    fs, bs = (EN_FS, EN_BS) if lang == "en" else (ZH_FS, ZH_BS)
    role = spec.get("role", "other")
    if role is None:
        role = "other"
    if not isinstance(role, str):
        raise LG.LayoutError(f"{where}: role 必须是字符串")
    role = LG._ROLE_ALIASES.get(role, role)
    if role not in LG._ALLOWED_ROLES:
        raise LG.LayoutError(f"{where}: 未知 role={spec.get('role')!r}（before/change/after/caption/other）")

    color = spec.get("color", "grey")
    if color is None:
        color = "grey"
    if color not in _COLOR_NAME:
        raise LG.LayoutError(f"{where}: color 必须是 grey/black/red/blue（拿到 {color!r}）")
    hl = spec.get("highlight", False)
    if not isinstance(hl, bool):
        raise LG.LayoutError(f"{where}: highlight 必须是 bool")
    if hl and "color" not in spec:
        color = "black"
    bold = spec.get("bold", False)
    if not isinstance(bold, bool):
        raise LG.LayoutError(f"{where}: bold 必须是 bool（可选扩展，给三本书补篇的红字小标题用）")
    space_before = spec.get("space_before", 0)
    if isinstance(space_before, bool) or not isinstance(space_before, (int, float)) or space_before < 0:
        raise LG.LayoutError(f"{where}: space_before 必须是非负数（pt，可选扩展）")

    spans = LG._resolve_spans(text, spec.get("spans"), where, diag)
    fns = LG._resolve_footnotes(text, spec.get("footnotes"), where)

    bounds = {0, len(text)}
    for a, b, _s in spans:
        bounds.add(a)
        bounds.add(b)
    for at, _t in fns:
        bounds.add(at)
    bsorted = sorted(bounds)

    fn_at = {}
    for at, t in fns:
        fn_at.setdefault(at, []).append(t)

    def style_at(i):
        for a, b, s in spans:
            if a <= i < b:
                return s
        return None

    parts = [r"\noindent", r"{", _fontsize(fs, bs), r"\fontdimen4\font=0pt"]
    if bold:
        parts.append(r"\bfseries")
    parts.append(r"\color{%s}" % _COLOR_NAME[color])
    nfn = 0
    for k, a in enumerate(bsorted):
        for t in fn_at.get(a, []):
            parts.append(_footnote_tex(t))
            nfn += 1
        if k + 1 < len(bsorted):
            b = bsorted[k + 1]
            if b <= a:
                continue
            st = style_at(a)
            if st is not None:
                stats["spans"][st] = stats["spans"].get(st, 0) + 1
            parts.append(_render_segment(text[a:b], st, hl))
    parts.append(r"\par}")
    tex_para = "".join(parts)
    if space_before:
        tex_para = "\\vspace{%.2fpt}\n" % space_before + tex_para
    return tex_para, role, nfn


def _explanation_text(expl, prefix):
    s = expl.strip()
    if prefix:
        if not (s.startswith(prefix.rstrip("：:")) or s.startswith(prefix)):
            s = prefix + s
    return s


def _check_book_tex(data, front_matter="standard"):
    """同 LG._check_schema_and_book；但 front_matter=none（三本书补篇）允许 book.refs=[]。"""
    if not isinstance(data, dict):
        raise LG.LayoutError("items JSON 顶层必须是 object：{schema, book, items}")
    sch = data.get("schema")
    if sch is not None and not (isinstance(sch, str) and sch.startswith("gbt7714-2025-clip")):
        raise LG.LayoutError(f"schema={sch!r} 不是 gbt7714-2025-clip/*")
    book = data.get("book")
    if not isinstance(book, dict):
        raise LG.LayoutError('缺 book 对象：{"title": 书名, "refs": [...]}')
    title = book.get("title")
    if not isinstance(title, str) or not title.strip():
        raise LG.LayoutError("book.title 必须是非空字符串")
    refs = book.get("refs")
    if front_matter == "none":
        if refs is None:
            refs = []
        if not isinstance(refs, list):
            raise LG.LayoutError("book.refs 必须是 list")
    else:
        if not isinstance(refs, list) or not refs:
            raise LG.LayoutError("book.refs 必须是非空 list（[1] 原文版 / [2] 中译本，末尾带 ISBN）")
    items = data.get("items")
    if not isinstance(items, list) or not items:
        raise LG.LayoutError("items 必须是非空 list")
    return title.strip(), refs, items


def build_tex(data, *, heading_mode=None, strict=False, lenient=False, font="DengXian"):
    """items dict -> (tex_source, report_partial). Does not compile."""
    t0 = time.time()
    raw_layout = data.get("layout") if isinstance(data, dict) else None
    if raw_layout is None:
        raw_layout = {}
    if not isinstance(raw_layout, dict):
        raise LG.LayoutError("layout 必须是 object")
    front_matter = raw_layout.get("front_matter", "standard")
    if front_matter not in ("standard", "none"):
        raise LG.LayoutError("layout.front_matter 必须是 'standard' 或 'none'")
    title, refs, items = _check_book_tex(data, front_matter)
    opts = LG._get_layout_opts(data, heading_mode_override=heading_mode)
    diag = LG._Diag(lenient=lenient, strict=strict)

    if front_matter == "standard":
        # v3（2026-12-19）：著录「有几家版本证据就写几条」（一般 2 条；《全球通史》3 条）→ 不按 2 条硬校验
        if len(refs) < 1:
            diag.warn("book.refs 为 0 条（至少应有原文版 + 中译本著录）")
        for i, r in enumerate(refs, 1):
            txt = r.get("text", "") if isinstance(r, dict) else str(r)
            isbn = r.get("isbn") if isinstance(r, dict) else None
            if ("ISBN" not in txt) and not isbn:
                diag.warn("book.refs[%d] 没有 ISBN（著录末尾应接 ISBN）" % (i - 1))

    out = [_preamble(font)]

    # ---- 书名 18pt bold black → 空一行 ----
    out.append(
        "\\noindent{" + _fontsize(FS_TITLE, BS_TITLE) + r"\bfseries\color{black} "
        + tex_escape(title) + "\\par}"
    )
    out.append("\\vspace{%.2fpt}" % TITLE_GAP)

    # ---- [1][2] 著录 9.5pt grey，悬挂 0.8cm，after 2pt（front_matter=none 时跳过）----
    if front_matter == "standard":
        for i, ref in enumerate(refs, 1):
            label, text = LG._ref_text(ref, i)  # validates + ISBN append + U+2011 in ISBN
            out.append(
                "\\noindent{" + _fontsize(REFS_FS, REFS_BS) + r"\color{gbtgrey}"
                r"\hangindent=0.8cm\hangafter=1 "
                + tex_escape(label) + tex_escape(text) + "\\par}"
            )
            out.append("\\vspace{%.2fpt}" % REFS_AFTER)

        # ---- 文首黑线（在著录与章标题之间居中：上 ~14pt / 下 ~14pt）----
        out.append(_rule_tex(before=REFS_RULE_BEFORE))

    # ---- items ----
    stats = {"footnotes": 0, "spans": {}}
    kinds = {}
    n_paras = 0
    last_heading = None

    for i, it in enumerate(items):
        where = "items[%d]" % i
        if not isinstance(it, dict):
            raise LG.LayoutError(f"{where}: 必须是 object")
        iid = it.get("id")
        if iid is not None:
            where += f"(id={iid})"

        kind = it.get("kind")
        if kind is None:
            kind = "mixed"
        if kind not in LG._ALLOWED_KINDS:
            raise LG.LayoutError(f"{where}: kind={kind!r} 不在 {LG._ALLOWED_KINDS}")
        kinds[kind] = kinds.get(kind, 0) + 1

        # chapter
        ch_raw = it.get("chapter")
        if ch_raw is None:
            ch = None
        elif isinstance(ch_raw, str):
            ch = ch_raw.strip() or None
        elif isinstance(ch_raw, dict):
            ch = ch_raw.get("title") or ch_raw.get("text")
            ch = ch.strip() if isinstance(ch, str) else None
            if ch is None:
                raise LG.LayoutError(f"{where}: chapter 对象需要 title 字符串")
        else:
            raise LG.LayoutError(f"{where}: chapter 必须是字符串或 {{title}}")
        if ch is None and front_matter != "none":
            diag.warn(f"{where}: 缺 chapter（不打印章标题）")

        # explanation
        expl = it.get("explanation")
        if expl is not None and not isinstance(expl, str):
            raise LG.LayoutError(f"{where}: explanation 必须是字符串")
        if expl is not None and not expl.strip():
            expl = None

        paras = it.get("paragraphs")
        if not isinstance(paras, list) or not paras:
            raise LG.LayoutError(f"{where}: paragraphs 必须是非空 list")

        emit_heading = False
        if ch:
            if opts["heading_mode"] == "each":
                emit_heading = True
            else:
                emit_heading = (ch != last_heading)
        if emit_heading:
            out.append(
                "\\noindent{" + _fontsize(HEAD_FS, HEAD_BS) + r"\bfseries\color{black} "
                + tex_escape(ch) + "\\par}"
            )
            out.append("\\vspace{%.2fpt}" % HEAD_AFTER)
            out.append("\\nopagebreak[4]\n")
            last_heading = ch

        if expl is not None:
            out.append(
                "\\noindent{" + _fontsize(EXPL_FS, EXPL_BS) + r"\color{gbtgrey} "
                + tex_escape(_explanation_text(expl, opts["explanation_prefix"])) + "\\par}"
            )
            out.append("\\vspace{%.2fpt}" % EXPL_AFTER)
        elif kind == "number":
            # v3（2026-12-19）：数字改动必须带「说明：…」短行
            diag.warn(f"{where}: kind=number 缺 explanation（v3 规范：数字改动必加说明行）")

        role_counts = {"before": 0, "after": 0, "change": 0, "caption": 0, "other": 0}
        has = {"red": False, "blue": False, "highlight": False}
        item_langs = set()
        for j, ps in enumerate(paras):
            w = f"{where}.paragraphs[{j}]"
            if not isinstance(ps, dict):
                raise LG.LayoutError(f"{w}: 必须是 object")
            tex, role, nfn = _render_paragraph(ps, w, diag, stats)
            out.append(tex)
            role_counts[role] += 1
            item_langs.add(ps["lang"])
            n_paras += 1
            stats["footnotes"] += nfn
            if ps.get("color") == "red":
                has["red"] = True
            if ps.get("color") == "blue":
                has["blue"] = True
            if ps.get("highlight"):
                has["highlight"] = True
            for sp in ps.get("spans") or []:
                if not isinstance(sp, dict):
                    continue
                st = str(sp.get("style", "")).strip().lower()
                st = LG._STYLE_ALIASES.get(st, st)
                if st == "red":
                    has["red"] = True
                elif st == "blue":
                    has["blue"] = True
                elif st == "highlight":
                    has["highlight"] = True

        if kind == "red" and not has["red"]:
            diag.warn(f"{where}: kind=red 但没有任何 red span/color")
        if kind == "blue" and not has["blue"]:
            diag.warn(f"{where}: kind=blue 但没有任何 blue span/color")
        if kind == "number" and not has["highlight"]:
            diag.warn(f"{where}: kind=number 但没有任何 highlight span/paragraph（应黄荧光笔+黑字）")

        if role_counts["before"] or role_counts["after"]:
            # v3（2026-12-19）：上下文统一 前 1 段 + 改动段 + 后 1 段（红/蓝/数字一律；旧红蓝 3+3 作废）
            expected = 1
            per_side = expected * (2 if len(item_langs) > 1 else 1)
            for side in ("before", "after"):
                # 章首/章尾没有前/后段时 role 计数为 0 是正常的（边界缺上下文）→ 不 WARN
                if role_counts[side] not in (0, per_side):
                    diag.warn(
                        f"{where}: {side} 段数={role_counts[side]}，规范应为 {per_side}"
                        f"（前后各 {expected} 个自然段 × {2 if len(item_langs) > 1 else 1} 语种）")

        # 块间黑线：最后一块之后不加
        if i < len(items) - 1 and opts["block_rule"]:
            # 若下一块会打章标题：本页剩余高度不足 ~90pt 就先换页（连同黑线+标题+2行正文一起挪走），
            # 避免「章标题孤零零落在页底 / 黑线孤零零落在页底」。
            nxt = items[i + 1] if isinstance(items[i + 1], dict) else {}
            nch_raw = nxt.get("chapter")
            if isinstance(nch_raw, str):
                nch = nch_raw.strip() or None
            elif isinstance(nch_raw, dict):
                nch = (nch_raw.get("title") or nch_raw.get("text") or "").strip() or None
            else:
                nch = None
            next_has_heading = bool(nch) and (
                opts["heading_mode"] == "each" or nch != last_heading)
            if next_has_heading:
                out.append("\\needspace{90pt}\n")
            out.append(_rule_tex())

    if strict and diag.warnings:
        raise LG.LayoutError("--strict: 有 %d 条警告：\n  - %s" % (
            len(diag.warnings), "\n  - ".join(diag.warnings)))

    out.append("\\end{document}\n")
    tex = "\n".join(out)

    rep = {
        "items": len(items),
        "kinds": kinds,
        "paragraphs": n_paras,
        "footnotes": stats["footnotes"],
        "span_runs": stats["spans"],
        "heading_mode": opts["heading_mode"],
        "explanation_prefix": opts["explanation_prefix"],
        "warnings": diag.warnings,
        "font": font,
        "front_matter": front_matter,
        "elapsed_build_sec": round(time.time() - t0, 3),
    }
    return tex, rep


# --------------------------------------------------------------------------- #
# xelatex
# --------------------------------------------------------------------------- #
def _find_xelatex(explicit=None):
    cands = []
    if explicit:
        cands.append(explicit)
    if os.environ.get("XELATEX_BIN"):
        cands.append(os.environ["XELATEX_BIN"])
    cands += [
        "/Library/TeX/texbin/xelatex",
        shutil.which("xelatex") or "",
        "/usr/local/texlive/2026basic/bin/universal-darwin/xelatex",
    ]
    for c in cands:
        if c and Path(c).exists():
            return c
    raise LG.LayoutError("找不到 xelatex；用 --xelatex 指定路径")


def compile_tex(tex_path, pdf_out=None, *, xelatex=None, runs=2, timeout=300):
    """Run xelatex (runs times) in the tex dir; return dict(log path, overfull, missing, rc)."""
    tex_path = Path(tex_path).resolve()
    if not tex_path.exists():
        raise LG.LayoutError(f"tex 不存在: {tex_path}")
    xelatex = _find_xelatex(xelatex)
    cwd = tex_path.parent
    stem = tex_path.stem
    logp = cwd / (stem + ".log")
    cmd = [xelatex, "-interaction=nonstopmode", "-halt-on-error", "-file-line-error", tex_path.name]
    # 可复现 PDF：固定 CreationDate/ModDate/ID（默认固定为 2025-12-17 19:33 UTC；可用环境变量覆盖）
    env = os.environ.copy()
    if "SOURCE_DATE_EPOCH" not in env:
        env["SOURCE_DATE_EPOCH"] = "1766000000"
    env["FORCE_SOURCE_DATE"] = "1"
    last_stdout = ""
    for k in range(max(1, runs)):
        proc = subprocess.run(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=timeout, text=True, env=env)
        last_stdout = proc.stdout or ""
        if proc.returncode != 0:
            tail = (last_stdout or "")[-2500:]
            if logp.exists():
                try:
                    tail += "\n--- log tail ---\n" + logp.read_text(encoding="utf-8", errors="replace")[-2500:]
                except Exception:
                    pass
            raise LG.LayoutError("xelatex 失败（rc=%s, pass %d/%d）\n%s" % (proc.returncode, k + 1, runs, tail))
    produced = cwd / (stem + ".pdf")
    if not produced.exists():
        raise LG.LayoutError("xelatex 未产出 PDF：%s" % produced)
    # cleanup aux/out (keep .tex/.pdf/.log)
    for ext in (".aux", ".out", ".toc", ".synctex.gz", ".xdv"):
        try:
            (cwd / (stem + ext)).unlink()
        except FileNotFoundError:
            pass
    logtxt = ""
    overfull, missing = [], []
    if logp.exists():
        logtxt = logp.read_text(encoding="utf-8", errors="replace")
        overfull = re.findall(r"Overfull \\hbox[^\n]*", logtxt)
        missing = re.findall(r"Missing character: There is no [^\n]*", logtxt)
    if pdf_out is not None:
        pdf_out = Path(pdf_out).resolve()
        pdf_out.parent.mkdir(parents=True, exist_ok=True)
        if produced.resolve() != pdf_out:
            if pdf_out.exists():
                pdf_out.unlink()
            shutil.move(str(produced), str(pdf_out))
        return {"pdf": str(pdf_out), "log": str(logp),
                "overfull_hboxes": len(overfull), "overfull_samples": overfull[:5],
                "missing_chars": missing[:5], "missing_char_count": len(missing)}
    return {"pdf": str(produced), "log": str(logp),
            "overfull_hboxes": len(overfull), "overfull_samples": overfull[:5],
            "missing_chars": missing[:5], "missing_char_count": len(missing)}


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _resolve_paths(args, items_path):
    inp = Path(items_path)
    tex_out = Path(args.tex_out).expanduser() if args.tex_out else None
    pdf_out = Path(args.pdf_out).expanduser() if args.pdf_out else None
    if tex_out is None and pdf_out is None:
        outdir = Path(args.outdir).expanduser() if args.outdir else inp.parent
        name = args.name or inp.stem
        tex_out = outdir / (name + ".tex")
        pdf_out = outdir / (name + ".pdf")
    elif tex_out is not None and pdf_out is None:
        pdf_out = tex_out.with_suffix(".pdf")
    elif pdf_out is not None and tex_out is None:
        tex_out = pdf_out.with_suffix(".tex")
    return tex_out, pdf_out


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="GBT 7714-2025 剪贴本 LaTeX 排版：items JSON → .tex → xelatex → PDF（契约_layout v1）")
    ap.add_argument("items", help="items JSON 文件（同 layout_gbt.py）")
    ap.add_argument("-o", "--outdir", default=None, help="输出目录（默认：items 所在目录）")
    ap.add_argument("--name", default=None, help="输出文件名（不含扩展名；默认：items stem）")
    ap.add_argument("--tex-out", default=None, help="显式 .tex 输出路径（覆盖 --outdir/--name）")
    ap.add_argument("--pdf-out", default=None, help="显式 PDF 输出路径（覆盖 --outdir/--name）")
    ap.add_argument("--heading-mode", choices=["each", "chapter"], default=None)
    ap.add_argument("--font", default="DengXian", help="等线字体族名（fontspec；默认 DengXian）")
    ap.add_argument("--xelatex", default=None, help="xelatex 可执行文件路径")
    ap.add_argument("--runs", type=int, default=2, help="xelatex 跑几遍（默认 2）")
    ap.add_argument("--timeout", type=int, default=300, help="单遍 xelatex 超时秒数")
    ap.add_argument("--no-pdf", action="store_true", help="只生成 .tex，不编译")
    ap.add_argument("--strict", action="store_true", help="有 WARN 就失败（不写 tex/pdf）")
    ap.add_argument("--lenient", action="store_true", help="quote 找不到只 WARN")
    ap.add_argument("--report", default=None, help="结果 JSON 路径")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    items_path = Path(args.items)
    if not items_path.exists():
        print(f"ERROR: items 不存在: {items_path}", file=sys.stderr)
        return 1
    try:
        data = json.loads(items_path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"ERROR: 读 items JSON 失败: {e}", file=sys.stderr)
        return 1

    tex_out, pdf_out = _resolve_paths(args, items_path)
    t0 = time.time()
    try:
        tex, rep = build_tex(data, heading_mode=args.heading_mode,
                             strict=args.strict, lenient=args.lenient, font=args.font)
    except LG.LayoutError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    for w in rep["warnings"]:
        print(f"WARN: {w}", file=sys.stderr)

    tex_out = Path(tex_out)
    tex_out.parent.mkdir(parents=True, exist_ok=True)
    tex_out.write_text(tex, encoding="utf-8")
    rep.update({
        "schema": data.get("schema"), "input": str(items_path.resolve()),
        "tex": str(tex_out.resolve()), "tex_md5": LG.md5_file(tex_out),
        "tex_bytes": tex_out.stat().st_size,
        "pdf": None, "pdf_md5": None, "pdf_pages": None, "pdf_bytes": None,
        "log": None, "overfull_hboxes": None, "missing_chars": None,
    })
    if not args.no_pdf:
        try:
            t1 = time.time()
            info = compile_tex(tex_out, pdf_out, xelatex=args.xelatex,
                               runs=args.runs, timeout=args.timeout)
            rep["compile_sec"] = round(time.time() - t1, 2)
            rep["xelatex_runs"] = args.runs
            rep.update({k: info.get(k) for k in
                        ("pdf", "log", "overfull_hboxes", "overfull_samples",
                         "missing_chars", "missing_char_count")})
            rep["pdf_md5"] = LG.md5_file(info["pdf"])
            rep["pdf_pages"] = LG.pdf_page_count(info["pdf"])
            rep["pdf_bytes"] = Path(info["pdf"]).stat().st_size
        except (LG.LayoutError, subprocess.TimeoutExpired) as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1
    rep["elapsed_sec"] = round(time.time() - t0, 2)

    if not args.quiet:
        print(f"[layout_gbt_tex] items={rep['items']} kinds={rep['kinds']} paragraphs={rep['paragraphs']} "
              f"footnotes={rep['footnotes']} span_runs={rep['span_runs']} heading_mode={rep['heading_mode']}")
        print(f"[layout_gbt_tex] tex: {rep['tex']}  md5={rep['tex_md5']}")
        if rep.get("pdf"):
            print(f"[layout_gbt_tex] pdf: {rep['pdf']}  pages={rep['pdf_pages']}  md5={rep['pdf_md5']}  "
                  f"{rep['pdf_bytes']}B  overfull_hboxes={rep.get('overfull_hboxes')}  "
                  f"missing_chars={rep.get('missing_char_count')}")
        print(f"[layout_gbt_tex] warnings={len(rep['warnings'])}  elapsed={rep['elapsed_sec']}s")

    if args.report:
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
