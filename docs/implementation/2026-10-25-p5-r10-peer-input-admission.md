# P5 R10 三案真实输入准入

SentinelOne、Okta、CrowdStrike 三案的原生持久摄取、P2 Committer、独立只读快照及负责人回查已完成：**3 个成功作业、9 条主表事实、3 份快照**。本批关闭三案当前年度计算输入缺口，未批准业务同业画像或阈值。

本记录承接[执行准备](2026-10-25-p5-r10-peer-input-preparation.md)和产品版本 `e4439f3`；准备提交为 `cdbf699`。准备记录及其空库摘要保留当时状态，不回写成摄取结果。最终数字由[结果摘要](../review/2026-10-25-p5-r10-peer-admission-evidence/summary.json)、实际作业收据及快照产生。

## 最终有效结果

| 项目 | 实际结果 |
| --- | --- |
| 原件／作业／文档 | 3／3 成功／3；原件字节与登记 SHA-256、持久作业 source_data 逐字一致 |
| 持久解析产物 | 621 表、276,486 源单元格、1,204 文字块、10,431 文本片段 |
| 当前年度主表候选／事实 | 10／9；SentinelOne 同值重复 1，未新增第四条事实 |
| Committer 拒收冲突／缺口／未解析格／替换 | 0／0／0／0 |
| 独立快照／算式通过 | 3／3；毛利等式残差均为 0，Decimal28 与 Fraction 一致 |
| 负责人独立 reader 回查 | 通过；环境指纹前后相同，三份快照及原件逐字一致 |
| 本次新增真实快照检查 | 34 通过／0 失败／0 错误／0 跳过，JUnit 0.288 秒 |
| 复用准备阶段检查 | 35 通过；相关源码、依赖、配置及原件未改变 |
| 模型发送／向量／新增 Gold／业务同业准入 | 0／0／0／0 |

三案均为合并、USD、准确期间 `2025-02-01` 至 `2026-01-31`，来源等级为主表 `statement`。下列金额保留原文单位，不能漏乘倍率；PDF 页码采用文件内页码。

| 案例 | PDF 页码 | 收入原值 | 收入成本原值 | 毛利原值 | USD 倍率 | 独立毛利率精确分数 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| SentinelOne | 87 | 1,001,278 | 259,177 | 742,101 | 1,000 | 742101/1001278 |
| Okta | 153 | 2,919 | 661 | 2,258 | 1,000,000 | 2258/2919 |
| CrowdStrike | 85 | 4,812,005 | 1,218,929 | 3,593,076 | 1,000 | 3593076/4812005 |

源文档、主体、事实与作业的实际 UUID，以及表序号／行／列／坐标和快照摘要分别见三个案例的 `artifacts/<ticker>/ingestion.json`、`snapshot.json` 及[独立算式](../review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/calculation.json)。SentinelOne 收入保留表 109 的先到候选；表 111 的同值候选由 Committer 去重，成本和毛利保留表 111 的来源。未人工补写候选字段，也未将较低来源等级的 MD&A 金额升级为主表。

## 实际身份与隔离

用户在既有工程终端执行启动脚本后，真实 SID `S-1-5-21-209110835-2573414607-402027490-1011` 创建本批目录。负责人核验所有者、DACL 白名单及 257 个登记文件摘要，并独立核验清单自身，共 258 个传输文件；受限凭证逐字校验，维护凭证未复制。

[实际进程观察](../review/2026-10-25-p5-r10-peer-admission-evidence/engineering-start.json)记录了 Python 启动器和实际解释器的同一工程 SID；[执行收据](../review/2026-10-25-p5-r10-peer-admission-evidence/execution-receipt.json)记录本批一次启动退出码 0。真实摄取使用受限 writer，快照使用独立 reader。负责人随后以 SID 尾号 `1003` 运行 `--check-db`，仍通过本批独立 reader 查询，没有借用维护角色摄取或验收。

专用库为 `192.168.100.128:5432/fintrace_p5_r10_peers_76f4cd215851427e`，工程根为 `D:/fintrace-engineering/p5-r10-peer-admission-20261025/execution`，解释器为 `D:/fintrace-engineering/backend/.venv/Scripts/python.exe`。角色及环境指纹见[环境计划](../review/2026-10-25-p5-r10-peer-admission-evidence/environment-plan.json)和 `artifacts/reader-binding.json`。reader 事务只读且无事实 INSERT；两角色没有维护能力。本批网络防护仅允许登记数据库，OCR、嵌入及模型客户端均关闭。

## 验证与复查

34 项新增检查包含 3 份真实快照算式、27 项重新计算摘要后的字段篡改拒绝、3 项指标重复替换拒绝及 1 项工程／reader 批次绑定。篡改覆盖金额、倍率、币种、来源权威度、页码、源格、期间、文件摘要和坐标缺失。Python Ruff、格式检查及新增 PowerShell 收集脚本语法检查通过。产品代码和迁移未改变，本次没有重复运行完整后端测试；35 项预检和前继产品回归仅在其绑定不变的范围复用。

```powershell
# 在仓库根复查，只使用已登记 private reader；不能换库或重做摄取
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r10-peer-admission-evidence/run.py --check-db
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r10-peer-admission-evidence/replay.py --check
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B -m pytest docs/review/2026-10-25-p5-r10-peer-admission-evidence/test_snapshots.py -q --override-ini addopts=''
```

入口及原始证据见[证据 README](../review/2026-10-25-p5-r10-peer-admission-evidence/README.md)。已完成，不再调用 `--run`、启动器或 `prepare.py`。原件、专用库、工程目录和负责人 private 材料保留；Rubrik 的旧批次未改写。并行 P3 等工作树修改继续保留。

## 保留边界

[ADR-0063](../adr/0063-p5-r10-business-cost-and-size-policy-proposal.md)仍为提议。本批没有创建 ReportingProfile 或 ReviewReceipt，没有替用户确认业务／成本／最终控制与经济集团可比性，也没有选择规模带、最少 peers、IQR 参数或阈值。新增业务同业准入及 Gold 均为 0。

三份 M4 目标仍是 AAPL/MSFT/AMZN。本批不替换目标，不关闭 P3/P4、M4/M5 或生产资格。后继按交接处理政策采纳及适用复核，已补齐的原生输入缺口无需重复摄取。
