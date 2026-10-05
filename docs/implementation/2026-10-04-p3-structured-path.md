# P3 Structured 路径首轮落地记录（2026-10-04）

> 范围：v1.3 方案（[2026-10-04-p3-retrieval-plan.md](./2026-10-04-p3-retrieval-plan.md)，已采纳）实施顺序
> **步骤 1（契约与 ADR 前置）+ 步骤 2（Structured 路径）**。文本四路、RRF、重排、
> hydration 与正式 EvidenceBundle 属后续步骤；`app/rag/` 当前只到"路由决策"为止。

## 交付清单

| 模块 | 内容 |
|---|---|
| `backend/app/rag/models.py` | 查询/路由类型：Intent、RouteChannel、ProbeReason、统一 QueryConstraints（空文档集直接拒绝）、四态数值槽 `NumericSlot`（载体与来源互证） |
| `backend/app/rag/query_analysis.py` | 确定性 Query Analysis：metric_dict 别名扫描、年份/日期/FY 期间解析（year/exact 精度）、scope、比较算子（同比/环比/差值/占比）、意图优先级；LLM 提示只记录不改路由 |
| `backend/app/rag/facts_scope.py` | F-01 文档范围事实查询：`Fact.source_cell_id → table_cells → tables.doc_id` 内连接下推范围，随行带 `documents.file_hash`；排序与 P2 读侧逐键一致 |
| `backend/app/rag/structured.py` | §五 行为矩阵纯函数 `decide_route` + 执行层 `run_structured` + F-02 跨期算子 `compute_growth`（Decimal、期间/币种/单位/口径可比性、零分母不输出） |
| `backend/tests/test_rag_*.py` | 55 个单测：解析、SQL 形状与排序、路由矩阵（歧义/冲突/缺席/未知指标）、载体不变量、LLM 关闭路由不变、装载纪律 |

## 质量门结果（真实运行）

- `ruff check app tests migrations ../scripts`：通过
- `ruff format --check`（新增文件）：8 个文件已格式化
- `mypy`：194 个源文件无问题
- `pytest`（默认集合，integration 按项目约定跳过）：**1680 passed / 95 deselected**，1 个既有
  Starlette DeprecationWarning（与本次改动无关）

## 过程中修掉的一个真 bug

`_base_period` 在问句未写期间时收到 `None` 直接崩溃（"净利润同比增长额是多少"无年份）。
按 §五 应为"基期约束歧义"：返回 None，由探针判 `MISSING_PRIOR`，不猜基期、不抛异常。
回归测试：`test_comparison_without_period_leaves_base_open`。

## 边界与下一步

- 本轮**未**起草 ADR-0029/0030（属步骤 1 后续动作，需走各自拍板流程）：0029 采纳前不实现
  正式 bundle/API；0030 拍板前不动 FTS 迁移；
- 真库集成测试（范围查询实际执行、entity-文档一致性）未写，待 `test_rag_facts_scope_integration.py`
  按项目 integration 模式补；
- `TODO.md` P3-2 复选框未改——该文件正被并行会话修改，避免混提交，登记由其持有方处理。
