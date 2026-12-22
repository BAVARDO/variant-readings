#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""layout_gbt.py — 通用 GBT 7714-2025 剪贴本排版器（items JSON → docx → PDF）。

契约见：工作文件/团队/契约_layout.md（schema: gbt7714-2025-clip/items-v1）

用法：
    python3 layout_gbt.py ITEMS.json --outdir OUTDIR [--name NAME]
    python3 layout_gbt.py ITEMS.json --docx-out a.docx --pdf-out a.pdf
    python3 layout_gbt.py ITEMS.json --outdir test_layout --name tm_test --report report.json

只依赖：python-docx / lxml（给了哪个 python 就用哪个）、LibreOffice（soffice headless）、
pypdf 或 pdfinfo（只用于报页数，缺了会退回 None）。

版式（固定，不随 items 改）：
    A4；等线；Normal 11pt / 行距 1.15 / 段后 0
    书名 18pt 粗黑 → 空行 → [1][2] 著录 9.5pt 灰（ISBN 连在末尾）→ 1.5pt 通栏黑线
    → 章标题 14pt 粗黑 → 英文 11pt / 中文 10.5pt（#333333 灰，可红/蓝/黄荧光）
    块间黑线；最后一块之后不加。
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
import tempfile
import time
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SCHEMA_ID = "gbt7714-2025-clip/items-v1"

FONT = "等线"
GREY = RGBColor(0x33, 0x33, 0x33)
BLACK = RGBColor(0x00, 0x00, 0x00)
RED = RGBColor(0xFF, 0x00, 0x00)
BLUE = RGBColor(0x00, 0x00, 0xFF)

# span style -> (color name, yellow highlight)
SPAN_STYLES = {
    "grey": ("grey", False),
    "black": ("black", False),
    "red": ("red", False),
    "blue": ("blue", False),
    "highlight": ("black", True),   # 数字改动：黄荧光笔 + 黑字
}
_STYLE_ALIASES = {
    "yellow": "highlight",
    "hl": "highlight",
    "normal": "grey",
    "gray": "grey",
}
COLOR_OBJ = {"grey": GREY, "black": BLACK, "red": RED, "blue": BLUE}
_ALLOWED_KINDS = ("red", "blue", "number", "mixed", "other")
_ROLE_ALIASES = {"context": "other", "body": "other"}
_ALLOWED_ROLES = ("before", "change", "after", "caption", "other")
_LANG_SIZES = {"en": 11.0, "zh": 10.5}

_PPR_ORDER = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl",
    "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens",
    "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE",
    "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind",
    "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
    "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
    "sectPr", "pPrChange",
]


class LayoutError(Exception):
    """items JSON 不合契约 / 版式参数错误（硬错误，退出码 1）。"""


# --------------------------------------------------------------------------- #
# small utilities
# --------------------------------------------------------------------------- #
def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_QUOTE_MAP = {
    "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
    "\u2014": "-", "\u2013": "-", "\u00a0": " ", "\u2212": "-",
}


def _norm1(s: str) -> str:
    """1:1 char normalization for quote search (same length as s)."""
    out = []
    for ch in s:
        ch = _QUOTE_MAP.get(ch, ch)
        lo = ch.lower()
        out.append(lo if len(lo) == 1 else ch)
    return "".join(out)


def _locate_quote(text: str, quote: str, occurrence: int = 1):
    """Find quote in text after normalization; returns (start, end) or None."""
    nt, nq = _norm1(text), _norm1(quote)
    if not nq:
        return None
    pos = -1
    start = 0
    for _ in range(max(1, occurrence)):
        pos = nt.find(nq, start)
        if pos < 0:
            return None
        start = pos + 1
    return pos, pos + len(nq)


def _xml_text(s: str) -> str:
    # SAX escape covers & < >; also escape quotes just in case (text nodes only).
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return s


# --------------------------------------------------------------------------- #
# validation + span / footnote resolution
# --------------------------------------------------------------------------- #
class _Diag:
    def __init__(self, lenient=False, strict=False):
        self.warnings = []
        self.lenient = lenient
        self.strict = strict

    def warn(self, msg):
        self.warnings.append(msg)

    def err(self, where, msg):
        raise LayoutError(f"{where}: {msg}")


