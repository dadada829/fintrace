# P3 Task 2：统一证据覆盖与真实来源 golden

Task 2 已完成：交付 [evidence-match-v1 契约](../evaluation/p3/evidence-match-v1.md)、
覆盖函数、严格来源/候选 schema、离线入口和公开真实来源 golden。P3 正式业务验收
仍开放；下一项为 Task 3 引用规范冻结。本记录是该阶段交付快照。

| 项目 | 最终结论 | 关键改动与回归 |
|---|---|---|
| Narrative | 大原块可覆盖唯一子引文 | 稳定 HTML 锚点/PDF 页与实际 bbox；拒绝错锚点、错页、错引文和源 hash 漂移 |
| Table | 必须有原格、行标签、期间三项证明 | 表/行/列精确匹配、真实合并跨度；拒绝 intro、缺上下文与 row ±1；PDF 以原页字形补证解析网格丢字 |
| Fact | 完整身份、Decimal 值与原格证明共同校验 | 文档/entity/metric/period/scope/currency/unit/scale/authority；金额即使与 Gold 一致也必须与源格一致；额外引用不能替代另一 Fact |
| Calc | 完整公式、角色/顺序、全部输入及输出校验 | 真实 Apple 双输入增量、平安银行三输入 ROA；缺任一输入则该 Calc 全部必需组失配 |
| 组与来源纪律 | 组内 OR、组间 AND、固定分母与原排名 | 失败/重复不删题或压缩排名；去重不使用 UUID；目录/版本/范围漂移明确 miss；迁移与错标须版本化重放 |
| 公开错标修订 | 保留 v1，发布 v2 与新访问 sidecar | Apple 期间逗号后的空格按原格纠正；原五题身份/值/split 不变，增加两道已见原生 PDF 题；旧 v1 被严格规则拒绝 |

## 最终验证

同一阶段候选，结果来自 [自动汇总](./2026-10-09-p3-task2-evidence-match-evidence/verification.json)
和 [离线覆盖输出](./2026-10-09-p3-task2-evidence-match-evidence/offline-match.json)：

| 检查 | 最终结果 |
|---|---|
| 生产解析/事实抽取/Decimal 重放 | 2/2 已见原始文件 SHA256 核对通过；7/7 公开题完整覆盖，11/11 必需组命中 |
| Task 2 新回归 | 45 通过；0 失败 |
| 覆盖/Gold/协议相关测试 | 164 通过；0 失败、0 跳过；1 条既有 Starlette/httpx 弃用告警 |
| 全量离线单元测试 | 2162 通过；0 失败、0 跳过；105 个 integration 用例按配置排除；1 条同类既有告警 |
| Ruff 检查/格式 | 通过；336 个文件格式一致 |
| mypy | 通过；221 个源码文件无类型错误 |
| 依赖锁检查 | 通过；没有更新依赖锁 |
| 保护基线 | 650/650 文件原始字节未变，包括历史验收/证据、旧公开 Gold、生产引用规范与用户原有改动 |

公开候选来自 `parse_document`、`extract_facts` 和确定性计算，未注入 Gold 值。
Apple HTML 原文件 SHA256 为
`ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f`；
平安银行 PDF 为
`77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1`。
解析器版本绑定当前生产包版本；后续实库 manifest 仍须钉生产实现与完整库存。

## 复跑与边界

项目根目录执行：

```powershell
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-task2-evidence-match-evidence/verify.py
```

探针保存实际命令、退出码、JUnit、原始日志与代码摘要；复跑写入本阶段证据目录，
需要保留已提交快照时应在独立检出中执行。公开构建器只回读已有已见缓存，不下载
新报告、不访问密封正文、不写数据库或消费账本。650 文件基线按交付前字节冻结，
不以移动的 Git HEAD 判定历史完整性。

本次为 Task 2 契约/离线重放完成，`formal_acceptance=false`、
`corpus_binding_verified=false`。没有完成正式 200 题、生产 binding、协议采纳、
BM25 对照、校准或 Holdout 验收；数据库健康与集成测试不在本次离线验证范围。
用户原有 owner 包/来源候选相关改动及 `.zcodeignore` 保持原样，不归入本阶段提交。
