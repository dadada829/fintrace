# P3 Task 3：冻结 quote-norm-v1 引用规范

Task 3 已完成：[引用规范](../evaluation/p3/quote-normalization-v1.md)、机器契约、
schema、实现/字符映射/空白类别摘要及固定样例共同冻结既有 `quote-norm-v1`。
生产 `hydration.py` 与 `ingest/normalize.py` 原字节未变，没有新增 NFC/NFKC、
大小写转换或标点删除。Task 2/3 契约已交付，下一项为 Task 4 split/seal；
正式 P3 业务验收仍开放。本记录是本阶段最终交付快照。

| 项目 | 最终结论 | 关键改动与回归 |
|---|---|---|
| 实现绑定 | 复用生产 normalize_quote → normalize_text 和 quote_hash | 钉三段函数的 LF/UTF-8 SHA256、12 项字符映射、两个正则及 flags、29 个 Unicode 空白 code point；拒绝实现分叉/同版本漂移 |
| 原文与摘要 | raw quote 独立保留；规范化字符串按 UTF-8 SHA256 | 39 条真实目录原文逐字绑定稳定来源；101 条输入/输出/hash/幂等样例全部通过 |
| 财务/Unicode 边界 | 只执行现有显式替换及空白折叠 | 62 条边界变体覆盖全映射/空白类别、金额符号、小数、百分号、全角、组合字符、零宽字符、大小写、BOM 与空串；变体不充当未见原文 |
| 漂移拒绝 | 修改版本、实现、映射、正则、空白类别或 golden 均拒绝 | 重算错误规则自身摘要仍不能通过；重签错误 golden 仍须通过真实原文/行为核验；初次构建器拒绝覆盖 |
| 入口接入 | 离线匹配必须校验冻结引用契约 | 先检查 Gold 访问权限，再校验引用规则；漂移时在读取待评来源/候选前受控失败；成功结果登记 quote contract hash |
| 版本纪律 | 行为变化升规范版本、迁移 Gold/binding 并重建基线 | 代码文本变化也使冻结快照失效；等价重构须显式复核/新 artifact；保留旧 Gold、旧成绩及消费历史 |

## 最终验证

结果来自 [自动汇总](./2026-10-09-p3-task3-quote-contract-evidence/verification.json)、
[引用校验](./2026-10-09-p3-task3-quote-contract-evidence/quote-validation.json)及
[共享覆盖输出](./2026-10-09-p3-task3-quote-contract-evidence/offline-match.json)：

| 检查 | 最终结果 |
|---|---|
| 冻结引用样例 | 101/101 通过；39 条真实原文、62 条边界变体；12 项映射、29 个空白 code point |
| Task 3 新回归 | 121 通过；0 失败 |
| 引用/覆盖/Gold/协议相关测试 | 285 通过；0 失败、0 跳过；1 条既有 Starlette/httpx 弃用告警 |
| 全量离线单元测试 | 2283 通过；0 失败、0 跳过；105 个 integration 用例按配置排除；1 条同类既有告警 |
| Task 2 共享判定 | 7/7 公开题完整覆盖，11/11 必需组命中；新增引用契约校验后结果一致 |
| Ruff 检查/格式 | 通过；339 个文件格式一致 |
| mypy | 通过；222 个源码文件无类型错误 |
| 依赖锁检查 | 通过；未修改依赖锁 |
| 保护基线 | 678/678 文件原始字节未变，包含 Task 2 来源/Gold/历史证据、旧验收、生产规范及用户原有改动 |

三段生产源函数 SHA256、完整规则、golden 原字节与机器契约摘要均在
[引用规范](../evaluation/p3/quote-normalization-v1.md)和
[机器产物](../evaluation/p3/quote-normalization-v1.json)中登记，代码文件摘要在
自动汇总中保留。没有通过重新生成预期值掩盖生产行为变化；初次构建器的独立
新目录输出与已冻结两个文件逐字相同。

## 复跑与边界

项目根目录执行：

```powershell
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-task3-quote-contract-evidence/verify.py
```

探针保存实际命令、退出码、JUnit、日志与代码摘要；需保留已提交证据时在独立
检出复跑。既有 Task 2 阶段记录及输出完整保留，本记录单独保存加入引用 guard
后的结果，不覆写旧成绩。

Task 3 完成不等于协议已采纳、实库 binding 已通过或正式 P3 已验收。没有访问
Holdout 正文/标签、下载新报告、写库、调 BM25、拟合校准器或增加消费事件。
本阶段离线输出 `formal_acceptance=false`，匹配输出 `corpus_binding_verified=false`。
Task 4～7、正式题集与环境/私有隔离核验仍待执行。用户原有 owner 包/来源候选
修改与 `.zcodeignore` 保留，不归入本阶段提交。