def _norm_style(style, where):
    if not isinstance(style, str) or not style.strip():
        raise LayoutError(f"{where}: span 缺 style（可选 red/blue/highlight/grey/black）")
    s = style.strip().lower()
    s = _STYLE_ALIASES.get(s, s)
    if s not in SPAN_STYLES:
        raise LayoutError(
            f"{where}: 未知 span style={style!r}（可选 red/blue/highlight/grey/black）")
    return s


def _resolve_spans(text, raw, where, diag: _Diag):
    """Return sorted [(start, end, style)] on text; validates bounds & overlaps."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise LayoutError(f"{where}: spans 必须是 list")
    spans = []
    seen = set()
    for j, sp in enumerate(raw):
        w = f"{where}.spans[{j}]"
        if not isinstance(sp, dict):
            raise LayoutError(f"{w}: 必须是 object")
        style = _norm_style(sp.get("style"), w)
        if ("start" in sp) or ("end" in sp):
            a, b = sp.get("start"), sp.get("end")
            if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, int) or not isinstance(b, int):
                raise LayoutError(f"{w}: start/end 必须是整数（Unicode 码点下标）")
            if not (0 <= a < b <= len(text)):
                raise LayoutError(
                    f"{w}: start/end=({a},{b}) 越界（text 长 {len(text)}；半开区间 [start,end)）")
        elif "quote" in sp:
            q = sp.get("quote")
            if not isinstance(q, str) or not q:
                raise LayoutError(f"{w}: quote 必须是非空字符串")
            occ = sp.get("occurrence", 1)
            if isinstance(occ, bool) or not isinstance(occ, int) or occ < 1:
                raise LayoutError(f"{w}: occurrence 必须是 >=1 的整数")
            loc = _locate_quote(text, q, occ)
            if loc is None:
                msg = (f"{w}: quote 未在 text 里找到（已做弯引号/破折号/大小写归一）：{q[:60]!r} "
                       f"@ {where}")
                if diag.lenient:
                    diag.warn(msg)
                    continue
                raise LayoutError(msg + "；可改用 start/end 或加 --lenient")
            a, b = loc
        else:
            raise LayoutError(f"{w}: 需要 start+end 或 quote")
        key = (a, b, style)
        if key in seen:
            continue
        seen.add(key)
        spans.append((a, b, style))
    spans.sort(key=lambda x: (x[0], x[1]))
    for prev, cur in zip(spans, spans[1:]):
        if cur[0] < prev[1]:
            raise LayoutError(
                f"{where}: spans 重叠 [{prev[0]},{prev[1]}) {prev[2]} 与 "
                f"[{cur[0]},{cur[1]}) {cur[2]}；请拆开（同一段不叠色）")
    return spans


def _resolve_footnotes(text, raw, where):
    """Return [(at, text)] with at in [0, len(text)] (insertion index)."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise LayoutError(f"{where}: footnotes 必须是 list")
    out = []
    for j, f in enumerate(raw):
        w = f"{where}.footnotes[{j}]"
        if not isinstance(f, dict):
            raise LayoutError(f"{w}: 必须是 object")
        at = f.get("at", f.get("anchor"))
        t = f.get("text")
        if isinstance(at, bool) or not isinstance(at, int) or not (0 <= at <= len(text)):
            raise LayoutError(f"{w}: at 必须是 0..len(text)={len(text)} 的整数（上标插入位置）")
        if not isinstance(t, str) or not t.strip():
            raise LayoutError(f"{w}: text 必须是非空字符串")
        out.append((at, t.strip()))
    out.sort(key=lambda x: x[0])  # 稳定排序：脚注 id 按出现位置分配（1,2,3…）
    return out


# --------------------------------------------------------------------------- #
# docx low-level helpers
# --------------------------------------------------------------------------- #
def _setup_document():
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(11)
    rf = st.element.get_or_add_rPr().rFonts
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)
    pf = st.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing = 1.15
    s = d.sections[0]
    s.page_width = Cm(21.0)
    s.page_height = Cm(29.7)
    s.top_margin = Cm(2.5)
    s.bottom_margin = Cm(2.5)
    s.left_margin = Cm(2.8)
    s.right_margin = Cm(2.8)
    return d


