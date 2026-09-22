# TODO 5.6 单位继承规则 —— 拍板实测记录（2026-09-22）

- **对象**：[TODO 5.6](../TODO.md)（`tables.unit` / `scale` 实测只有 10/15，缺的是"单位声明不在表的网格里"）
- **为什么必须先实测**：这条规则直接决定 P2 有多少数字能进 `facts`（`facts.unit` / `scale` 是
  **NOT NULL**）。规则定错 = 要么大量事实进不去，要么带着错误的量级进事实层。
- **探针**：`scripts/p1_unit_inherit_probe.py`（一次性合并版，未入库；`backend/var/` 被 gitignore，
  样本需先 `python scripts/p1_fetch_samples.py`）
- **样本**：10 份真实 SEC 申报（`var/samples/html/` 5 份 + `var/samples/html-new/` 5 份），
  **1862 张表 / 102 张三大表**（资产负债表 / 利润表 / 现金流量表）
- **口径**：全部复用生产实现（`parse_html_filing` + `_UNIT_PATTERNS` + `detect_unit_scale`），
  探针不另写识别逻辑 —— 否则测出来的不是生产行为

## 0. 一句话结论

**采用"三级 + 两道闸门"**：表自有单位优先且永不被覆盖 → 否则取阅读顺序上**向前最近**的
单位声明（带句式过滤与位置优先两道闸门）→ 仍无则留 `None`。
**明确否决"文档级默认单位"**：它的覆盖率看着最高（1836/1862），但会把 **256 张本来有正确
自有单位的表**盖成文档首个声明（jpm 一家占 25 张 billion↔million 混淆）。

## 1. 覆盖率：四条规则（10 份样本 × 1862 表 / 102 三大表）

| 规则 | 含义 | 全部表 | 三大表 |
|---|---|---:|---:|
| **R0 现状** | 只认表内 hint 行（`_enrich_table` 的 `grid[:header_rows+2]`） | 547/1862（29.4%） | 68/102（66.7%） |
| **R1** | R0 + 阅读顺序上向前最近的单位声明 | **1772/1862（95.2%）** | **102/102（100%）** |
| **R1 + 闸门** | R1 + 闸门 A（句式过滤）+ 闸门 B（位置最早） | 1669/1862（89.6%） | **102/102（100%）** |
| **R2 文档级** | R0 + 文档首个单位声明（"一份年报只声明一次"） | 1836/1862（98.6%） | 102/102（100%） |

逐样本（R0 → R1）：

| 样本 | 表 | 三大表 | R0 | R1 | R0(三) | R1(三) |
|---|---:|---:|---:|---:|---:|---:|
| aapl-10k | 62 | 3 | 2 | 50 | 0 | 3 |
| baba-20f | 84 | 15 | 58 | 78 | 15 | 15 |
| jpm-10k | 679 | 28 | 248 | 674 | 27 | 28 |
| msft-10k | 83 | 5 | 56 | 77 | 5 | 5 |
| tsla-10k | 86 | 5 | 10 | 76 | 1 | 5 |
| amzn-10k | 92 | 6 | 0 | 82 | 0 | 6 |
| gs-10k | 493 | 6 | 90 | 478 | 2 | 6 |
| jd-20f | 102 | 18 | 72 | 98 | 18 | 18 |
| ko-10k | 117 | 10 | 4 | 101 | 0 | 10 |
| nvda-10k | 64 | 6 | 7 | 58 | 0 | 6 |

**读法**：R0 现状在 aapl（2/62）、amzn（0/92）、ko（4/117）、nvda（7/64）上几乎全空 ——
这些公司的单位声明不在表格网格里。R1 对所有 10 份样本都把三大表补到满。

## 2. 精度：唯一可量的信号是"冲突"（36 处）

冲突 = 表格**自己**识别到的单位 ≠ 向前最近的声明。这是唯一有 ground truth 的子集
（1862 张表里只有 547 张有自有单位），所以它同时是 R1 的精度信号。

| 来源 | 处数 | 判定 |
|---|---:|---|
| 前一张表自有单位（`table_own`） | **30** | **真·section 换量级**，不是误判。jpm 一家 25 处（billion ↔ million 各表反复切），baba 2、gs 2、ko 1 |
| 文本块声明（`text_block`） | 6 | 5 处是**正文叙述被误当单位声明**，1 处是真声明 |

被误当单位声明的原文（这 5 句决定了闸门 A 必须有）：

