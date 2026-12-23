# 异文
### 中译本删改对照 · Translation Alteration Audit

> 逐句核对中译本与原文：**删了什么、添了什么、改了什么数字**。

> **术语**：「异文」此处借校勘学概念，指**中译本与原文之间的文字差异**（漏译、增补、数字改动），**不是**传统意义上的同文异本。

<sub>关键词：异文 · 删改核查 · 中译本对照 · 原文对照 · 双语对照 · 翻译研究 · 译文比对 · 文本差异 · 漏译 · 增补 · 删节 · 数字改动 · 电子书 · 文献研究 · 文献学 · 文本校勘 · translation alteration audit · variant readings · textual collation · bilingual comparison · omitted passages</sub>

## 这是什么

把中译本和原文（英文为主）逐段逐句对齐，找出三类差异：

| 标记 | 颜色 | 含义 |
|---|---|---|
| **red** | 🔴 | 漏译：原文有、中译无（红字为机器补译） |
| **blue** | 🔵 | 增补：中译有、原文无 |
| **number** | 🟡 | 数字不一致（例：1925 → 1923） |

每一条都附 **原文 / 中译对照 + 前后各 1 个自然段上下文 + 原文段号 + 说明**，输出是一册可以直接翻的对照 PDF。
> **v4 全量回审 34/34 完成（2026-12-23）**：v3 的句级对齐有「假配对」（相似度很低也配）→ 会把漏译误判成「有对应」。34 册已全部按 v4 重审：全量 Qwen 语义审 → 不一致的退回候选 → **自然段级 1+1 + 句级 red span** 重排。**`pdf/V4/` 34 册**；另下一批 8 册（ni、pb、rw、ce、uc、ed、rr、lg001）已出；v3 旧版 36 册在 `pdf/V3/` 存档（作废）。

> 命中 = **疑点**，不是定论。每条都给了出处，欢迎回原书复核。

> **声明**：被删的内容里，有不少是对中国的抹黑、偏见，乃至可笑的论调。我们把它译出来、列在这里，**不代表我们认同它**——只说明「原文这么写、中译本删掉了」。

> **关于台湾**：本仓库所引原书 / 中译本的文字里涉及台湾的表述（称谓、历史叙述、地图等），均为**原文照录**，仅用于文本比对，**不代表本仓库的立场，也不等于认同其说法**。台湾是中国领土不可分割的一部分。

## 为什么做这个

读中译本时，我们常常不知道它离原文有多远：这一章有没有被删？这句话是作者说的，还是译者加的？数字对不对？

市面上「全译本 / 删节本」的说法，往往没有逐处证据。我们想给一份**可以逐条回查的账本**：

- 不凭印象说「删了」——每条都附原文、译文、原文段号；
- 不评价译文好坏，只标出**文本差异**；
- 把「有没有删改、删改了哪里」从争论变成可以自己翻原书核对的事实。

有些删节是编辑取舍，有些（例如涉及政治敏感内容的段落）无法确认原因。把差异标出来，至少让愿意对照的读者有一张地图。

关于两种改动，我们的态度不太一样：

**对「删除」，我们不做评判。** 国内的出版环境、审读流程、编辑取舍——很多删节是环境使然，也不是译者能决定的。**翻译工作本身是值得敬佩的。** 删了什么，我们如实标出，不做道德评判。

**但对「增加」的部分，我们的态度要重得多。** 原文没有、却被写进译本里的话，是在**替作者说话**。读者以为那是作者的观点，其实不是——**这让人有一种被欺骗的感觉**。这种改动没有「环境如此」可以解释，也更值得读者睁大眼睛。

## 已核查书目 · **v4 全量回审 34 / 34 册**

> v4 回审队列共 34 册 —— **2026-12-23 全部完成**。下表 = 按 v4 标准重出、放在 `pdf/V4/` 的 34 册（合计 **1304 条 / 2189 页**）。
> 旧（v3）的「0 条」「只发现数字差异」等结论已作废。

