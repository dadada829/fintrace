# P3 步骤 8 记录（2026-10-05）：Evidence Evaluation + `/retrieve`

> 范围：v1.3 方案（[P3 实施方案](./2026-10-04-p3-retrieval-plan.md)，已采纳）实施顺序
> **步骤 8**——[ADR-0029](../adr/0029-p3-evidence-bundle-contract.md) §1~§6 / 方案 §十六：
> 从 hydration 产物组装 EvidenceBundle（带类型证据 + 多 locator + 数值槽）、
> 四态充分性 × 三态检索健康双状态轴与 12 格组合表、按实际评分路径的充分性
> 校准，以及 `POST /retrieve`（ADR-0002 信封 + ADR-0006 错误码 + ADR-0013
> 子预算）。这是工程线（步骤 1~8）的最后一步。
>
> 前置：步骤 7 Hydration 本体（[hydration 记录](./2026-10-05-p3-hydration-step.md)）
> 与 HTML 源锚点前置（[锚点记录](./2026-10-05-p3-html-anchor-landing.md)）已先行落地。
> 承接自 [2026-10-05 交接](./2026-10-05-p3-handoff.md) §6 第 1 项。

## 交付清单

| 产物 | 内容 |
|---|---|
| `app/rag/evaluation.py` | Bundle 契约类型（EvidenceItem/AnswerSlot/Requirement/ChannelDiagnostic/RankingRecord/EvidenceBundle）+ `evaluate()` 纯函数判定层 + `ScoreCalibration`/`CalibrationRegistry` + 12 格组合表 |
| `app/api/schemas/retrieve.py` | `RetrieveRequest`（范围必填、manifest 版本钉死）与 Bundle 响应 schema + `bundle_to_model` 转换（Decimal → 十进制字符串） |
| `app/api/routers/retrieve.py` | `POST /retrieve` 编排：参数校验 → 文档存在性 → 结构化探针 → 按路由分流（直连事实 / 四路+RRF+同次 rerank）→ 水合 → `evaluate` → 12 格出口；`main.py` 注册 |
| `tests/test_rag_evaluation.py` | 56 单测（不连库）：类型不变量、12 格 golden、校准门、四态判定、JSON 契约 golden |
| `tests/test_p3_retrieve_api.py` | 13 端点测试（假依赖替身编排层，真实 guard/evaluate/信封）：422 参数/范围、200 事实/未校准/校准/歧义、502 契约不兼容、503 全通道不可用 |
| 小改动（向后兼容） | `rag/models.py`：`StructuredOutcome.input_facts`（calc 全输入视图）；`rag/structured.py`：装载透传；`rag/fanout.py`：`ChannelRun.requested`（缺额诊断） |

## 契约落点（ADR-0029 §1~§6）

```text
判定优先级（冻结，方案 §十六）：
  ① 必需身份歧义（CLARIFY 歧义族）      → ambiguous（列候选，不选数值）
  ② 身份已定的已知结构化冲突            → conflicting（不填 answer_slots）
      · fact vs fact（同口径身份，unit/scale 还原量纲后超 P2 容差 1e-6）
      · fact vs P2 持久化权威校验（xbrl_agreement == "mismatch"）
  ③ 全部必需子需求                      → sufficient / insufficient
       · fact/calc/table_cell 三种合法配对才进 answer_slots
       · 概率子需求（文本支撑 / table fallback 数值）必须过**实际评分路径**
         的校准门；无校准 = score_uncalibrated → insufficient
充分性 × 检索健康 = 12 格：normal/degraded × 四态全部合法 200；
failed × sufficient 非法（组装直接拒绝）；failed × 其余 = 仅失败诊断
```

- **Bundle 字段**：按 §1 字段表落地；`route` / `probe_reason` 为可观测补充；
  `manifest_ref` 携带 parser_version 绑定方式，`evaluation_schema_ref`
  标注独立评测 schema 未冻结（阈值/覆盖函数不由本模块定义）。