```
Microsoft is expanding how billions of people globally access and play video games...
Our products contain thousands of parts purchased globally from hundreds of suppliers...
Net investment in sales-type leases, which is the sum of the present value of the future...
Leveraging extensive operational scenarios and comprehensive ...（jd-20f）
Our AI technology leadership is reinforced by our large and expanding ecosystem...
```

第 6 处 `(in billions)` 是真的单位声明，与表自有 million 的差异是 jpm 的 section 差异。

**由此得到的两条闸门**（实现时就照这个写）：

- **闸门 A（句式过滤）**：单位词前面必须紧跟引导词（`in` / `dollars in` / `per` / `$` /
  `USD` / `RMB`），否则视为正文叙述、不作为声明来源。实测挡掉 **18 处**正文叙述。
- **闸门 B（位置优先）**：一段文本里有多个单位词时取**在文本中出现位置最早**的那个。
  针对的是 Apple 这类固定句式 —— `(In millions, except number of shares, which are reflected
  in thousands, and per-share amounts)`：数字单位是 **millions**（只有股数与每股金额是
  thousands），而 `_UNIT_PATTERNS` 按元组顺序返回第一个命中（`\bthousands\b` 排在
  `\bmillions\b` 前面）→ 判成 `thousand`，**差 1000 倍**。实测文本块声明里这类
  "模式顺序 vs 位置最早"不一致的有 **5 处，其中 4 处是 Apple 这一句式**。

## 3. 为什么否决"文档级默认单位"（TODO 5.6 里那条原始提议）

覆盖率看着最好（1836/1862），但代价可量化：

- **R2 会把 256 张本来有正确自有单位的表盖成文档首个声明**（R1 的对应数字是 **0**，因为
  表自有单位永远赢）。jpm 一家就占 25 张：它同时有 billion 与 million 两种 section。
- 覆盖面是用**错的单位**换来的，而 `facts` 层的 `scope × period_type × unit` 三元组对
  "量级错"没有任何自愈能力 —— 1000 倍的错会一路流进报告。

→ 所以"向前最近"里的"最近"必须是**阅读顺序上的最近**，且**表自己识别到的单位会往前传**
（它比空口白话更具体，同时自动处理 section 切换）。

## 4. 顺带实测到的两件与实现有关的事实

1. **`blocks` 的 TABLE 块与 `tables` 不是 1:1**：`blocks` 对每个 `<table>` 都发一个 TABLE 块，
   而 `tables_from` 会把不满 `MIN_ROWS` / `MIN_COLS` 的表过滤掉 ——
   **jd-20f 是 618 块 / 102 张表（缺 516 个）**，baba 85/84、msft 85/83。
   结论：任何"第 k 个 TABLE 块 = 第 k 张表"的假设都是错的；正确键是
   `TableData.ordinal`（过滤**前**的原始 `<table>` 序号，与 TABLE 块下标一一对应）。
   实现继承规则、以及 P3 chunker 用 blocks 定位表时都要照这个来。
2. **表内 hint 行的多单位词影响面很小**：1862 张表里只有 4 张的 hint 含多个单位词，
   其中 1 张判定会变（jpm 的 `(in billions, except where otherwise noted) … Total net revenue
   (in millions)(a)`）。但**文本块**侧的影响面是全量（5/205 处声明）——
   所以闸门 B 的价值主要在继承来源那一侧。

## 5. 待实现时定 / 本记录的边界

- **闸门 A 的引导词清单是初版**：只含英文形态（`in` / `dollars in` / `per` / `$` / `USD` / `RMB`）。
  A 股中文形态（`单位：人民币千元`、`人民币百万元`、`单位：万元`）**未测** —— 随 TODO 5.1
  的 A 股样本复测一起补，补完再定稿闸门。
- **`currency` 本次不纳入继承**：只建议继承 `unit` / `scale`。币种误判（USD↔CNY）的后果
  与量级不同且更难看，且实测里"只有币种没有单位"的声明并不少（baba / jd 的首个声明就是），
  需要单独一轮实测再决定。
- **继承范围是全文档阅读序，未按 title 层级切分**：30 处"表自有 vs 前一张表自有"的差异说明
  切换信号已经由"前一张表自有单位"自动传播，暂不需要 section 边界。若后续出现
  "隔着一张无单位表仍粘着上一个 section 的单位"的实例，再引入 title 层级边界。
- **覆盖率 100% ≠ 正确率**：可量的精度信号只有那 36 处冲突（有 ground truth 的子集）。
  剩余 1225 张靠继承拿到单位的表没有独立真值 —— 真正的验收在 P2：
  与 XBRL / 官方数字反算量级（`facts.exact match ≥97%` 那条）。