def _set_run(run, size, color_name, bold=False, highlight=False):
    """Apply the house run style: 等线 + size + color (+ optional yellow highlight)."""
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.color.rgb = COLOR_OBJ[color_name]
    run.bold = bool(bold)
    rPr = run._element.get_or_add_rPr()
    rf = rPr.rFonts
    if rf is None:  # defensive; font.name= should have created it
        rf = OxmlElement("w:rFonts")
        rPr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)
    if highlight:
        # w:highlight w:val="yellow" — Word highlight (not shading)
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW  # -> w:highlight w:val="yellow"
    return run


def _add_rule(d):
    """1.5pt 通栏黑线：一个空段落的下边框（w:pBdr/w:bottom）。"""
    p = d.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bt = OxmlElement("w:bottom")
    bt.set(qn("w:val"), "single")
    bt.set(qn("w:sz"), "12")          # eighths of a point -> 1.5pt
    bt.set(qn("w:space"), "1")
    bt.set(qn("w:color"), "000000")
    pBdr.append(bt)
    # insert pBdr in schema order
    idx = _PPR_ORDER.index("pBdr")
    inserted = False
    for c in list(pPr):
        tag = c.tag.split("}")[-1]
        if tag in _PPR_ORDER and _PPR_ORDER.index(tag) > idx:
            c.addprevious(pBdr)
            inserted = True
            break
    if not inserted:
        pPr.append(pBdr)
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    return p


def _add_title(d, text):
    p = d.add_paragraph()
    _set_run(p.add_run(text), 18, "black", bold=True)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    return p


def _add_blank(d):
    p = d.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    return p


def _ref_text(ref, i):
    """Normalize one 著录 entry -> (label_with_space, text_with_isbn)."""
    if isinstance(ref, str):
        label, text, isbn = f"[{i}]", ref, None
    elif isinstance(ref, dict):
        label = ref.get("label") or f"[{i}]"
        text = ref.get("text")
        isbn = ref.get("isbn")
        if not isinstance(text, str) or not text.strip():
            raise LayoutError(f"book.refs[{i - 1}]: text 必须是非空字符串")
    else:
        raise LayoutError(f"book.refs[{i - 1}]: 必须是 string 或 {{label,text,isbn}}")
    if not isinstance(label, str):
        raise LayoutError(f"book.refs[{i - 1}]: label 必须是字符串")
    label = label.strip()
    if not label:
        label = f"[{i}]"
    if not label.endswith(" "):
        label += " "
    text = text.strip()
    if isbn:
        isbn = str(isbn).strip()
        if "ISBN" not in text:
            text = text.rstrip() + " ISBN " + isbn
    # 与旧成品一致：ISBN 段里的 '-' 换成 U+2011（防断行）
    k = text.find("ISBN")
    if k >= 0:
        text = text[:k] + text[k:].replace("-", "\u2011")
    return label, text


def _add_refs(d, refs):
    for i, ref in enumerate(refs, 1):
        label, text = _ref_text(ref, i)
        p = d.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.first_line_indent = Cm(-0.8)
        p.paragraph_format.space_after = Pt(2)
        _set_run(p.add_run(label), 9.5, "grey")
        _set_run(p.add_run(text), 9.5, "grey")
    return


def _add_heading(d, text):
    p = d.add_paragraph()
    _set_run(p.add_run(text), 14, "black", bold=True)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    return p


def _add_explanation(d, text, prefix):
    s = text.strip()
    if prefix:
        if not (s.startswith(prefix.rstrip("：:")) or s.startswith(prefix)):
            s = prefix + s
    p = d.add_paragraph()
    _set_run(p.add_run(s), 9.5, "grey")
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    return p


def _add_footnote_ref(par, fid):
    """上标脚注引用 run：<w:r><w:rPr><w:vertAlign superscript/></w:rPr><w:footnoteReference w:id/></w:r>."""
    r = par.add_run()
    rPr = r._element.get_or_add_rPr()
    va = OxmlElement("w:vertAlign")
    va.set(qn("w:val"), "superscript")
    rPr.append(va)
    fr = OxmlElement("w:footnoteReference")
    fr.set(qn("w:id"), str(fid))
    r._element.append(fr)
    return r


