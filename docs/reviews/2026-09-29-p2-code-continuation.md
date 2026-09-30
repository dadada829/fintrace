# 2026-09-29 P2 代码续做与真实样本复核

## 本轮结论

本轮继续补齐 PDF 期间/标签处理、A 股报告获取与评测工具，并用 20 份 A 股年报、6 份（3 家公司 × Q1/Q3）真实季度报告和一份港股年报复核。**工程质量门通过；P2 整体退出标准仍未关闭。** Sina 对照中的 `no_data` 没有计入准确率通过，未解释的差异也保留为差异。

正文中的质量门与样本数字保留为代码修复前的运行快照；修复后的测试验收与探针结果记录在《2026-09-29 P2 续做批次未提交代码审查》的“测试验收”一节。

## 代码变化

- 中文 `YYYY年M-M月` 表头生成精确起止期间；显式 `YYYY年度` 年报列补全年初至年末的发生额期间。
- 修复年报金额列右侧期间头映射、横向拆开的科目/EPS 标签拼接和净利润主体范围继承。
- PDF 质量闸门允许拆行标签及每股单位；季度表中所选季度列之后拼接的累计值不再误阻断季度值。
- PDF 报表标题和优先页探针增加英文报表标题识别。英文标题限定在页面顶部 20%；中文标题允许全页精确匹配，以兼容 A 股版式并避开目录中的长标题行。
- A 股下载器支持按年获取 CNINFO 正式年报，并支持 Q1/Q3 报告；比对脚本能处理年度及季度样本，另增加 mismatch 源格回读工具。
- 港股 PDF 表格可识别 `$m`、HKD/HK$/USD 等币种与 million/billion 数量级；只有报告中存在唯一、明确的报告级币种声明时才将裸 `$` 解释为该币种，多币种或歧义表头不猜币种。
- PDF 页面几何期间识别支持裸英文年份，并在数值区定位时排除年份单元格，避免 `$m` 等单位说明被年份误切断、附注编号错映射到比较期间。
- 金额舍入校验按源报告显示精度设置容差。

## 20 份 A 股年度报告

从巨潮资讯网下载 10 家公司的 2023、2024 年正式年报 PDF，共 20 份；每份 PDF 旁保存来源 URL 和 SHA256 sidecar。最终标题识别下，生产路径报表页探针共选出 **1,894 个候选、3,865 个缺口**：

| 证券代码 | 2023 候选/缺口 | 2024 候选/缺口 |
|---|---:|---:|
| 000001 | 104 / 260 | 104 / 261 |
| 000333 | 10 / 102 | 10 / 97 |
| 000858 | 120 / 280 | 34 / 105 |
| 002594 | 68 / 97 | 64 / 90 |
| 300750 | 126 / 233 | 34 / 73 |
| 600031 | 174 / 404 | 174 / 296 |
| 600036 | 50 / 153 | 48 / 189 |
| 600276 | 131 / 195 | 118 / 336 |
| 600519 | 160 / 146 | 162 / 147 |
| 601318 | 111 / 206 | 92 / 195 |

以新浪数据作辅助比对的 1,623 个候选身份和 69,574 个规范化观察值，裁决为 **495 match、13 mismatch、1,115 no_data**。`no_data` 原因分为 649 条没有同口径独立来源、466 条缺完整主体范围/币种/精确期间；前一组又分为 479 条仅有相反主体范围观察、170 条没有同期间观察。以上均不能把 `no_data` 计作通过；新浪是辅助参考，不是交易所/巨潮官方结构化事实校验。

主要科目集合（`total_revenue`、`total_operating_revenue`、`net_income`、`net_income_attributable_parent`、`total_assets`、`cfo_operating`）共 192 个身份：**88 match、4 mismatch、100 no_data**。在仅有可比值的 92 个身份中，原始精确匹配率为 88/92 = **95.65%**。其中三一重工 2023 年的 3 个主要科目差异可在其 2024 年报比较列复核为重述值；按后续报告的重述值重新归类后为 91/92 = **98.91%**。这只是 Sina 可比子集的诊断结果：样本覆盖不完整、100 个身份仍无数据；3 个 2023 年重述差异复核后，主要科目还有 1 个 mismatch 未解释，另有 3 个不在该主要科目集合中的 2024 年指标差异未解释，故**不能据此关闭“20 份年报主要科目 exact match ≥97%”退出项**。

13 个 mismatch 中 9 个来自三一重工 2023 年数据，均与 2024 年报比较列的重述值一致；另 4 个来自三一重工 2024 年，涉及 `minority_interest`、`net_income_attributable_parent`、`basic_eps`、`diluted_eps`，源行/源格已回读，差异仍未解释并继续按 mismatch 处理。

## A 股官方结构化数据源探查

