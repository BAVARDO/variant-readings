# tools/v4 — v4 回审的 6 个通用脚本

从作者工作目录原样拷来（仅把硬编码路径改成环境变量）。

| 文件 | 作用 |
|---|---|
| `reaudit_pair_review_batch.py <prefix> [batch]` | 全量 Qwen 语义审 `sent_align` 的 pair（batch, resume） |
| `reaudit_apply_v2.py <prefix>` | 用审过的 pair 出 v2 对齐：TS→et、ZS→zt；旧文件备份 `.v1` |
| `v4_blue_audit_qwen.py <prefix>` | 对「确认增补」用邻近 TS 复核，剔假增补 |
| `v4_en_span_qwen.py <prefix>` | 句级 en span（Qwen 找原句 quote） |
| `v4_finalize_items.py <prefix>` | 自然段 1+1 / 连续跨段漏译合块 / explanation / 原文段号 |
| `v4_layout_finish.py <prefix>` | 调 `layout_gbt_tex.py` → PDF → QA |

环境变量：
- `CAMWORK_ROOT` — 数据根目录（默认作者环境 `F:\camwork\工作文件`）
- `V4_OUT` / `V4_TEXLOG` — 输出目录

还需要（未随仓库发布）：
- 逐书的 `<prefix>_sent_align.json`、`<prefix>_en_chapters.json`、`<prefix>_zh_chapters.json`、`<prefix>_cands.json`、`<prefix>_gap_recheck.json`、`<prefix>_numverify.json` 等；
- 逐书的 `<prefix>_cand_build.py` / `<prefix>_cand_qwen.py` 等（按书而异；`tools/templates/cam_v03_*` 是 v3 旧示例，只作参考）；
- `CAMWORK_ROOT/团队/reaudit_queue.json`（队列元数据：id → path / pairs）。

**本仓库不做一键复现** —— 脚本是给大家看「v4 到底怎么做的」，不是开箱即用。