def _render_body_paragraph(d, spec, where, diag: _Diag, fn_alloc, stats):
    """Render one paragraph object with spans + footnotes."""
    text = spec.get("text")
    if not isinstance(text, str):
        raise LayoutError(f"{where}: text 必须是字符串")
    lang = spec.get("lang")
    if lang not in _LANG_SIZES:
        raise LayoutError(f"{where}: lang 必须是 'en' 或 'zh'（拿到 {lang!r}）")
    size = _LANG_SIZES[lang]
    role = spec.get("role", "other")
    if role is None:
        role = "other"
    if not isinstance(role, str):
        raise LayoutError(f"{where}: role 必须是字符串")
    role = _ROLE_ALIASES.get(role, role)
    if role not in _ALLOWED_ROLES:
        raise LayoutError(f"{where}: 未知 role={spec.get('role')!r}（before/change/after/caption/other）")

    color = spec.get("color", "grey")
    if color is None:
        color = "grey"
    if color not in COLOR_OBJ:
        raise LayoutError(f"{where}: color 必须是 grey/black/red/blue（拿到 {color!r}）")
    hl = spec.get("highlight", False)
    if not isinstance(hl, bool):
        raise LayoutError(f"{where}: highlight 必须是 bool")
    if hl and "color" not in spec:
        color = "black"

    spans = _resolve_spans(text, spec.get("spans"), where, diag)
    fns = _resolve_footnotes(text, spec.get("footnotes"), where)

    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # boundaries from spans + footnote anchors
    bounds = {0, len(text)}
    for a, b, _s in spans:
        bounds.add(a)
        bounds.add(b)
    for at, _t in fns:
        bounds.add(at)
    bs = sorted(bounds)

    fn_at = {}
    for at, t in fns:
        fid = fn_alloc(t)
        fn_at.setdefault(at, []).append(fid)
        stats["footnotes"] += 1

    def style_at(i):
        for a, b, s in spans:
            if a <= i < b:
                return s
        return None

    for k in range(len(bs)):
        a = bs[k]
        for fid in fn_at.get(a, []):
            _add_footnote_ref(p, fid)
        if k + 1 < len(bs):
            b = bs[k + 1]
            if b <= a:
                continue
            st = style_at(a)
            if st is None:
                cname, rhl = color, hl
            else:
                cname, rhl = SPAN_STYLES[st]
                stats["spans"][st] = stats["spans"].get(st, 0) + 1
            seg = text[a:b]
            if seg:
                _set_run(p.add_run(seg), size, cname, bold=False, highlight=rhl)
    return p, role


# --------------------------------------------------------------------------- #
# footnotes part
# --------------------------------------------------------------------------- #
def _footnotes_xml(fn_texts):
    parts = [
        '<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">',
        '<w:footnote w:type="separator" w:id="-1"><w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr><w:r><w:separator/></w:r></w:p></w:footnote>',
        '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>',
    ]
    for i, t in enumerate(fn_texts, 1):
        t = " ".join(str(t).splitlines()).strip()
        parts.append(
            '<w:footnote w:id="%d"><w:p><w:pPr>'
            '<w:spacing w:after="20" w:line="240" w:lineRule="auto"/><w:ind w:firstLine="0"/>'
            '</w:pPr><w:r><w:rPr><w:vertAlign w:val="superscript"/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>'
            '<w:footnoteRef/></w:r><w:r><w:rPr>'
            '<w:rFonts w:ascii="等线" w:hAnsi="等线" w:eastAsia="等线" w:cs="等线"/>'
            '<w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>'
            '<w:t xml:space="preserve"> %s</w:t></w:r></w:p></w:footnote>' % (i, _xml_text(t)))
    parts.append("</w:footnotes>")
    return "".join(parts).encode("utf-8")


