# P5.2 / WP03：三条勾稽、离线报告与最小持久接线

日期：2026-10-18，Asia/Shanghai。用户授权在 P5.1 完成后直接继续 P5.2。本包实现离线首链和最小事务/恢复验证；P5.3～P5.6 及 P5 整体质量验收仍开放。

## 实现

`app/rules/equations.py` 注册 R01 资产负债权益、R02 资产组成、R03 负债组成。按冻结的明确时点选择完整输入，复用 P2 `check_equation`；容差保持相对 `0.000001 × max(abs(total), abs(sum(parts)))`，计算 Decimal context 固定，显示舍入不影响规则判断。缺项、歧义和不可比结果带原因，不补零，也不借旧期数值填补。

`app/grounding/claims.py` 核对直接金额的值/单位/量级/主体/口径/期间；派生值只能使用登记的公式版本、角色及完整输入链，并由 P2 重算。引用必须覆盖全部输入源格。`app/diligence/report.py` 从同一结构生成 JSON 和 Markdown，先枚举实际渲染数值再验证绑定，日期/坐标/身份属于单独元数据。额外金额、非法声明身份和省略的声明都会拒绝；代码片段不能隐藏未绑定金额。

报告保留全部章节及状态；首链之外的规则、同业、归因及正式发现均未评估。勾稽异常只能产生待核实观察，不直接形成高风险事实或舞弊结论。`verify_offline_analysis` 用于回读核对规则/期间集合、判断、派生声明及报告的一致性。

## 真实公开样例

[最终首链清单](../review/2026-10-18-p5-first-chain/accepted/manifest.json)、[JSON](../review/2026-10-18-p5-first-chain/accepted/report.json)、[Markdown](../review/2026-10-18-p5-first-chain/accepted/report.md)、[渲染位置清单](../review/2026-10-18-p5-first-chain/accepted/grounding.json)。来源与保留原件见 [P5.1](2026-10-18-p5-foundation.md)。初次开发输出在 `offline/` 保留；最终版补齐主体、币种与文档范围，以上链接为准。

| 项目 | 实测结果 |
|---|---|
| 输入 | AAPL FY2025 公开副本的冻结快照；88 条事实，主体/文档范围明确 |
| 勾稽 | 两个年末 × 三条规则 = 六次判断，均 clear；残差 Decimal exact 为零 |
| 容差 | 资产基数：FY2025 `359241`、FY2024 `364980`；负债基数：`285508`、`308030`；币种基数 USD |
| 数字 | 26 个不同声明、Markdown 中 30 次财务数值出现、未绑定 0；14 个源格引用覆盖全部直接及派生输入 |
| 报告状态 | degraded；未执行的章节有明确状态，候选产物没有最终发布 |
| 费用 | 模型发送尝试 0、供应商回执 0、模型新增费用 0 |

此处数字锚定仅描述首链模板和已登记声明/源格，不宣称后续任意模型文本的报告级覆盖已完成。JSON 内的日期、坐标、scale、版本与财务声明分别有类型。尚无独立复核的真实规则正负 gold；故障改值只用于测试，不计入 P5 规则质量门。

## 原子性与恢复

现有成功入口会自行提交事务，不能先保存领域表再调用它。此次提取共享的锁内成功操作，并新增 `runs.repository.commit_local_step`：校验 owner/fencing、running 状态、参数摘要及无外调/预留后，在同一事务执行短领域写入、步骤成功和事件；本地动作不伪造供应商回执。既有远程成功路径继续使用相同的状态/事件操作。

`diligence.local.execute_local_analysis` 在写事务外用线程执行纯计算，提交时再核对冻结输入、动作版本和真实工作流版本；已提交产物先验证再复用，不重算、不重写。候选状态和最终发布保持独立。原型通过受控内部入口创建线性试验 run，没有新增 HTTP 业务动作、服务器白名单或真实八 State。

试验脚本 `scripts/p5_local_probe.py` 仅在 `p5_local_probe_<随机 UUID>` schema 内创建带 FK/唯一性/不可变约束的原型结果表。它不是完整生产 L4 迁移；未来 WP08 用本次事务接口接入完整领域表。

九项 PG 检查覆盖正常原子提交与复用、插入后真实数据库错误整体回滚、工作流版本/旧 fencing/unknown/取消/外调意图拒绝，以及两个独立进程硬终止窗口：

- 领域结果、步骤和事件 flush 后、commit 前终止：三者全部不存在；自然等到 lease 到期接管，按 W1 重排本地计算，最终各一份。
- commit 后、响应前终止：三者各一份；重试回读原产物，不再次写领域表。

原始结果见[最终逐 case JSON](../review/2026-10-18-p5-first-chain/postgres-final/)及[检查目录](../review/2026-10-18-p5-first-chain/checks/)。测试结束清理自有 schema/连接，不改保护源或 P3 私有数据。本轮只证明候选结果的最小接线；最终报告指针与八 State run 终态原子发布仍属 WP08～10。

## 复现

最终检查为 303 项单元/定向回归及 84 项相关 PostgreSQL 回归通过；补齐范围和输入校验后，9 项新本地接线试验单独复跑通过（属于上述 84 项，不重复累加）。新增检查按基础 52、首链 29、隔离 PG 9 分列。Ruff、格式和 mypy 对新模块/脚本及改动提交边界通过；最终离线 CLI 在禁止任何 TCP 连接时重放，全部产物字节一致。精确命令、退出码、版本和源码摘要见[验证清单](../review/2026-10-18-p5-first-chain/verification.json)，schema 见[版本化目录](../evaluation/p5/schemas/)。

仓库根执行离线首链（无需数据库）：

```powershell
backend/.venv/Scripts/python.exe scripts/p5_analyze_snapshot.py --snapshot backend/tests/fixtures/p5/aapl-2025-snapshot-v1.json --policy docs/evaluation/p5/equation-policy-v1.json --resources docs/evaluation/p5/aapl-2025-resources.json --output backend/var/p5-offline-report
```

在 `backend/` 执行：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p5_foundation.py tests/test_p5_first_chain.py --no-cov
.venv/Scripts/python.exe -m pytest tests/test_p5_local_integration.py -m integration --no-cov
.venv/Scripts/python.exe -m ruff check app/diligence app/rules app/grounding app/runs/repository.py tests/test_p5*.py ../scripts/p5*.py
.venv/Scripts/python.exe -m ruff format --check app/diligence app/rules app/grounding app/runs/repository.py tests/test_p5*.py ../scripts/p5*.py
.venv/Scripts/python.exe -m mypy app/diligence app/rules app/grounding app/runs/repository.py tests/test_p5_foundation.py tests/test_p5_first_chain.py tests/test_p5_local_integration.py
```

PG 试验使用既有开发数据库凭据，只写新建的自有 schema；不输出密钥。完整命令、退出码、源码及产物摘要统一保留在本轮验证清单中。没有 commit、push、部署、生产迁移或付费模型调用。