| 书 | 条数 | 页 |
|---|---:|---:|
| 昨日之前的世界 The World Until Yesterday | 177（red 177） | 285 |
| 气候创造历史 第3、5、11章 剪贴本 | 158（red 62 · number 3 · blue 93） | 212 |
| 经济与社会 Economy and Society | 150（red 147 · number 3） | 279 |
| 剑桥中国秦汉史 The Cambridge History of China Vol 1 | 140（red 139 · number 1） | 220 |
| 崩溃 Collapse | 72（red 67 · number 5） | 115 |
| 剑桥中华人民共和国史（下） The Cambridge History of China Vol 15 | 58（red 52 · number 6） | 111 |
| 剧变 Upheaval | 53（red 51 · number 2） | 81 |
| 剑桥中国晚清史（上） The Cambridge History of China Vol 10 | 46（red 44 · number 2） | 95 |
| 剑桥中国隋唐史 The Cambridge History of China Vol 3 Part 1 | 44（red 38 · number 6） | 90 |
| 枪炮、病菌与钢铁 Guns, Germs, and Steel | 42（red 38 · number 4） | 69 |
| 剑桥中华民国史（下） The Cambridge History of China Vol 13 | 37（red 29 · number 8） | 69 |
| 剑桥中国辽西夏金元史 The Cambridge History of China Vol 6 | 37（red 29 · number 8） | 68 |
| 剑桥中华民国史（上） The Cambridge History of China Vol 12 | 29（red 23 · number 6） | 56 |
| 债 5000年债务史 Debt The First 5,000 Years | 26（red 25 · number 1） | 40 |
| 历史的运用与滥用 The Uses and Abuses of History | 25（red 24 · number 1） | 51 |
| 剑桥中国晚清史（下） The Cambridge History of China Vol 11 | 25（red 20 · number 5） | 49 |
| 历史的回归 The Return of History | 24（red 24） | 38 |
| 娱乐至死 Amusing Ourselves to Death | 19（red 19） | 37 |
| 工作、消费主义和新穷人 Work, Consumerism and the New Poor | 16（red 16） | 27 |
| 技术垄断：文化向技术投降 Technopoly The Surrender of Culture to Technology | 15（red 15） | 29 |
| 毫无意义的工作 Bullshit Jobs | 15（red 15） | 23 |
| 压缩现代性下的韩国 | 14（red 14） | 21 |
| 剑桥中华人民共和国史（上） The Cambridge History of China Vol 14 | 13（red 11 · number 2） | 22 |
| 后真相时代 Truth | 12（red 12） | 14 |
| 是什么缔造了汉江奇迹 | 10（red 10） | 17 |
| 设计自由 Designing Freedom | 9（red 9） | 12 |
| 在缅甸寻找乔治·奥威尔 Finding George Orwell in Burma | 9（red 9） | 13 |
| 老龄化的老虎 Korea's Retirement Predicament | 7（red 7） | 11 |
| 画地为牢 Prisons We Choose to Live Inside | 6（red 6） | 8 |
| 新教伦理与资本主义精神 The Protestant Ethic and the Spirit of Capitalism | 5（red 5） | 7 |
| 作为意识形态的生物学 Biology as Ideology | 3（red 3） | 6 |
| 叙事的胜利 The Triumph of Narrative | 3（red 3） | 5 |
| 现代性的隐忧 The Malaise of Modernity | 3（red 3） | 4 |
| 童年的消逝 The Disappearance of Childhood | 2（red 2） | 5 |

## 下一批 · 新到书（进行中）

新到已配对的 45 本（`next_queue`）也按同一 v4 标准在做。目前**已完成 8 本**：

| 书 | 条数 | 页 |
|---|---:|---:|
| 偿还 Payback | 5（red 5） | 8 |
| 必要的幻觉 Necessary Illusions | 5（red 5） | 10 |
| 技术的真相 The Real World of Technology | 4（red 4） | 6 |
| 效率崇拜 The Cult of Efficiency | 5（red 4 · number 1） | 18 |
| 无意识的文明 The Unconscious Civilization | 1（red 1） | 2 |
| 培养想象 The Educated Imagination | 2（red 2） | 4 |
| 权利革命 The Rights Revolution | 23（red 23） | 39 |
| 没有宽恕就没有未来 No Future Without Forgiveness | 61（red 61） | 125 |

其余 37 本：理想国译丛 002–019 + 永久记录（19）· 理想国译丛 020–037（18）。

---

## 关于 V3 / V4

- **`pdf/V3/`** — 旧版（36 册，2026-12-19 ~ 21 出）。**已知句级对齐有「假配对」问题**（低相似度也配，会吃掉漏译）。仅作历史存档；结论以 V4 为准。
- **`pdf/V4/`** — 重做版（v4 标准：全量 Qwen 语义审每个对齐 pair → v2 → 候选 strict 判 → 自然段 1+1 → 句级 red/blue span → 连续漏译合块 → 重排 → QA）。**34 / 34 册完成。**
- **下一批**：新到书 37 本在排队 / 进行中（见「下一批 · 新到书」）。

## 方法（v4）