def _attach_footnotes_part(doc, fn_texts):
    if not fn_texts:
        return
    blob = _footnotes_xml(fn_texts)
    part = Part(
        PackURI("/word/footnotes.xml"),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",
        blob,
        doc.part.package,
    )
    doc.part.relate_to(part, RT.FOOTNOTES)


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #
def _get_layout_opts(data, heading_mode_override=None):
    opts = data.get("layout") or {}
    if not isinstance(opts, dict):
        raise LayoutError("layout 必须是 object")
    hm = heading_mode_override or opts.get("heading_mode") or "each"
    if hm not in ("each", "chapter"):
        raise LayoutError("heading_mode 必须是 'each' 或 'chapter'")
    br = opts.get("block_rule", True)
    if not isinstance(br, bool):
        raise LayoutError("layout.block_rule 必须是 bool")
    prefix = opts.get("explanation_prefix", "说明：")
    if prefix is None:
        prefix = ""
    if not isinstance(prefix, str):
        raise LayoutError("layout.explanation_prefix 必须是字符串")
    return {"heading_mode": hm, "block_rule": br, "explanation_prefix": prefix}


def _check_schema_and_book(data):
    if not isinstance(data, dict):
        raise LayoutError("items JSON 顶层必须是 object：{schema, book, items}")
    sch = data.get("schema")
    if sch is None:
        pass  # tolerated; contract says SHOULD
    elif not (isinstance(sch, str) and sch.startswith("gbt7714-2025-clip")):
        raise LayoutError(f"schema={sch!r} 不是 gbt7714-2025-clip/*")
    book = data.get("book")
    if not isinstance(book, dict):
        raise LayoutError("缺 book 对象：{\"title\": 书名, \"refs\": [...]}")
    title = book.get("title")
    if not isinstance(title, str) or not title.strip():
        raise LayoutError("book.title 必须是非空字符串")
    refs = book.get("refs")
    if not isinstance(refs, list) or not refs:
        raise LayoutError("book.refs 必须是非空 list（[1] 原文版 / [2] 中译本，末尾带 ISBN）")
    items = data.get("items")
    if not isinstance(items, list) or not items:
        raise LayoutError("items 必须是非空 list")
    return title.strip(), refs, items