## 6. 复现

```bash
cd <repo root>
backend/.venv/Scripts/python.exe scripts/p1_unit_inherit_probe.py     # 决策依据（本记录 §1~§4 的数字）
backend/.venv/Scripts/python.exe scripts/p1_unit_inherit_verify.py    # 生产路径复核（实现后应为 1669/102）
# 明细落盘：backend/var/samples/unit-inherit-probe.json
```

> 两个探针脚本**未入库**（与 `p1_*` 家族同样可以提交，等用户点头）。
> 本记录按"拍板前先实测"的约定写：上面的每个数字都来自上述命令的真实输出。

## 7. 实现记录（2026-09-22 当日，规则未变）

**落地**：

| 位置 | 内容 |
|---|---|
| `backend/app/ingest/unit_inherit.py`（新） | `apply_unit_inheritance(tables, blocks)`：阅读顺序单趟扫描，`TableData.ordinal` 对齐 TABLE 块；表自有永不被覆盖；返回被补上的表数；幂等 |
| `backend/app/ingest/normalize.py` | 新增 `detect_unit_declaration(text) -> (label, scale, kind)`：闸门 A + 闸门 B，与 `detect_unit_scale` 的差别（模式表顺序 vs 位置优先）写进 docstring |
| `backend/app/ingest/parser.py` | 两条路径在 `_enrich_table` 之后调用 `apply_unit_inheritance`（HTML 用 `blocks`，PDF 用 `result.blocks`；PDF 的 ordinal 文档级连续，对齐同样成立） |
| `backend/tests/test_ingest_unit_inherit.py`（新，24 条） | 闸门 / 优先级 / fail-closed / 不继承币种 / 页眉页脚不当来源 / 孤立表块不位移 / 幂等 + HTML 与 PDF 两条生产路径的接线 |
| `backend/tests/test_ingest_normalize.py` | +2 条（见下） |

**生产复核**（同进程关掉继承做基线，其余路径一致）：基线 **547/1862 与三大表 68/102**
→ 继承后 **1669/1862 与 102/102**，与本记录 §1 逐项一致。

**质量门**：`python scripts/dev.py check` 全绿 —— **567 passed**（较改动前 540 +27）、
**覆盖率 90.16%**（3490 stmts，阈值 89）、集成 **34 passed**、ruff + mypy 干净。

**三条新断言都用变异测试证明会红**（否则又是空转的门）：

| 变异 | 结果 |
|---|---|
| 把 `billion` 的 scale 改回 `1_000_000` | 3 条红（含全表配套测试） |
| 把闸门 B 退回"模式表顺序"（用 `detect_unit_scale`） | 2 条红（Apple 句式 + prose 不当来源） |
| 把 ordinal 对齐换成"第 k 块配第 k 张表" | 1 条红（`test_filtered_table_does_not_shift_alignment`） |

> 过程中有一个**写错方向的教训**：第一版对齐测试把声明放在孤儿块**之前**，
> 结果两种对齐给出同样结果、变异测不出来（exit=0）。改成"声明在孤儿块**之后**"才真正
> 区分两者 —— 这一条也说明"测试通过"不等于"测试会红"。

### 7.1 顺带修掉的既存 bug（比本条规则本身更贵）

`_UNIT_PATTERNS` 里 `\bbillions\b` 的 scale 写成 **1_000_000**（标签说 billion、
量级是百万，**差 1000 倍**）。10 份样本里 **88 张表**命中（GS / AMZN / JPM 的
"in billions" 段），且继承会把错误的 scale 一起传下去。

它存活的原因很具体：既有的三条单位测试只断言了 **million / thousand / 中文**，
从来没有任何一条覆盖 **billions**。已修为 `1_000_000_000`，并补一条
**全表配套**测试 `test_unit_labels_and_scales_are_paired`（逐个 label↔scale 断言），
外加一条 `test_billions_is_not_millions` 单独钉价格最贵的这个。

### 7.2 与决策记录的偏差（一处，主动记下）

闸门 A 的引导词**加了中文形态**（`单位：` / `人民币` / `美元` / `港元`），
这是本记录 §5 "待实现时定"清单上的开放项，实现时提前做了：中文引导词缺失会让
A 股段落的继承整体失效（`单位：人民币千元` 会被判成 prose）。
**它尚未在真实 A 股样本上验证** —— 不影响已实测的 10 份英文样本的任何数字
（中文引导词在英文文本上不可能命中），TODO 5.1 的 A 股复测要连它一起复核。