```
原文 ─┐ 切章切段（去页眉页脚/脚注，核章序）
中译 ─┘
    ↓
本地 Qwen 机译原文段 → 中文 T
    ↓
句级对齐 DP（T ↔ 中文原句）→ 全部 pair
    ↓
全量 Qwen 语义审每个 pair（一致 / 不一致）；不一致 → 作废：TS 回 et、ZS 回 zt（v2）
    ↓
候选：et = T 有、中文无（疑漏译）｜zt = 中文有、T 无（疑增补）；数字句对比较
    ↓
候选 strict 判（判「有对应」必须 exact quote）→ 二轮 gap_recheck
    ↓
人工剔：脚注 / 译者注 / 引文 / 图表题注 / 对齐噪声
    ↓
段级 build：自然段 1+1、句级 red/blue span、连续跨段漏译合块、explanation、原文段号 1-based
    ↓
LaTeX 排版 → PDF → QA（warnings0 / missing0 / overfull0）
```

v4 的几条硬标准：

- **全量配对审**：不是抽样，每个对齐 pair 都判「一致/不一致」；不看相似度（sim 低不一定错、高也可能错）。不一致 → pair 作废，TS 回 et、ZS 回 zt。
- **1+1 = 自然段↔自然段**：前 1 自然段 + 改动段 + 后 1 自然段，en/zh 成对。
- **句级 span**：red 只把漏掉的那句标红（不是整段染红）；中文段里把 Qwen 补译红字插回原句位置；blue 只在增补句标蓝（同段 en change 是黑字原文）；number 黄荧光 + 说明行。
- **连续跨段漏译合回一条**；每条 explanation 按块写，原文段号 1-based。
- **章标题**：`第N章 <原文标题>｜<中文标题>`（中文数字、不重复编号），每单元都印。
- **宁缺勿滥**：脚注、引文、图表题注、对齐噪声一律剔除；补译要人工顺一遍。

---

## 模型

- **机译 + 全量 pair 语义审 + 候选判定**：本地部署的 **Qwen 系 35B MoE**（Qwen4-35B-A3B-Cyber，Q3_K_M GGUF，社区微调版），通过 bmoe-server 的 OpenAI 兼容接口（`/v1/chat/completions`，`temperature=0`），**单机、单并发**；机译与判定不走云（但**并非全文不过云**，见下「数据流」）。
  - 用本地：便宜 + 稳，且《剑桥中华人民共和国史》这类卷走云 API 会触发内容审查；本地模型不受影响。
  - 脚本里 `QWEN_URL` 可换：任何 OpenAI 兼容的本地模型都能替。
- **编排 / 复核 / 写代码 / 排版**：DeepSeek Harness agent（DeepSeek-V4.1-Flash）。
  注意：**文本比对和判定用的是本地 Qwen，不是 DeepSeek。**

## 数据流：哪些在本地，哪些过了云

| 环节 | 在哪 | 经过的数据 |
|---|---|---|
| 机译 T | **本地 Qwen**（Windows 127.0.0.1:8770） | 全部英文段落 + 机译结果 |
| 候选两轮判 | **本地 Qwen** | 候选句（英文原句 + 中文原句） |
| 对齐 / 数字比较 / items / 排版 | 本地脚本（Mac · Windows） | 全文 |
| 编排、写代码、复核 | **DeepSeek Harness agent（云端 DeepSeek API）** | agent 读到的文件：JSON、候选文本、报告、样张截图… |

也就是：**「文本比对和判定用的是本地 Qwen」准确；「全文不过云」不准确。**
负责编排/复核的 agent 会读项目文件里的原文与译文段落，这些内容会进入云端 API 的上下文。

我们只做了减少暴露：敏感卷（《剑桥中华人民共和国史》）在对话里只报计数/编号、不整段贴出；但**这不是技术隔离**。

## 工作环境

- Mac（Apple Silicon，macOS 26.7）+ Windows 11 笔记本（RTX 5060 Laptop · 8GB 显存 · 32GB 内存），内网 SSH + 端口转发
- **Mac**：agent 编排、复核、排版（XeLaTeX）→ PDF
- **Windows**：Qwen 服务（`127.0.0.1:8770`）+ 翻译 / 判定脚本（计划任务 / headless worker）
- 单条队列，一次只跑一个 Qwen 请求（8GB 显存塞不下并发）
- 单卷耗时参考：约 2000 段的学术卷，机译 ~2.5–3 小时 + 判定 ~1–2 小时

## 目录

```
pdf/V3/               v3 旧版对照册（36 册，存档）
pdf/V4/               v4 已出对照册（42 册 = 34 全量回审 + 8 下一批）
samples/              v4 页面样张（6 册，2026-12-23 重做）
tools/                qwen_worker.py、layout_gbt_tex.py 等公共工具
tools/v4/             v4 回审的 6 个通用脚本：pair 审 / apply v2 / blue audit / en span / finalize / layout QA
tools/templates/      旧版示例脚本（《剑桥中国隋唐史》，v3 时代，只作参考）
```