def build_docx(data, docx_out, *, heading_mode=None, strict=False, lenient=False):
    """items dict -> write docx_out. Returns partial report (no PDF fields)."""
    t0 = time.time()
    title, refs, items = _check_schema_and_book(data)
    opts = _get_layout_opts(data, heading_mode_override=heading_mode)
    diag = _Diag(lenient=lenient, strict=strict)

    if len(refs) != 2:
        diag.warn(f"book.refs 有 {len(refs)} 条（惯例是 2 条：[1] 原文版 + [2] 中译本）")
    for i, r in enumerate(refs, 1):
        txt = r.get("text", "") if isinstance(r, dict) else str(r)
        isbn = r.get("isbn") if isinstance(r, dict) else None
        if ("ISBN" not in txt) and not isbn:
            diag.warn(f"book.refs[{i - 1}] 没有 ISBN（著录末尾应接 ISBN）")

    d = _setup_document()
    _add_title(d, title)
    _add_blank(d)
    _add_refs(d, refs)
    _add_rule(d)

    fn_texts = []
    fn_alloc = lambda t: (fn_texts.append(t), len(fn_texts))[1]
    stats = {"footnotes": 0, "spans": {}}
    kinds = {}
    n_paras = 0
    last_heading = None

    for i, it in enumerate(items):
        where = f"items[{i}]"
        if not isinstance(it, dict):
            raise LayoutError(f"{where}: 必须是 object")
        iid = it.get("id")
        if iid is not None:
            where += f"(id={iid})"

        # ---- kind ----
        kind = it.get("kind")
        if kind is None:
            kind = "mixed"
        if kind not in _ALLOWED_KINDS:
            raise LayoutError(f"{where}: kind={kind!r} 不在 {_ALLOWED_KINDS}")
        kinds[kind] = kinds.get(kind, 0) + 1

        # ---- chapter ----
        ch_raw = it.get("chapter")
        if ch_raw is None:
            ch = None
        elif isinstance(ch_raw, str):
            ch = ch_raw.strip() or None
        elif isinstance(ch_raw, dict):
            ch = ch_raw.get("title") or ch_raw.get("text")
            if isinstance(ch, str):
                ch = ch.strip() or None
            else:
                ch = None
            if ch is None:
                raise LayoutError(f"{where}: chapter 对象需要 title 字符串")
        else:
            raise LayoutError(f"{where}: chapter 必须是字符串或 {{title}}")
        if ch is None:
            diag.warn(f"{where}: 缺 chapter（不打印章标题）")

        # ---- explanation ----
        expl = it.get("explanation")
        if expl is not None and not isinstance(expl, str):
            raise LayoutError(f"{where}: explanation 必须是字符串")
        if expl is not None and not expl.strip():
            expl = None

        # ---- paragraphs ----
        paras = it.get("paragraphs")
        if not isinstance(paras, list) or not paras:
            raise LayoutError(f"{where}: paragraphs 必须是非空 list")

        emit_heading = False
        if ch:
            if opts["heading_mode"] == "each":
                emit_heading = True
            else:  # chapter: only when chapter text changes
                emit_heading = (ch != last_heading)
        if emit_heading:
            _add_heading(d, ch)
            last_heading = ch
        elif ch and opts["heading_mode"] == "chapter" and ch == last_heading:
            pass  # covered above

        if expl is not None:
            _add_explanation(d, expl, opts["explanation_prefix"])
            if kind == "number":
                diag.warn(
                    f"{where}: kind=number 却带 explanation；10号 md §9 规定数字改动不加说明段"
                    f"（已按数据打印；如不要请去掉 explanation）")

        role_counts = {"before": 0, "after": 0, "change": 0, "caption": 0, "other": 0}
        has = {"red": False, "blue": False, "highlight": False}
        item_langs = set()
        for j, ps in enumerate(paras):
            w = f"{where}.paragraphs[{j}]"
            if not isinstance(ps, dict):
                raise LayoutError(f"{w}: 必须是 object")
            p, role = _render_body_paragraph(d, ps, w, diag, fn_alloc, stats)
            role_counts[role] += 1
            item_langs.add(ps["lang"])
            n_paras += 1
            if ps.get("color") == "red":
                has["red"] = True
            if ps.get("color") == "blue":
                has["blue"] = True
            if ps.get("highlight"):
                has["highlight"] = True
            for sp in ps.get("spans") or []:
                if not isinstance(sp, dict):
                    continue
                st = _STYLE_ALIASES.get(str(sp.get("style", "")).strip().lower(), str(sp.get("style", "")).strip().lower())
                if st == "red":
                    has["red"] = True
                elif st == "blue":
                    has["blue"] = True
                elif st == "highlight":
                    has["highlight"] = True

        # ---- semantic warnings ----
        if kind == "red" and not has["red"]:
            diag.warn(f"{where}: kind=red 但没有任何 red span/color")
        if kind == "blue" and not has["blue"]:
            diag.warn(f"{where}: kind=blue 但没有任何 blue span/color")
        if kind == "number" and not has["highlight"]:
            diag.warn(f"{where}: kind=number 但没有任何 highlight span/paragraph（应黄荧光笔+黑字）")

        # ---- context count check (only when roles are explicitly used) ----
        if role_counts["before"] or role_counts["after"]:
            expected = 1 if kind == "number" else 3
            per_side = expected * (2 if len(item_langs) > 1 else 1)
            for side in ("before", "after"):
                if role_counts[side] != per_side:
                    diag.warn(
                        f"{where}: {side} 段数={role_counts[side]}，规范应为 {per_side}"
                        f"（前后各 {expected} 个自然段 × {2 if len(item_langs) > 1 else 1} 语种）")

        # ---- block rule (between blocks only) ----
        if i < len(items) - 1 and opts["block_rule"]:
            _add_rule(d)

    if strict and diag.warnings:
        raise LayoutError("--strict: 有 %d 条警告：\n  - %s" % (
            len(diag.warnings), "\n  - ".join(diag.warnings)))

    _attach_footnotes_part(d, fn_texts)
    docx_out = Path(docx_out)
    docx_out.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(docx_out))

    return {
        "items": len(items),
        "kinds": kinds,
        "paragraphs": n_paras,
        "footnotes": len(fn_texts),
        "span_runs": stats["spans"],
        "heading_mode": opts["heading_mode"],
        "explanation_prefix": opts["explanation_prefix"],
        "warnings": diag.warnings,
        "docx": str(docx_out.resolve()),
        "docx_md5": md5_file(docx_out),
        "docx_bytes": docx_out.stat().st_size,
        "elapsed_sec": round(time.time() - t0, 2),
    }


