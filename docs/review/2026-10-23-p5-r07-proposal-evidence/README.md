# R07 客户应收准入提案：来源与当前契约证据

日期：2026-10-23。对应 [ADR-0062 提议稿](../../adr/0062-p5-qualified-customer-receivables.md)。
本目录证明来源形态和现有限制，未实施新资格、选择器或产品规则。

## 最终结果

对四份已曝光 Amazon FY2022～FY2025 原件校验原件摘要、既有复核资料及完整段落锚点，
检查包括小型布局表在内的 **368 张 HTML 表**。应收相关行 **12 条**，直接客户／贸易应收行 **0 条**。
12 条分别为各期现金流汇总应收、资产负债表混合应收及混合应收中的受限现金；
汇总行的 XBRL 应收标签不能证明客户分项口径。

四个完整段落共 **56 个数字：32 个金额、24 个日期**。其中客户应收观察 **8 项**，
对应 **5 个年末**，已有资料指定 5 项主选与 3 项重叠佐证。
金额及日期位置见 [customer-date-map.json](customer-date-map.json)；它是提案映射，**不是运行资格**。
其余 24 项金额仍须在未来完整段落资格中核验，不能只挑客户金额送入报告。

| 原件 | HTML 表数 | 完整段落金额／日期数字数 | 原文客户余额（billion USD，按所列年度顺序） |
|---|---:|---:|---|
| Amazon FY2022 | 92 | 6／3 | 2021／2022：20.2／26.6 |
| Amazon FY2023 | 93 | 10／7 | 2022／2023：26.6／34.1 |
| Amazon FY2024 | 91 | 8／7 | 2023／2024：34.1／34.3 |
| Amazon FY2025 | 92 | 8／7 | 2024／2025：34.3／40.4 |

使用既有登记副本的只读账户实际回查 FY2025 的文档摘要、完整段落、真实块和唯一文本切片。
连接数据库／角色／只读状态均与登记匹配；凭证没有写入本目录。
[actual-source.json](actual-source.json) 保存真实来源身份、完整引用和所在切片，
不是新增产品快照或 P2 事实。

当前契约的三项限制均被实际复现：[contract-proof.json](contract-proof.json)。
表格事实拒绝段落来源；补齐金额、数字及摘要后，普通年末金额仍因缺少有效披露期间资格而被拒绝；
已有合格 R12 段落金额虽在来源账册内，仍无法被表格指标选择器选中。
探针临时金额 ID 明确为 proposal-only，未提交、未注册或冒充真实库内事实。

**6 项扫描器检查通过**，覆盖四段原文的全数字重放，以及新增未知数字、移除货币符号、
无效日期、客户重叠值冲突和客户限定词变化的拒绝。
实际只读核对、离线逐字重放、Ruff 检查和格式检查均通过。
这些是证据探针检查，不是尚未实施的 ADR-0062 产品验收。
模型发送、源库写入、新运行准入均为 **0**；生产仍关闭。

## 复跑与原始证据

仓库根目录、现有后端虚拟环境；`--check` 不连接数据库：

```powershell
$env:PYTHONUTF8='1'
backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-r07-proposal-evidence/probe.py --check
```

定向检查及质量检查从 `backend` 目录运行：

```powershell
.venv/Scripts/python.exe -m pytest ../docs/review/2026-10-23-p5-r07-proposal-evidence/test_probe.py -q --override-ini addopts=
.venv/Scripts/python.exe -m ruff check ../docs/review/2026-10-23-p5-r07-proposal-evidence
.venv/Scripts/python.exe -m ruff format --check ../docs/review/2026-10-23-p5-r07-proposal-evidence
```

`probe.py --build` 另外需要本机已有登记只读副本及私有凭证；只回查 FY2025，不下载原件。
输出仅允许首次创建或相同字节，拒绝覆盖变化的证据。
`--check` 仍需四份已曝光原件本地缓存及既有复核资料，不能将其称为脱离来源的独立重建。
扫描器面向这四份已核对原文的明确英文金额／日期语法，未验证任意财报或其他语法。

原始输出：[实际只读核对](source-check.log)、[离线重放](offline-replay.log)、
[6 项检查](tests.log)、[Ruff](quality.log)、[格式](format.log)。
详细表格和数字：[table-census.json](table-census.json)；机器汇总：[summary.json](summary.json)。
本目录逐文件摘要见 [SHA256SUMS.json](SHA256SUMS.json)，清单本身不计入。

已有独立标签、旧报告、旧签核、阈值和 17 项原开发目标周转缺口保持；
本阶段没有读取未见内容，也没有重新请求已有人工标签。