## 复现（示意；不是一键复现）

> 通用 v4 脚本已放进 `tools/v4/`（6 个）。**逐书的 `<book>_*` 脚本没有随仓库发布**（它们按书而异）；`tools/templates/cam_v03_*` 是 v3 时代的旧示例，只作参考。
> 跑法：把环境变量 `CAMWORK_ROOT` 指到你的数据目录，输出目录用 `V4_OUT`。完整数据（切好的中英文 JSON）没有公开；本仓库**不做一键复现**。

```bash
python <book>_sent_align.py                  # 句级对齐 → *_sent_align.json
python reaudit_pair_review_batch.py <book>   # 全量 Qwen 语义审 pair → *_pair_review.json
python reaudit_apply_v2.py <book>            # 用审过的 pair 出 v2：TS→et / ZS→zt
python <book>_cand_build.py                  # gap 候选（et / zt）
python <book>_cand_qwen.py                   # 第一轮（strict quote）
python <book>_gap_recheck_qwen.py            # 第二轮确认
python v4_blue_audit_qwen.py <book>           # 邻近 TS 复核「增补」
python <book>_numcands_sent.py ... <book>_numverify_qwen.py   # 数字候选 → 两轮判
python v4_en_span_qwen.py <book>             # 句级 span
python v4_finalize_items.py <book>           # 自然段 1+1 / 合块 / explanation
python v4_layout_finish.py <book>            # LaTeX → PDF → QA
```

## 已知限制

- **v3 的句级对齐有假配对**（低 sim 也配）→ 曾把漏译当「有对应」；v4 已改全量语义审 pair，旧 v3 结论作废
- 英文原书多为扫描 OCR，有噪点；数字候选假阳性多，必须回原页复核
- 中文电子书偶尔章节错序 / 缺章（《剑桥中华人民共和国史（下）》的第十一、十二章就串过）→ 先核章节对位
- 机翻 T 偶有半译/漏译 → 对齐前先查 T 质量
- 只找文本差异，不评价译文好坏

## 核验状态（坦白）

- **span gate**：`tools/span_gate.py` → 2026-12-23 初查 red 1166 中 **961 过 / 205 fail** → 修 `v4_en_span` + `finalize` 后 **2026-12-24 gate 0 fail（1166/1166）**。见 [span-gate-2026-12-23.md](span-gate-2026-12-23.md)。**重出前必须全过**。

- **分层抽检（2026-12-24，新 seed 20261224）**：gate 修复后 80 条（number 25 · blue 25 · red 30）→ [抽检复核记录-2026-12-24.md](抽检复核记录-2026-12-24.md)：ok 42 / span 4 / bad 9 / maybe 25（red 30：21 ok · 4 span · 5 bad；number 25：21 ok · 4 bad；blue 25：全 maybe）。
- **抽样复核（2026-12-23）**：随机抽 30 条（seed 20261223）→ [抽检复核记录-2026-12-23.md](抽检复核记录-2026-12-23.md)：16 成立 / 8 span 缺陷 / 4 应剔 / 2 存疑。仍不是系统性准确率评测（n=30）。QA 的 `warnings=0 / missing=0 / overfull=0` 只说明**排版**没有溢出/缺字，不说明每条内容都对。
- 抽查可见的已知问题：扫描 OCR 噪点（如《剑桥中国秦汉史》《经济与社会》的英文段）、个别红色补译里混入脚注/引文、个别断句/拼接不自然。
- **V4 已 34/34 完成**（另下一批 8 册）。引用请回原书；发现错误请开 issue。

## 版权与许可

- **代码**（`tools/` 下的 .py 等）：**MIT** → `LICENSE`（该文件只覆盖代码）
- **文字 / 报告 / 对照册 / 整理 / 排版**：**CC BY-NC 4.0** → `LICENSE-CC-BY-NC-4.0.md`
- 两者冲突时以本段为准：根目录 `LICENSE` 的 MIT 只适用于代码，不适用于报告/对照册文字。
- 原书与中译本版权归原作者 / 出版社；本仓库只放**对照引文**，不提供原书全文（早先的全书示例数据已从仓库及历史中删除）

**纠错 / 讨论**：请开 GitHub issue（本仓库已开启 issues）。

### NOTICE · 引文版权

本仓库中的**对照引文**（英文原文、中译文段落、书页截图）版权归原作者及出版社所有，**不因本仓库的 CC BY-NC 4.0 / MIT 许可而改变**。

CC BY-NC 4.0 与 MIT 仅适用于我们自己的原创部分（脚本、整理、标注、版式、说明文字）。
引文仅用于评论、研究与比对（合理使用 / quotation for criticism and research）；如权利人提出要求，我们会删除相关引文。