# --------------------------------------------------------------------------- #
# PDF conversion
# --------------------------------------------------------------------------- #
def _find_soffice(explicit=None):
    cands = []
    if explicit:
        cands.append(explicit)
    if os.environ.get("SOFFICE_BIN"):
        cands.append(os.environ["SOFFICE_BIN"])
    cands += [
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        shutil.which("soffice") or "",
        shutil.which("libreoffice") or "",
    ]
    for c in cands:
        if c and Path(c).exists():
            return c
    raise LayoutError("找不到 LibreOffice（soffice）；用 --soffice 指定路径")


def _prepare_fontconfig(env, tmpdir):
    """复用 /tmp/fonts.conf；没有就造一个最小 fonts.conf。"""
    if env.get("FONTCONFIG_FILE"):
        return
    if Path("/tmp/fonts.conf").exists():
        env["FONTCONFIG_FILE"] = "/tmp/fonts.conf"
        return
    home = Path.home()
    cache = Path(tmpdir) / "fontcache"
    cache.mkdir(parents=True, exist_ok=True)
    fc = Path(tmpdir) / "fonts.conf"
    fc.write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
        "  <dir>/System/Library/Fonts</dir>\n"
        "  <dir>/System/Library/Fonts/Supplemental</dir>\n"
        "  <dir>/Library/Fonts</dir>\n"
        f"  <dir>{home}/Library/Fonts</dir>\n"
        f"  <cachedir>{cache}</cachedir>\n"
        "</fontconfig>\n",
        encoding="utf-8",
    )
    env["FONTCONFIG_FILE"] = str(fc)


def convert_to_pdf(docx_path, pdf_out, *, soffice=None, timeout=300):
    """LibreOffice headless docx -> pdf. Isolated profile; converts in temp dir then moves."""
    docx_path = Path(docx_path).resolve()
    pdf_out = Path(pdf_out).resolve()
    if not docx_path.exists():
        raise LayoutError(f"docx 不存在: {docx_path}")
    soffice = _find_soffice(soffice)
    pdf_out.parent.mkdir(parents=True, exist_ok=True)
    if pdf_out.exists():
        pdf_out.unlink()

    tmpdir = Path(tempfile.mkdtemp(prefix="layout_gbt_"))
    try:
        env = os.environ.copy()
        _prepare_fontconfig(env, str(tmpdir))
        profile = tmpdir / "lo_profile"
        cmd = [
            soffice, "--headless", "--nologo", "--nofirststartwizard",
            f"-env:UserInstallation={profile.as_uri()}",
            "--convert-to", "pdf", "--outdir", str(tmpdir), str(docx_path),
        ]
        proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=timeout, text=True)
        produced = tmpdir / (docx_path.stem + ".pdf")
        if not produced.exists():
            others = sorted(tmpdir.glob("*.pdf"))
            if others:
                produced = others[0]
        if proc.returncode != 0 or not produced.exists():
            raise LayoutError(
                "LibreOffice 转 PDF 失败（rc=%s）\ncmd: %s\nstdout: %s\nstderr: %s"
                % (proc.returncode, " ".join(cmd), (proc.stdout or "")[-800:], (proc.stderr or "")[-800:])
            )
        shutil.move(str(produced), str(pdf_out))
    finally:
        shutil.rmtree(str(tmpdir), ignore_errors=True)
    return pdf_out