- **数值载体不变量**：`EvidenceItem.__post_init__` / `AnswerSlot.__post_init__`
  强制互证——narrative 带任何数值/坐标即拒；fact 必须 tier=committed_fact +
  fact_id；calc 必须公式 + 全部输入 fact_id（来源片段 = 全部输入的来源）；
  table row 绑答案格必须带 `numeric_cell_locator` 与 `value_num`；intro 恒无值。
- **答案格选择（table fallback）**：确定性规则——只取读到 `value_num` 的格，
  请求带期间窗时按列头年份过滤，恰好一格才成槽；零格/多格 → 缺口 +
  `numeric_cell_ambiguous`，不替调用方选期间。
- **评分路径**：`actual_scoring_path` 区分 rerank / rrf / lexical-only /
  vector-only / none；`item_path_score` 按路径取分（vector 是距离、越低越好，
  其余越高越好），阈值不跨标度套用。`CalibrationRegistry` **默认空表**——
  冻结 train/dev 前，一切概率证据诚实返回 `score_uncalibrated`。
- **API 出口**（ADR-0029 §6）：参数/显式文档解析失败 → `SYS_1001`/422；
  `embedding_model_mismatch` → `EMBEDDING_ERROR`/502 不可重试（不靠词法回退
  伪装兼容）；实际跑了的通道全失败 → 含词法 `INF_2001`/503、仅向量
  `INF_2007`/503；`insufficient/conflicting/ambiguous` 均为 200 合法结果；
  rerank 未配置按 RRF 序降级并标记 `rerank_unconfigured`（不静默）。

## 实现期定稿的边界（需用户知晓）

1. **`parser_version` 绑定方式**：`documents` 表不存解析器版本（F-05）。
   请求可经 `manifest.parser_version` 显式钉死；省略时端点按**应用版本**
   绑定并在 bundle 留 warning —— 保守方向（多判不同、不少判相同），非
   静默猜测。P1 解析器版本字段落地后应改显式传入。
2. **fact vs table cell 冲突未实现**：判定它需要行标签 → metric identity 的
   确定性映射，当前不存在；硬编码匹配违反"宁可缺失，不可猜错"。ADR-0029
   §5 第一版三类冲突中落地两类（fact vs fact、fact vs P2 持久化校验）。
3. **评分阈值不在代码里**：空校准表是 ADR 要求的强制点；阈值随 200 条 gold
   冻结 train/dev 后由评测管线 `register_calibration` 登记（配置版本子集
   匹配，防换模型/参数后旧校准误用）。
4. **ARCHITECTURE §7.2 / ROADMAP 同步**：ADR-0029 采纳后动作第 6 条要求
   更新示例与表述——属项目文档，未代写，待用户点名。

## 验证结果（真实运行）

- 单测：**56 passed**（`tests/test_rag_evaluation.py`）；端点：**13 passed**
  （`tests/test_p3_retrieve_api.py`）
- 全量单测：**1854 passed / 1 failed**；唯一失败
  `test_p2_core_gold_v5.py::test_v5_snapshot_hashes_and_input_byte_bindings_are_complete`
  为并行会话 P2 v5 对在途金标准文件的字节绑定（失败输出为文件 hash 不符），
  与本步骤无关、未代修（与交接文档记录一致）
- 集成测试默认 `-m "not integration"` 不跑（库不可达时 SKIP 退出 0，
  跳过不等于通过）；本步骤未新增集成测试
- 质量门：`ruff check` / `ruff format --check` 全过；`mypy` 218 文件无问题
- 回归：受影响 rag 域 **224 passed**（既有 168 + 新增 56）

## 边界与下一步

- **200 条 gold 标注线仍未启动**（split/指南 → 冻结 train/dev → holdout 一次
  揭榜）：不启动它 Acceptance 无法关闭；校准阈值、Recall@8 门等全部等它。
- `failed+sufficient` 已在组栈层拦截（`evaluate` 直接 ValueError），端点
  `bundle_exit` 非 SUCCESS 时走受控失败信封，纵深两道。
- Lexical baseline / 消融（§十九）需 gold 冻结后在 train/dev 上进行。
- P2 v5 正式关闭（并行会话负责）是 P3 Acceptance Complete 的显式前置。