检查了[巨潮上市公司快照页](https://www.cninfo.com.cn/new/snapshot/companyDetailCn?code=300502)：页面列有营业收入、利润表、资产负债表和现金流量表；巨潮说明其数据来自上市公司提供的临时公告和定期报告，并提示该类内容仅限非商业目的浏览/下载。[CNINFO 数据服务平台](https://webapi.cninfo.com.cn/n)另列有数据 API 文档与登录/注册入口。

从快照页前端脚本确认其财务报表请求路由后，对平安银行公开 JSONP 接口做了实际请求：

```text
GET https://www.cninfo.com.cn/data/yellowpages/singleStockData?scode=000001&sign=&type=1&mergerMark=financeData&jsonpCallback=probe
HTTP 200；响应 4,409 字符；返回财年 2008–2017；不含 2023 或 2024。
```

因此该公开快照端点不能用于本批 2023/2024 年报的结构化交叉核验；数据服务平台 API 的当前可用权限、数据范围及接入方式也尚未验证。没有把过期快照当成当前报告金标准，**A 股官方结构化来源验收项继续开放**。

## 真实季度报告

本轮在平安银行原有样本上新增贵州茅台、宁德时代的 2024 Q1/Q3 正式报告；6 份报告 sidecar 均保存来源 URL 与 SHA256。优先页探针结果：

| 报告 | 探针候选/缺口 | 可比身份 | match | mismatch | no_data |
|---|---:|---:|---:|---:|---:|
| 平安银行 2024 Q1 | 116 / 211 | 60 | 50 | 0 | 10 |
| 平安银行 2024 Q3 | 88 / 183 | 58 | 28 | 0 | 30 |
| 贵州茅台 2024 Q1 | 88 / 85 | 84 | 39 | 0 | 45 |
| 贵州茅台 2024 Q3 | 88 / 86 | 84 | 41 | 0 | 43 |
| 宁德时代 2024 Q1 | 0 / 18 | 0 | 0 | 0 | 0 |
| 宁德时代 2024 Q3 | 0 / 10 | 0 | 0 | 0 | 0 |
| 合计 | **380 / 593** | **286** | **158** | **0** | **128** |

128 条可比身份中的 `no_data` 有 46 条没有同期间观察值、82 条缺完整口径/币种/精确日期，均未计为通过。平安银行 Q3 期间为 2024-07-01 至 2024-09-30，EPS 拆行后 basic/diluted EPS 分别为 0.71/0.73，Q1 为 0.66/0.65；这两个结论只适用于平安银行样本。

扩样暴露出不能用上述总匹配数代表季度抽取准确率：

- 贵州茅台两个报告都抽出 88 个事实候选，但利润表/现金流量表期间只保留成 `2024年` / `2023年`，候选期间因此被降成年度 `12-31`、缺少起始日。官方 PDF 实际写明 Q1 比较列为“2024 年第一季度 / 2023 年第一季度”，Q3 为“2024 年前三季度（1-9 月）/ 2023 年前三季度（1-9 月）”。Sina 核对中的 match 全是资产负债表时点值；主要发生额、净利润、EPS 与经营现金流均因期间不精确落入 `no_data`。报告 EPS 源值 Q1 为 19.16，Q3 为 48.42，但当前生产候选日期错误，不能作为匹配通过。
- 宁德时代两个报告均为 **0 个事实候选**。Q1 的主表有明确 `2024 年 03 月 31 日` 资产负债表和 `本期发生额 / 上期发生额` 利润表、现金流量表；期间头未映射到数值列后，18 个缺口中 5 个报告为“未识别出期间”，其余 13 个报表期间类型未经验证。Q3 同类期间缺口为 10 条。该样本是生产路径的真实覆盖失败。

因此这轮扩样**没有关闭季度验收**，反而定位到需要修复的期间上下文映射，并证明季度期间/EPS 逻辑目前只在平安银行已选样本上得到验证。完整探针输出：`backend/var/p2-a-share-quarters-expanded-priority.json` 与 `backend/var/p2-a-share-quarters-expanded-validation.json`。

## 港股真实样本

样本是港交所披露的 Hong Kong Exchanges and Clearing Limited 2024 年报 PDF（240 页，SHA256 `de85cbd934a5365aaa1059901afcb1e357525cbf1e5fc4c91a9be89067eac41f`）。[港交所官方 PDF](https://www.hkexnews.hk/listedco/listconews/sehk/2025/0317/2025031700225.pdf)

扩展英文标题识别后，探针选中 PDF 第 142–149 页，解析 11 张表，产出 7 个事实候选和 148 个缺口。7 个候选均得到 `currency=HKD`、`unit=million`、`scale=1e6`。将 10 条人工选定身份与港交所发布的独立年度财务报表 PDF 交叉核对，结果为 **7 match、0 mismatch、3 no_data**；3 条 no_data 是所选解析表中没有的上年资产负债表值，不计为通过。[港交所独立年度财务报表 PDF](https://www.hkex.com.hk/-/media/HKEX-Market/News/News-Release/2025/2502272news/2502272news.pdf)

这轮修复只在存在唯一清晰的报告级币种声明时，将 `$m` 和裸 `$` 结合为 HKD million；表格显式币种优先，多币种表格仍保持未知。现金流量表、综合收益表和部分资产负债表网格仍有碎片/质量缺口，单一公司的 7/10 交叉核对不代表港股覆盖完成。

**后续复核说明（2026-09-29）**：上面的港股 `7 match / 3 no_data` 是修复前快照。续做代码审查 C-09 确认 7 个候选均为 `precision=year`，不能作为精确期间匹配。修复后重新解析本地 PDF 得到 7 个候选、148 个缺口；按 exact precision 重跑后为 **0 match、0 mismatch、10 no_data**，退出码 1（`no_data` 按探针契约不能通过）。

## 工程质量门

仓库根目录执行 `backend\.venv\Scripts\python.exe -u scripts\dev.py check`，退出码 0，最终输出“全部检查通过”。

| 检查 | 实际结果 |
|---|---|
| Ruff lint | `All checks passed!` |
| Ruff format | 184 files already formatted |
| mypy | 142 source files，0 errors |
| 单元测试 | **754 passed、67 deselected**，124.98 秒 |
| PostgreSQL 集成测试 | **67 passed、754 deselected**，133.69 秒 |
| 合并分支覆盖率 | **90.109890%**，5,359 statements / 421 missed / 1,648 branches / 160 partial；高于 89% 门槛 |
| Alembic（单独执行，不属于 `dev.py check`） | `No new upgrade operations detected.` |

迁移漂移检查单独运行；`scripts/dev.py check` 本身不包含 Alembic 检查。

测试有 1 条既有 Starlette/httpx deprecation warning。目标回归命令 `backend\.venv\Scripts\python.exe -m pytest -q tests/test_ingest_pdf_context.py tests/test_p2_priority_probe.py` 为 **28 passed**。完整门覆盖该目标集及整个单元/集成套件。

## 可复跑命令

从仓库根目录的 PowerShell 执行：

```powershell
$env:PYTHONIOENCODING = "utf-8"
backend\.venv\Scripts\python.exe -u scripts\dev.py check
backend\.venv\Scripts\python.exe scripts\p2_priority_probe.py --samples-dir backend\var\samples\a-share --output backend\var\p2-a-share-20-annual-priority.json
backend\.venv\Scripts\python.exe scripts\p2_a_share_validation_probe.py --probe backend\var\p2-a-share-20-annual-priority.json
backend\.venv\Scripts\python.exe scripts\p2_a_share_mismatch_audit.py --priority backend\var\p2-a-share-20-annual-priority.json --validation backend\var\p2-a-share-20-annual-validation.json
backend\.venv\Scripts\python.exe scripts\p2_fetch_a_share.py --report quarterly --quarter 1 000001
backend\.venv\Scripts\python.exe scripts\p2_fetch_a_share.py --report quarterly --quarter 3 000001
backend\.venv\Scripts\python.exe scripts\p2_fetch_a_share.py --report quarterly --quarter 1 600519
backend\.venv\Scripts\python.exe scripts\p2_fetch_a_share.py --report quarterly --quarter 3 600519
backend\.venv\Scripts\python.exe scripts\p2_fetch_a_share.py --report quarterly --quarter 1 300750
backend\.venv\Scripts\python.exe scripts\p2_fetch_a_share.py --report quarterly --quarter 3 300750
backend\.venv\Scripts\python.exe scripts\p2_priority_probe.py --samples-dir backend\var\samples\a-share\quarterly --output backend\var\p2-a-share-quarters-priority.json
backend\.venv\Scripts\python.exe scripts\p2_a_share_validation_probe.py --probe backend\var\p2-a-share-quarters-priority.json
backend\.venv\Scripts\python.exe scripts\p2_priority_probe.py --samples-dir backend\var\samples\a-share\quarterly --output backend\var\p2-a-share-quarters-expanded-priority.json
backend\.venv\Scripts\python.exe scripts\p2_a_share_validation_probe.py --probe backend\var\p2-a-share-quarters-expanded-priority.json
backend\.venv\Scripts\python.exe scripts\p2_priority_probe.py --samples-dir backend\var\samples\hk-share --output backend\var\p2-hk-2024-priority.json
backend\.venv\Scripts\python.exe scripts\p2_hk_validation_probe.py
```

`backend/var/` 下的 PDF、sidecar 和探针 JSON 均按项目约定忽略，不进入 Git；下载器可用 `scripts/p2_fetch_a_share.py --report-year 2023` 获取 2023 年报，或以 `--report quarterly --quarter 1|3 000001` 获取季度报告。

## P2 尚未关闭

1. 建立 20 份年报主要科目的逐报告独立金标准；补审 1,115 条 `no_data`，解释 4 个未解决 mismatch，再按约定口径计算 exact match。
2. 给 A 股建立覆盖评测期间的官方或交易所来源结构化交叉校验；当前公开 CNINFO 公司快照对平安银行只返回 2008–2017 年，数据服务 API 的权限和覆盖范围待确认。
3. 扩展港股真实公司样本，并复核更多表格碎片、主体范围与期间；本轮只完成一份 HKEX 年报的有限交叉核对。
4. 扩大季度报告样本，补足 EPS 和附注事实的覆盖评测；继续验证 LLM 补充抽取和确定性计算的真实样本表现。

**本轮质量门通过不等于 P2 退出。** 在上述数据验收完成前，P2 保持进行中。