def pdf_page_count(pdf_path):
    try:
        from pypdf import PdfReader  # type: ignore
        return len(PdfReader(str(pdf_path)).pages)
    except Exception:
        pass
    try:
        out = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True, timeout=60)
        m = re.search(r"^Pages:\s+(\d+)", out.stdout or "", re.M)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return None


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _resolve_paths(args, items_path):
    inp = Path(items_path)
    docx_out = Path(args.docx_out).expanduser() if args.docx_out else None
    pdf_out = Path(args.pdf_out).expanduser() if args.pdf_out else None
    if docx_out is None and pdf_out is None:
        outdir = Path(args.outdir).expanduser() if args.outdir else inp.parent
        name = args.name or inp.stem
        docx_out = outdir / (name + ".docx")
        if not args.no_pdf:
            pdf_out = outdir / (name + ".pdf")
    elif docx_out is not None and pdf_out is None:
        if not args.no_pdf:
            pdf_out = docx_out.with_suffix(".pdf")
    elif pdf_out is not None and docx_out is None:
        docx_out = pdf_out.with_suffix(".docx")
    return docx_out, pdf_out


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="GBT 7714-2025 剪贴本排版：items JSON → docx → PDF（契约：工作文件/团队/契约_layout.md）")
    ap.add_argument("items", help="items JSON 文件")
    ap.add_argument("-o", "--outdir", default=None, help="输出目录（默认：items 所在目录）")
    ap.add_argument("--name", default=None, help="输出文件名（不含扩展名；默认：items 文件名 stem）")
    ap.add_argument("--docx-out", default=None, help="显式 docx 输出路径（覆盖 --outdir/--name）")
    ap.add_argument("--pdf-out", default=None, help="显式 PDF 输出路径（覆盖 --outdir/--name）")
    ap.add_argument("--heading-mode", choices=["each", "chapter"], default=None,
                    help="each=每块前都打章标题（默认，10号 md §1.6）；chapter=仅章变化时打一次（旧清单式）")
    ap.add_argument("--no-pdf", action="store_true", help="只出 docx，不转 PDF")
    ap.add_argument("--strict", action="store_true", help="有警告就失败（不出文件）")
    ap.add_argument("--lenient", action="store_true", help="quote 找不到只警告，不报错")
    ap.add_argument("--soffice", default=None, help="soffice 可执行文件路径")
    ap.add_argument("--timeout", type=int, default=300, help="LibreOffice 转换超时秒数")
    ap.add_argument("--report", default=None, help="把结果报告写成 JSON（路径）")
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

    docx_out, pdf_out = _resolve_paths(args, items_path)
    t0 = time.time()
    try:
        rep = build_docx(data, docx_out, heading_mode=args.heading_mode,
                         strict=args.strict, lenient=args.lenient)
        rep["schema"] = data.get("schema")
        rep["input"] = str(items_path.resolve())
        rep["pdf"] = None
        rep["pdf_md5"] = None
        rep["pdf_pages"] = None
        rep["pdf_bytes"] = None
        if not args.no_pdf and pdf_out is not None:
            tp = time.time()
            convert_to_pdf(docx_out, pdf_out, soffice=args.soffice, timeout=args.timeout)
            rep["pdf"] = str(Path(pdf_out).resolve())
            rep["pdf_md5"] = md5_file(pdf_out)
            rep["pdf_pages"] = pdf_page_count(pdf_out)
            rep["pdf_bytes"] = Path(pdf_out).stat().st_size
            rep["pdf_convert_sec"] = round(time.time() - tp, 2)
        rep["elapsed_sec"] = round(time.time() - t0, 2)
    except LayoutError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    for w in rep["warnings"]:
        print(f"WARN: {w}", file=sys.stderr)

    if not args.quiet:
        print(f"[layout_gbt] items={rep['items']} kinds={rep['kinds']} "
              f"paragraphs={rep['paragraphs']} footnotes={rep['footnotes']} "
              f"span_runs={rep['span_runs']} heading_mode={rep['heading_mode']}")
        print(f"[layout_gbt] docx: {rep['docx']}  md5={rep['docx_md5']}  {rep['docx_bytes']}B")
        if rep.get("pdf"):
            print(f"[layout_gbt] pdf : {rep['pdf']}  pages={rep['pdf_pages']}  "
                  f"md5={rep['pdf_md5']}  {rep['pdf_bytes']}B")
        print(f"[layout_gbt] warnings={len(rep['warnings'])}  elapsed={rep['elapsed_sec']}s")

    if args.report:
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
