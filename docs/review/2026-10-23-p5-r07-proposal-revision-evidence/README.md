# ADR-0062 修订版 2 的接线与来源依据

日期：2026-10-23。对应[修订后的提案](../../adr/0062-p5-qualified-customer-receivables.md)，状态仍为提议。
本目录只保存修订依据，没有实现新准入或修复产品代码。

## 本轮实际结果

**3 项当前接线边界复现、3 组独立有理数计算、离线逐字重放及 Ruff／格式检查通过。**
模型发送、数据库连接和新运行准入均为 **0**。

| 检查 | 真实结果及修订含义 |
|---|---|
| 阈值先行 | 现有合格 FY2025 输入执行 R07 得到 `policy_unconfigured`，Measure 为 0；新路径须单独规定空阈值保留计算 |
| 段落派生引用 | 已有合格 R12 金额的下层接线探针：组装前派生声明有 1 条来源引用，组装后为 0；须合并引用声明集合 |
| 工程资源异常 | 超过实际冻结事实上限抛出 `ResourceLimitError`，它不是 `InputUnavailableError`；不得按业务未评估吞掉 |
| 分项重叠 | 客户观察的 3 组重叠一致；其他应收有 1 组差异：2023 年 3.3／4.3 billion USD，分别在 FY2023／FY2024 段落 |
| 历史来源 | 已有 5 个客户主选中 4 个取自后续财年的比较披露，不能据此证明当期可得；新目标按本期截止日回顾 |
| 算式与分母 | S5～S7 三组 Fraction 计算与原资料各值在 `1e-24` 天内一致；逐组按实际来源推导依赖为 3／3／6、不同金额输入为 5 |

段落引用探针使用实际已合格 R12 金额，局部构造一个派生声明送入 `prepare_draft`／`assemble_report`，
只验证这两个现有接口的引用行为。**它不是 R07 业务公式、规则评估、新资格输入或已发布报告**，
没有调用持久注册或提交。阈值探针则直接运行现有输入的真实 R07。
资源探针使用冻结上限加一，不改变原资源政策。

**52 个条目是拟定范围的推导值，尚不是新政策的运行成绩**：
五个时点 × 四条时点规则，加四个年度 × 八条期间规则。R07 应有四项，首年缺上年收入，
另外三项是目标比较。未来触发／未评估数量须按实际后继输入运行后记录。

已有原文、原始核对、6 项扫描器检查及其结论复用[上一阶段证据](../2026-10-23-p5-r07-proposal-evidence/README.md)；
本轮校验其 13 份文件摘要，未重跑这 6 项检查。修订探针另冻结所依赖产品文件、资料和清单摘要。
未重跑无关全量业务测试，也未使用新下载或未见内容。

## 复跑

仓库根目录：

```powershell
$env:PYTHONUTF8='1'
backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-r07-proposal-revision-evidence/probe.py --check
```

从 `backend` 运行：

```powershell
.venv/Scripts/python.exe -m ruff check ../docs/review/2026-10-23-p5-r07-proposal-revision-evidence
.venv/Scripts/python.exe -m ruff format --check ../docs/review/2026-10-23-p5-r07-proposal-revision-evidence
```

默认模式只允许首次创建或相同字节，`--check` 校验已有结果。探针禁止网络连接。
详细结果、原始来源范围、独立分数与产品摘要：[evidence.json](evidence.json)。
原始输出：[检查](probe.log)、[离线重放](replay.log)、[Ruff](quality.log)、[格式](format.log)。
本目录逐文件摘要见 [SHA256SUMS.json](SHA256SUMS.json)，清单自身不计入。
