# P3 混合词法独立候选交付

日期：2026-10-20（Asia/Shanghai）。依据：[ADR-0060](../adr/0060-p3-hybrid-lexical-candidate.md)。

**候选工具与分项报告已交付；隔离工程身份下的零模型词法实测和完整前后 guard 已通过。Table BM25 的 MRR/nDCG 改善而完整率不变；正常/失效最终交付链仍未测，默认仍为两通道 ts_rank。**

## 已实现

- `scripts/p3_hybrid_rank_candidate.py`：表格路由至已有 stored-FTS BM25，正文调用当前生产 ts_rank；保留范围、限额及返回值。参数须为 Train 冻结，参考统计须匹配语料/规则/公式。
- 候选清单记录当前源码、依赖锁、公开输入、统计引用及参数摘要；制备成功不等于运行资格通过。
- 零模型词法对照入口分别统计两通道，保留失败分母；after guard 通过后才发布有效测量。
- `compare_chains` 接线接口支持基线/候选 × 正常/受控 rerank 不可用，分别记录两通道、RRF、重排、实际交付、耗时及充分性。调用方需提供冻结环境与依赖；本次未执行真实模型链。
- 受控故障走当前生产异常回落；前十核验、有效前八及入口恢复有回归。混合原始分不共用旧校准，已有校准注册会阻止实验启动。

## 分项报告

| 项目 | 本次结果 | 证据/限制 |
|---|---|---|
| 独立候选制备 | 成功，退出 0 | [candidate.json](../evaluation/p3/hybrid-lexical-candidate-v1/candidate.json)、[制备状态](../evaluation/p3/hybrid-lexical-candidate-v1/preparation.json) |
| 正文 ts_rank | 42 题；complete 24/42（57.14%），Recall 0.5714，MRR 0.3937，nDCG 0.4350 | 与两通道 ts_rank 基线完全相同 |
| 表格 BM25 | 42 题；complete 18/42（42.86%），Recall 0.4286，MRR 0.4286，nDCG 0.4286 | 基线 complete/Recall 相同；基线 MRR 0.3024、nDCG 0.3343 |
| 正常最终交付 | 未运行 | 仍需合格环境及冻结四路输入、适用 rerank 输入/预算 |
| rerank 失效最终交付 | 未运行 | 故障路径单元测试通过；仍缺新混合方案的完整向量候选和实际原文核验结果 |
| 扩大问题集/扩大语料 | 均未运行 | 两个变量分开验证，不能据历史饱和结果推导规模收益 |
| 单元与受影响回归 | **97 项通过，0 未解决失败/跳过** | 21 项候选检查、76 项既有排名/重排/原文核验回归；按测试标识采用最新结果 |
| 静态与格式 | Ruff、格式、mypy 通过 | mypy 检查入口为候选脚本及其测试；沿用项目 scripts 范围配置，不宣称新增业务全量验收 |

两个通道使用同一组 42 个混合检索问题作为分母，并非正文题/表格题各自通过率。完整逐题输出、参考统计与 before/after 快照见[隔离运行 v2 摘要](../evaluation/p3/hybrid-lexical-isolated-environment-v2/run-summary.json)及[SHA-256 清单](../evaluation/p3/hybrid-lexical-isolated-environment-v2/files.sha256.json)。报告确认模型调用 0、Holdout 未读取、数据库快照共享、前后相等、默认未变更且未晋级。

候选 ID：`6b07bc4100ccea0ebeba19a5af651ca85413214d5af674e7eb0026929efe75c5`。完整证据见[清单](../evaluation/p3/hybrid-lexical-candidate-v1/files.sha256.json)。[checks.json](../evaluation/p3/hybrid-lexical-candidate-v1/checks.json)保留 JUnit 原文、过程失败及修正后结果；首轮链报告测试夹具缺少 `gold_id`，补齐真实执行返回结构后候选用例通过，运行代码未为此放宽检查。

## 首轮阻断与复测进展

首轮在主工作树尝试 `--lexical-only`，退出 **2**，旧生产绑定因当前主干跨阶段依赖变化而拒绝，见[历史尝试记录](../evaluation/p3/hybrid-lexical-candidate-v1/lexical-attempt.json)。该代码/依赖不匹配已通过独立隔离副本解决。

隔离候选随后在授权工程身份下实际运行。只读 reader、SSH no-op 和远端助手哈希检查均通过；完整固定元数据快照调用超时 30 秒，故 before/after corpus guard 未完成。准确输出见[隔离环境进度](./2026-10-20-p3-hybrid-isolated-environment.md)及[本次尝试报告](../evaluation/p3/hybrid-lexical-isolated-environment-v1/lexical-attempt-v3.json)。

之后固定助手在同一工程身份下返回合法公开快照，退出码 0、助手 SHA-256 与候选绑定相同。隔离运行 v4 取得 before/after 快照并完成全部 42 个适用 Dev 问题，退出码 0；v3 超时作为历史失败保留。没有更换身份、读取工程用户私钥或放宽 sudo/Docker 权限。

公开 v4 的生产收据绑定旧应用与依赖；当前主干已有非检索模块及依赖锁变化。因此真实运行使用收据兼容隔离副本，没有修改 binding_inputs、candidate_code、corpus_guard 或生产绑定。

旧对照归档缺少完整两路向量候选及新混合输入对应的 rerank 结果，不能仅凭旧 RRF/Top10 反推新链路。以上两条真实链路在报告中均保持 `not_run`；受控故障单元结果不替代它们。

## 复现

仓库根目录，输出目录必须尚不存在：

```powershell
$env:FINTRACE_P3_PUBLIC_RUNTIME = 'public-v4-complete-source-20261011'
$inputs = @(
  '--manifest', 'backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json',
  '--binding', 'backend/var/p3-public-rebuild-v4/binding',
  '--parameters', 'docs/review/2026-10-12-p3-public-rank-evidence/train-selected-parameters.json'
)
backend/.venv/Scripts/python.exe scripts/p3_hybrid_rank_candidate.py @inputs --output backend/var/p3-hybrid-prepared-v1
# 主工作树保留生产绑定拒绝；已完成的 live 词法测量使用收据兼容隔离副本。
backend/.venv/Scripts/python.exe scripts/p3_hybrid_rank_candidate.py @inputs --output backend/var/p3-hybrid-lexical-v1 --lexical-only
```

针对性验证：`pytest backend/tests/test_p3_hybrid_rank_candidate.py backend/tests/test_p3_public_rank_experiment.py backend/tests/test_rag_rerank_stage.py backend/tests/test_rag_hydration.py -m "not integration"`。在 backend 目录对新增脚本和测试运行 Ruff/格式/mypy；从仓库根执行 Ruff 会导致既有路径忽略规则失配。

无新增模型调用、语料/向量重建、私有内容读取或生产默认切换；未 commit、未 push。是否晋级继续以正常/降级最终质量，或质量持平时稳定的性能/费用收益及适用正式门为准。
