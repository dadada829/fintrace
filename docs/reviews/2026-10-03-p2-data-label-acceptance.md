# P2 数据续验：原页事实与扩展待确认集

本轮现有数据验收已完成：原页机器核对 162/162、统一试运行评测 166/166。
来源缺口继续隔离，核心集和人工审批尚未齐备；**P2 整体状态保持 incomplete，没有关闭。**

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-03 | `97cbe03` | 继承原文盘点阶段，独立核对原 PDF 标签、金额、单位与期间 | 进行中；已使用报告继续保留 development，不伪造人工审批 |
| 2026-10-02 | `97cbe03` + 当时工作树 | 盘点阶段提交复跑：冻结报告后完整钩子复验（2026-10-02T14:20:18+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 原格几何契约核对：独立原文词框与PDF库text网格框（2026-10-03T04:02:52+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 162条旧事实原页首验：金额、单位、几何与新浪原缓存逐项核对（2026-10-03T04:06:12+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 162条旧事实原页二验：修正词典字段读取（2026-10-03T04:06:50+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 标签验收脚本全量lint初验（2026-10-03T04:07:01+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 标签验收脚本与全量app/test类型初验（2026-10-03T04:07:01+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 原格异值诊断：银行原生表框纳入邻行字形，原词框核对与渲染（2026-10-03T04:09:24+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 162条旧事实原页三验：词中心唯一绑定原格，拒绝拼接邻行金额（2026-10-03T04:11:03+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 捕获原页邻行字形交叠回归，保留完整出处hash（2026-10-03T04:12:08+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 原页验收阶段全量lint复验（2026-10-03T04:12:54+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 原页验收阶段全量格式复验（2026-10-03T04:12:55+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 原页验收阶段全量类型复验（2026-10-03T04:12:55+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 原页核对回归：9条真实字形交叠与歧义防线（2026-10-03T04:12:53+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 最终源页审计脚本：全量lint（2026-10-03T04:13:52+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 最终源页审计脚本：全量格式（2026-10-03T04:13:53+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 最终源页审计脚本：类型防线复验（2026-10-03T04:13:52+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 最终源页审计脚本：9条实际原格回归复验（2026-10-03T04:13:53+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 原页标签最终验收与冻结：162条原标签，合并后扩展pilot166条（2026-10-03T04:13:57+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `97cbe03` + 当时工作树 | 冻结后的扩展pilot统一入口格式、期间与来源hash验收（2026-10-03T04:15:00+00:00） | 原始退出 2；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 完整评测依赖首验：数据库端点和真实select1，不回显DSN凭据（2026-10-03T04:19:07+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 数据库真实探活：按生产入口同一配置读取（2026-10-03T04:19:36+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 原页事实与候审数据阶段本地提交：完整钩子复验（2026-10-03T04:16:23+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 扩展数据统一完整评测：生产解析、真库提交查询、原格审计、重放、并发与PDF硬门（2026-10-03T04:17:03+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 数据库端口已可达后的真实select1复验（2026-10-03T04:21:03+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 依赖协议探查：TCP可达与数据库/SSH协议可用性区分，不提交凭据（2026-10-03T04:21:10+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 恢复既有开发数据库：核对DHCP与VM网卡一致后无界面启动单一虚拟机（2026-10-03T04:23:41+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 恢复虚拟机后的真实数据库SELECT1验收（2026-10-03T04:24:10+00:00） | 原始退出 1；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 用户告知虚拟机已启动：真实数据库SELECT1独立复验（2026-10-03T04:26:58+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 盘点跨阶段冻结信息复核：原页输入及扩展manifest的完整身份分布（2026-10-03T04:29:07+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 完整评测进行中只读检查PG活跃查询与等待状态（2026-10-03T04:30:38+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 生成全166条完整口径人工审阅清单，绑定原manifest摘要，未创建审批（2026-10-03T04:32:41+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 依赖恢复后166条扩展数据完整评测：生产链、全来源审计、重放、并发与PDF硬门（2026-10-03T04:27:16+00:00） | 原始退出 2；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 完整评测证据封存：代码、全部原文、manifest、审计输入与回滚同源复核（2026-10-03T04:36:11+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `8c6f6c9` + 当时工作树 | 完整业务硬门原始结果抽核：PDF两通道与39条严格真库测试（2026-10-03T04:36:16+00:00） | 原始退出 0；结论见下方原始分节 |
| 2026-10-03 | `1d4aa06` + 当时工作树 | 封存提交后原字节复核：Git对象与工作树、代码及manifest摘要全部一致（2026-10-03T04:43:07+00:00） | 原始退出 0；结论见下方原始分节 |

## 范围与既有证据

用户授权继续验收数据并修复问题、完成可提交阶段及时本地 commit，不 push。
原文盘点阶段已提交 `97cbe03`，完整钩子通过；清单与失败原因见
[10 月 2 日数据验收](./2026-10-02-p2-data-acceptance.md)和[逐报告清单](./p2-data-v1/inventory.md)。
消费历史、来源 URL 和旧字节摘要缺口仍真实保留，不因为事实子集通过而改变归档完整性结论。

本轮验证既存 A股标签，不调用生产事实抽取器造金标准。金额和单位从原 PDF 核对；新浪为辅助来源。
冻结统一格式的扩展 pilot，随后实跑生产评测入口。结构网格确认不等于 P2 事实人工审批。

## 当前发现

- D-02 续验：平安银行、中国平安的金额列显示为百万元，旧标签保存的是换算后人民币金额。
  每股收益另为人民币元，不能跟随报表百万元倍率。
- D-06 续验：这两家公司旧标签缺少匹配的 P1 原格几何；按原页行名、表头年份及数值右边界补齐。
  不按期望金额搜索 PDF，不用生产输出选格；歧义或异值必须保留为失败。
- 待审批标签只代表机器逐项核对后的候选，不能代替真实人工确认、未见集或官方双来源 100 条门。
- D-07：独立审计最初用 `get_textbox` 按字形框相交裁剪，8 个银行格错误带入邻行数字。
  原页渲染及行名/期间/词中心核对表明旧标签值一致，差异来自核对脚本。
  修复为唯一词中心绑定，保留原始裁剪结果；跨行文本不能拼成金额，多个原词直接拒绝。

## 原页事实阶段结论

最终 `labels-v4` 核对 162/162 条旧标签：银行 42、茅台 70、保险 50。
直接核对原页合并主表、CNY、年度金额列、精确期间、单位倍率及原格数字；辅助新浪缓存逐项核对。
银行两组经营现金流等价来源合并为 40 个完整事实身份，茅台 70、保险 50；加既存 MSFT 6 条，
统一候审 pilot 为 4 份原报告、166 个事实身份，没有重写旧标签或历史审批。

全部原页记录及输入 hash 见 [审计 JSON](./p2-data-labels-v1/audit.json)，
[逐项人工核对清单](./p2-data-labels-v1/review.md)列出原格数字、页/框、单位倍率和辅助金额。
冻结 manifest：`backend/tests/fixtures/p2/p2-data-pilot-v2.json`，用途仍为 pilot、文档全部为 development。
对三家公司原页渲染抽查：银行 PDF 第 126 页，确认其他收益的 178/234 与上下相邻行不同；
保险第 159 页，确认每股收益人民币元；茅台第 58 页，确认合并表期间和人民币元声明。
图片存于 `backend/var/p2-data/geometry-review/`，完整事实人工审批尚未发生。

真实原页字形交叠及歧义回归 9 条通过；全量 Ruff 检查/格式及 mypy 165 个源文件通过。
统一入口 `--check-only` 验证新冻结输入，实际退出 2、状态 validated_only，不作为业务通过。
当前原页审计阶段完成，核心 400 事实、20 原报告、未见集和官方 100 条门仍开放。

## 统一完整评测与封存结论

`8c6f6c9` 同次候选，manifest SHA256
`fc4463a0b5424d324c4c3c9d7c80eb4279b6e3777120ff65f620779a2f1fb641`。
生产代码摘要 `f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4`，
评测器摘要 `4b89f1322308c902090484d15d94ebfff1e9d55755e52c0478616a52ae38eac8`。

| 项目 | 实测 | 结论 |
|---|---|---|
| 冻结可评分身份 | 166；match 166、mismatch/no_data/unscored 均 0 | 该 pilot 完整分母通过 |
| 精确率、覆盖率、全分母 exact | 分别 166/166 | 仅对该试运行集成立 |
| SEC / A股 | 6/6 / 160/160 | 两个市场切片通过 |
| 全量返回事实的结构来源审计 | 387 个；严重口径/来源错误为 0 | 不将未标注的 221 个事实当作已验真值 |
| 原文重放 | 四份报告各模型增量全部 0 | 无新增事实/版本/缺口 |
| PDF 结构硬门 | 20 健康 + 20 碎裂；误拒 0，碎裂两通道候选均 0 | 离线独立建议接地回归通过 |
| 严格真库硬门 | 39 passed，1008 deselected，0 skipped | 来源/版本链/并发/冲突账目通过 |
| 官方同口径参考 | 6/6 | 数量不足 100；新浪辅助不计入 |
| 事务回滚 | 运行前后所有统计模型行数相同 | 未留下本轮评测写入 |
| 最终入口状态 | incomplete、实际退出 2 | P2 整体继续开放 |

完整原始输出见 [统一评测报告](./p2-data-evaluation-v1/report.md)；
[汇总 JSON](./p2-data-evaluation-v1/summary.json)、[逐事实与全部返回来源](./p2-data-evaluation-v1/details.json)
以及 [逐 case CSV](./p2-data-evaluation-v1/cases.csv)保留原字节。
[封存摘要](./p2-data-evaluation-v1/seal.json)核对生产/评测代码、冻结 manifest、21 个审计输入、
审计脚本与事务回滚均未变化。三个格式钩子和 Git 行尾规则仅对实际原始证据文件避开字节改写。
线上 LLM 补充通道未启用；保险 PDF 第 346 页 OCR 无输出记录保留，不宣称该空图像页已提取成功。

人工审阅入口：[全部 166 个完整事实身份及等价来源](./p2-data-labels-v1/human-review.md)。
下一步须补齐 SEC/A股各 10 份的 400 条人工确认核心事实、冻结至少 20% 未见原报告，
并完成至少 100 条官方同口径比对。旧档案中 JD、KO、NVDA 缺来源 URL 和 7 份旧 SEC 报告缺下载 hash 的
问题仍如实保留，不用此次 pilot 高分覆盖归档缺口。

## 依赖失败与恢复

首跑 `expanded-evaluation-v1` 为 failed（OSError），当时虚拟机没有运行，不能算通过。
只读核对项目数据库地址对应 DHCP 租约与 Ubuntu VM 网卡一致后无界面启动既有开发虚拟机；
初始连接仍重置，用户告知已启动后重新真实 `SELECT 1` 成功。
依赖恢复后的 `expanded-evaluation-v2` 才产生上述业务结果；两次入口与全部诊断原文均保留。

## 分阶段本地提交

| 提交 | 内容 | 验证 |
|---|---|---|
| `97cbe03` | 年报原文身份、来源、去重与消费历史盘点 | 6 条真实回归、静态检查及完整提交钩子通过；数据缺口保留 |
| `8c6f6c9` | 原页标签核对、真实裁剪回归及 166 条冻结候审 pilot | 9 条真实回归、mypy 165、格式/lint、完整钩子通过 |
| 本记录封存提交 | 同源完整运行证据、人工审阅入口与剩余门 | 166/166；真库/PDF 硬门通过；状态 incomplete |

本轮未 push。其他会话的 `2026-10-02-progress-verification.md` 及其索引修改保留在工作树，不归入本轮提交。

后续逐次命令和真实输出追加于下。

## 盘点阶段提交复跑：冻结报告后完整钩子复验

- 开始时间（UTC）：`2026-10-02T14:20:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit --file backend/var/p2-data-inventory-commit.txt`
- 退出码：`0`

```text
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[main 97cbe03] 验收 P2 归档年报身份、来源、去重与消费历史
 9 files changed, 1781 insertions(+), 3 deletions(-)
 create mode 100644 backend/tests/fixtures/p2/dei-identity-regression-v1.json
 create mode 100644 backend/tests/test_p2_data_acceptance.py
 create mode 100644 docs/reviews/2026-10-02-p2-data-acceptance.md
 create mode 100644 docs/reviews/p2-data-v1/inventory.json
 create mode 100644 docs/reviews/p2-data-v1/inventory.md
 create mode 100644 scripts/p2_data_acceptance.py

```

## 原格几何契约核对：独立原文词框与PDF库text网格框

- 开始时间（UTC）：`2026-10-03T04:02:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-native-text-geometry.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
000001 122 native text tables 1
MATCH 18 3 (482.2799987792969, 377.71761322021484, 526.6905517578125, 391.8773651123047) 9,814 '9,814'
601318 159 native text tables 1
MATCH 24 3 (517.04248046875, 357.0575866699219, 547.1046752929688, 366.42547607421875) 4.84 '4.84'

```

## 162条旧事实原页首验：金额、单位、几何与新浪原缓存逐项核对

- 开始时间（UTC）：`2026-10-03T04:06:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_validate_legacy_labels.py --out-dir backend/var/p2-data/labels-v1`
- 退出码：`1`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py", line 295, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py", line 270, in main
    result, manifest = validate()
                       ^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py", line 217, in validate
    auxiliary = sina_value(ticker, original, table)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py", line 126, in sina_value
    statement = STATEMENTS[metric.statement_kind.value]
                           ^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'MetricDef' object has no attribute 'statement_kind'

```

## 162条旧事实原页二验：修正词典字段读取

- 开始时间（UTC）：`2026-10-03T04:06:50+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_validate_legacy_labels.py --out-dir backend/var/p2-data/labels-v2`
- 退出码：`1`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"schema_version": "p2-legacy-label-audit-v1", "status": "failed", "total_legacy_labels": 162, "verified_labels": 154, "errors": [{"case_id": "ashare-000001-legacy-003", "ticker": "000001", "metric": "deferred_tax_assets", "reason": "原格不是唯一有限金额：'45,757\\n50,231'"}, {"case_id": "ashare-000001-legacy-011", "ticker": "000001", "metric": "fee_commission_income", "reason": "原格不是唯一有限金额：'35,042\\n(5,612)'"}, {"case_id": "ashare-000001-legacy-014", "ticker": "000001", "metric": "other_income", "reason": "原 PDF 数字、旧源格与换算标签不同"}, {"case_id": "ashare-000001-legacy-016", "ticker": "000001", "metric": "income_before_tax", "reason": "原格不是唯一有限金额：'57,718\\n(11,263)'"}, {"case_id": "ashare-000001-legacy-024", "ticker": "000001", "metric": "deferred_tax_assets", "reason": "原格不是唯一有限金额：'52,329\\n18,962'"}, {"case_id": "ashare-000001-legacy-032", "ticker": "000001", "metric": "fee_commission_income", "reason": "原格不是唯一有限金额：'27,844\\n(3,732)'"}, {"case_id": "ashare-000001-legacy-035", "ticker": "000001", "metric": "other_income", "reason": "原 PDF 数字、旧源格与换算标签不同"}, {"case_id": "ashare-000001-legacy-037", "ticker": "000001", "metric": "income_before_tax", "reason": "原格不是唯一有限金额：'54,738\\n(10,230)'"}], "per_company": {"000001": 34, "600519": 70, "601318": 50}, "equivalent_sources": [{"case_id": "ashare-000001-legacy-020", "merged_into": "ashare-000001-legacy-018"}, {"case_id": "ashare-000001-legacy-041", "merged_into": "ashare-000001-legacy-039"}], "environment": {"git_head": "97cbe0329221f67a02d12ecdaf300cf3e4283a9d", "started_at": "2026-10-03T04:07:00.841287+00:00", "script_sha256": "7518c3ca25ac0250cbd9f8f8a8e4ed4e08e1cbd45246fce79dad146861ff8ff6"}}
原页核对记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\labels-v2\report.md

```

## 标签验收脚本全量lint初验

- 开始时间（UTC）：`2026-10-03T04:07:01+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`1`

```text
S101 Use of `assert` detected
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:281:21
    |
279 |                         raise ValueError("新浪辅助金额差异超出 1e-6 容差")
280 |                     metric = by_code(original["metric"])
281 |                     assert metric is not None
    |                     ^^^^^^
282 |                     fact = {
283 |                         "case_id": case_id,
    |

E501 Line too long (107 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:305:77
    |
303 |                             }
304 |                         ],
305 |                         "annotation_origin": "旧标签经原 PDF 金额与单位、缓存新浪逐项核对；待人工事实确认",
    |                                                                                                      ^^^^^^
306 |                     }
307 |                     facts.append(fact)
    |

E501 Line too long (146 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:415:97
    |
413 | …
414 | …
415 | …ult['environment']['git_head']}` + 核对脚本 | 独立原页与辅助来源 | {result['status']} |",
    |                                             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
416 | …
417 | …
    |

E501 Line too long (109 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:423:59
    |
421 |         "## 逐项人工核对清单",
422 |         "",
423 |         "金额为原格值；单位倍率独立核对。PDF 结构审批不等于此处事实审批。所有报告已被使用，无未见 holdout。",
    |                                                                                                     ^^^^^^^^^
424 |         "",
425 |         "| Case | 公司 | 指标 | 期间 | 原 PDF 页/框 | 原格数字 | 单位/倍率 | 换算 CNY | 辅助 CNY |",
    |

E501 Line too long (101 > 100)
   --> C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:431:101
    |
429 |         lines.append(
430 |             f"| {row['case_id']} | {row['ticker']} | {row['metric']} | {row['period_end']} | "
431 |             f"{row['page']} / {row['bbox']} | {row['raw_value']} | {row['unit']} / {row['scale']} | "
    |                                                                                                     ^
432 |             f"{row['normalized_cny']} | {row['sina_cny']} |"
433 |         )
    |

Found 5 errors.

```

## 标签验收脚本与全量app/test类型初验

- 开始时间（UTC）：`2026-10-03T04:07:01+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app tests ../scripts/p2_validate_legacy_labels.py`
- 退出码：`1`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
..\scripts\p2_validate_legacy_labels.py:380: error: Argument "readiness" to "update" of "MutableMapping" has incompatible type "list[str]"; expected "dict[str, str] | dict[Any, Any] | list[dict[str, Any]] | int | str"  [arg-type]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Found 1 error in 1 file (checked 165 source files)

```

## 原格异值诊断：银行原生表框纳入邻行字形，原词框核对与渲染

- 开始时间（UTC）：`2026-10-03T04:09:24+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-native-box-spill.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
3 {'page': 122, 'bbox': [482.2799987792969, 434.29762268066406, 526.6905517578125, 448.33712005615234], 'word_bbox': [496.20001220703125, 434.5519714355469, 526.6901245117188, 448.1138000488281], 'label': '递延所得税资产', 'header': '2023年12月31日', 'raw_text': '45,757', 'geometry_origin': '独立原文行名/年份列与 PyMuPDF text 原生格框'} native clip '45,757\n50,231' word clip '45,757'
11 {'page': 126, 'bbox': [484.20001220703125, 239.0026092529297, 527.2684326171875, 251.05735397338867], 'word_bbox': [496.3190002441406, 237.15196228027344, 526.8091430664062, 250.71380615234375], 'label': '手续费及佣金收入', 'header': '2023年度', 'raw_text': '35,042', 'geometry_origin': '独立原文行名/年份列与 PyMuPDF text 原生格框'} native clip '35,042\n(5,612)' word clip '35,042\n(5,612)'
14 {'page': 126, 'bbox': [484.20001220703125, 389.1747538248698, 527.2684326171875, 401.6552429199219], 'word_bbox': [510.239990234375, 388.95196533203125, 526.811279296875, 402.5137939453125], 'label': '其他收益', 'header': '2023年度', 'raw_text': '234', 'geometry_origin': '独立原文行名/年份列与 PyMuPDF text 原生格框'} native clip '144\n234' word clip '144\n234'
16 {'page': 126, 'bbox': [484.20001220703125, 618.68212890625, 527.2684326171875, 630.7373809814453], 'word_bbox': [496.3190002441406, 616.8309326171875, 526.8091430664062, 630.392822265625], 'label': '五、利润总额', 'header': '2023年度', 'raw_text': '57,718', 'geometry_origin': '独立原文行名/年份列与 PyMuPDF text 原生格框'} native clip '57,718\n(11,263)' word clip '57,718\n11,263)'
render 601318 159
render 600519 58

```

## 162条旧事实原页三验：词中心唯一绑定原格，拒绝拼接邻行金额

- 开始时间（UTC）：`2026-10-03T04:11:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_validate_legacy_labels.py --out-dir backend/var/p2-data/labels-v3`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"schema_version": "p2-legacy-label-audit-v1", "status": "validated_pending_human_approval", "total_legacy_labels": 162, "verified_labels": 162, "errors": [], "per_company": {"000001": 42, "600519": 70, "601318": 50}, "equivalent_sources": [{"case_id": "ashare-000001-legacy-020", "merged_into": "ashare-000001-legacy-018"}, {"case_id": "ashare-000001-legacy-041", "merged_into": "ashare-000001-legacy-039"}], "documents": 4, "facts": 166, "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%"], "environment": {"git_head": "97cbe0329221f67a02d12ecdaf300cf3e4283a9d", "started_at": "2026-10-03T04:11:14.715327+00:00", "script_sha256": "8db8f82d34e6380a75711fece641f583820c27e71f9ba9289b64eec0889e953e"}}
原页核对记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\labels-v3\report.md

```

## 捕获原页邻行字形交叠回归，保留完整出处hash

- 开始时间（UTC）：`2026-10-03T04:12:08+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-capture-cell-regression.py`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
captured 4 C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\tests\fixtures\p2\pdf-cell-word-regression-v1.json

```

## 原页验收阶段全量lint复验

- 开始时间（UTC）：`2026-10-03T04:12:54+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 原页验收阶段全量格式复验

- 开始时间（UTC）：`2026-10-03T04:12:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests ../scripts`
- 退出码：`0`

```text
237 files already formatted

```

## 原页验收阶段全量类型复验

- 开始时间（UTC）：`2026-10-03T04:12:55+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app tests`
- 退出码：`1`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_validate_legacy_labels.py:74: error: Returning Any from function declared to return "str"  [no-any-return]
Found 1 error in 1 file (checked 165 source files)

```

## 原页核对回归：9条真实字形交叠与歧义防线

- 开始时间（UTC）：`2026-10-03T04:12:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_legacy_labels.py -o addopts= -q`
- 退出码：`0`

```text
.........                                                                [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
9 passed, 1 warning in 0.37s

```

## 最终源页审计脚本：全量lint

- 开始时间（UTC）：`2026-10-03T04:13:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff check app tests ../scripts`
- 退出码：`0`

```text
All checks passed!

```

## 最终源页审计脚本：全量格式

- 开始时间（UTC）：`2026-10-03T04:13:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m ruff format --check app tests ../scripts`
- 退出码：`0`

```text
237 files already formatted

```

## 最终源页审计脚本：类型防线复验

- 开始时间（UTC）：`2026-10-03T04:13:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m mypy app tests`
- 退出码：`0`

```text
tests\test_redaction.py:211: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_secrets.py:259: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_query.py:156: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:576: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:606: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:664: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1298: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1306: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_facts_extractor.py:1341: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_ingest_header.py:114: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_embedding_store_integration.py:178: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:157: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:209: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_timeout.py:252: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:283: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
tests\test_envelope.py:337: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
Success: no issues found in 165 source files

```

## 最终源页审计脚本：9条实际原格回归复验

- 开始时间（UTC）：`2026-10-03T04:13:53+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_legacy_labels.py -o addopts= -q`
- 退出码：`0`

```text
.........                                                                [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
9 passed, 1 warning in 0.19s

```

## 原页标签最终验收与冻结：162条原标签，合并后扩展pilot166条

- 开始时间（UTC）：`2026-10-03T04:13:57+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_validate_legacy_labels.py --out-dir backend/var/p2-data/labels-v4`
- 退出码：`0`

```text
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"schema_version": "p2-legacy-label-audit-v1", "status": "validated_pending_human_approval", "total_legacy_labels": 162, "verified_labels": 162, "errors": [], "per_company": {"000001": 42, "600519": 70, "601318": 50}, "equivalent_sources": [{"case_id": "ashare-000001-legacy-020", "merged_into": "ashare-000001-legacy-018"}, {"case_id": "ashare-000001-legacy-041", "merged_into": "ashare-000001-legacy-039"}], "documents": 4, "facts": 166, "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%"], "environment": {"git_head": "97cbe0329221f67a02d12ecdaf300cf3e4283a9d", "started_at": "2026-10-03T04:13:57.974295+00:00", "finished_at": "2026-10-03T04:14:06.981625+00:00", "script_sha256": "4c7f278b58f42537114441dc2aef65b58e160fef11f7be97644294da76d22c57"}}
原页核对记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\labels-v4\report.md

```

## 冻结后的扩展pilot统一入口格式、期间与来源hash验收

- 开始时间（UTC）：`2026-10-03T04:15:00+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-data-pilot-v2.json --check-only --out-dir backend/var/p2-data/expanded-check-v1`
- 退出码：`2`

```text
{"status": "validated_only", "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%"], "documents": 4, "facts": 166}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\expanded-check-v1\report.md

```

## 完整评测依赖首验：数据库端点和真实select1，不回显DSN凭据

- 开始时间（UTC）：`2026-10-03T04:19:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-db-health.py`
- 退出码：`1`

```text
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data-db-health.py", line 19, in <module>
    asyncio.run(main())
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\asyncio\runners.py", line 190, in run
    return runner.run(main)
           ^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\asyncio\runners.py", line 118, in run
    return self._loop.run_until_complete(task)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p0-python\cpython-3.11.16-windows-x86_64-none\Lib\asyncio\base_events.py", line 654, in run_until_complete
    return future.result()
           ^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data-db-health.py", line 9, in main
    settings=EnvSettings(_env_file=root/'.env');url=make_url(settings.database_url.get_secret_value())
                                                             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'str' object has no attribute 'get_secret_value'

```

## 数据库真实探活：按生产入口同一配置读取

- 开始时间（UTC）：`2026-10-03T04:19:36+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-db-health.py`
- 退出码：`1`

```text
database endpoint 192.168.100.128 5432 root.env exists False
{"error_type": "ConnectionResetError", "errno": 22, "cause_type": "NoneType"}

```

## 原页事实与候审数据阶段本地提交：完整钩子复验

- 开始时间（UTC）：`2026-10-03T04:16:23+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`git commit --file backend/var/p2-data-labels-commit.txt`
- 退出码：`0`

```text
[WARNING] Unstaged files detected.
[INFO] Stashing unstaged files to C:\Users\wyh30\.cache\pre-commit\patch1791000985-25348.
trim trailing whitespace.................................................Passed
fix end of files.........................................................Passed
check yaml...............................................................Passed
check toml...........................................(no files to check)Skipped
check json...............................................................Passed
check for merge conflicts................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
mixed line ending........................................................Passed
uv 依赖锁一致性（离线，不更新锁）........................................Passed
ruff 检查（与 make lint 同目录同参数）...................................Passed
ruff 格式检查（与 make lint 同目录同参数）...............................Passed
backend 快速测试（仅单元测试，不连外部依赖）.............................Passed
[INFO] Restored changes from C:\Users\wyh30\.cache\pre-commit\patch1791000985-25348.
[main 8c6f6c9] 验收 P2 原页事实并冻结 166 条扩展候审数据
 10 files changed, 12298 insertions(+), 3 deletions(-)
 create mode 100644 backend/tests/fixtures/p2/p2-data-pilot-v2.json
 create mode 100644 backend/tests/fixtures/p2/pdf-cell-word-regression-v1.json
 create mode 100644 backend/tests/test_p2_legacy_labels.py
 create mode 100644 docs/reviews/2026-10-03-p2-data-label-acceptance.md
 create mode 100644 docs/reviews/p2-data-labels-v1/audit.json
 create mode 100644 docs/reviews/p2-data-labels-v1/review.md
 create mode 100644 scripts/p2_validate_legacy_labels.py

```

## 扩展数据统一完整评测：生产解析、真库提交查询、原格审计、重放、并发与PDF硬门

- 开始时间（UTC）：`2026-10-03T04:17:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-data-pilot-v2.json --out-dir backend/var/p2-data/expanded-evaluation-v1`
- 退出码：`1`

```text
{"status": "failed", "error_type": "OSError", "reason": "运行失败；检查输入/依赖，不能记为跳过通过"}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\expanded-evaluation-v1\report.md

```

## 数据库端口已可达后的真实select1复验

- 开始时间（UTC）：`2026-10-03T04:21:03+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-db-health.py`
- 退出码：`1`

```text
database endpoint 192.168.100.128 5432 root.env exists False
{"error_type": "ConnectionResetError", "errno": 22, "cause_type": "NoneType"}

```

## 依赖协议探查：TCP可达与数据库/SSH协议可用性区分，不提交凭据

- 开始时间（UTC）：`2026-10-03T04:21:10+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-protocol-health.py`
- 退出码：`0`

```text
22 TimeoutError None
5432 ConnectionResetError 10054

```

## 恢复既有开发数据库：核对DHCP与VM网卡一致后无界面启动单一虚拟机

- 开始时间（UTC）：`2026-10-03T04:23:41+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-start-db-vm.py`
- 退出码：`0`

```text
{"target": "D:\\Ubutun\\Ubuntu 64 位.vmx", "endpoint": "192.168.100.128", "lease_mac": "00:0c:29:50:68:c1", "vm_mac": "00:0c:29:50:68:c1", "match": true}
Total running VMs: 0
Total running VMs: 1
D:\Ubutun\Ubuntu 64 位.vmx

```

## 恢复虚拟机后的真实数据库SELECT1验收

- 开始时间（UTC）：`2026-10-03T04:24:10+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-db-health.py`
- 退出码：`1`

```text
database endpoint 192.168.100.128 5432 root.env exists False
{"error_type": "ConnectionResetError", "errno": 22, "cause_type": "NoneType"}

```

## 用户告知虚拟机已启动：真实数据库SELECT1独立复验

- 开始时间（UTC）：`2026-10-03T04:26:58+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-db-health.py`
- 退出码：`0`

```text
database endpoint 192.168.100.128 5432 root.env exists False
database select1 1

```

## 盘点跨阶段冻结信息复核：原页输入及扩展manifest的完整身份分布

- 开始时间（UTC）：`2026-10-03T04:29:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -c 'import json,hashlib,pathlib,collections; root=pathlib.Path.cwd(); a=json.loads((root/"docs/reviews/p2-data-labels-v1/audit.json").read_bytes()); p=root/"backend/tests/fixtures/p2/p2-data-pilot-v2.json"; m=json.loads(p.read_bytes()); print(json.dumps({"manifest_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"facts_by_document":dict(collections.Counter(f["document_id"] for f in m["facts"])),"unit_scale_by_document":{d["document_id"]:sorted({(f["unit"],f["scale"]) for f in m["facts"] if f["document_id"]==d["document_id"]}) for d in m["documents"]},"source_inputs":len(a["input_hashes"]),"all_inputs_same":all(hashlib.sha256((root/path).read_bytes()).hexdigest()==digest for path,digest in a["input_hashes"].items()),"glyph_overlap_records":sum(r["textbox_glyph_overlap"] for r in a["records"]),"human_approval":"pending","all_documents_consumed":all(d["previously_consumed"] and d["split"]=="development" for d in m["documents"])},ensure_ascii=False))'`
- 退出码：`0`

```text
{"manifest_sha256": "fc4463a0b5424d324c4c3c9d7c80eb4279b6e3777120ff65f620779a2f1fb641", "facts_by_document": {"msft-2025": 6, "ashare-000001-2024": 40, "ashare-600519-2024": 70, "ashare-601318-2024": 50}, "unit_scale_by_document": {"msft-2025": [["million", 1000000]], "ashare-000001-2024": [["百万", 1000000]], "ashare-600519-2024": [["元", 1]], "ashare-601318-2024": [["per_share", 1], ["百万", 1000000]]}, "source_inputs": 21, "all_inputs_same": true, "glyph_overlap_records": 8, "human_approval": "pending", "all_documents_consumed": true}

```

## 完整评测进行中只读检查PG活跃查询与等待状态

- 开始时间（UTC）：`2026-10-03T04:30:38+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-db-activity.py`
- 退出码：`0`

```text
[{"pid": 32, "state": "idle in transaction", "wait_event_type": "Client", "wait_event": "ClientRead", "query": "SELECT count(*) AS count_1 \nFROM xbrl_facts"}]

```

## 生成全166条完整口径人工审阅清单，绑定原manifest摘要，未创建审批

- 开始时间（UTC）：`2026-10-03T04:32:41+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-human-review.py`
- 退出码：`0`

```text
{"facts": 166, "documents": 4, "manifest_sha256": "fc4463a0b5424d324c4c3c9d7c80eb4279b6e3777120ff65f620779a2f1fb641", "review_path": "docs\\reviews\\p2-data-labels-v1\\human-review.md", "approval": "not_created"}

```

## 依赖恢复后166条扩展数据完整评测：生产链、全来源审计、重放、并发与PDF硬门

- 开始时间（UTC）：`2026-10-03T04:27:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_gold_eval.py --manifest backend/tests/fixtures/p2/p2-data-pilot-v2.json --out-dir backend/var/p2-data/expanded-evaluation-v2`
- 退出码：`2`

```text
{"document_id": "msft-2025", "sha256": "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5", "pages": 1, "tables": 83, "active_facts": 75, "commit": {"written": 75, "superseded": 0, "rejected_conflicts": 2, "duplicates": 0, "gaps": 1, "unresolved_cells": 0, "conflict_details": ["net_income 2024-06-30 'Net income'：同批已有同口径事实（值 88136 ≠ 88308），保留先到者", "net_income 2023-06-30 'Net income'：同批已有同口径事实（值 72361 ≠ 71383），保留先到者"], "duplicate_details": []}, "extraction_gaps_written": 144, "gap_rows": 145, "accounted_gap_rows": 145, "replay_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0, "entities": 0, "facts": 0, "fact_gaps": 0, "metric_dict": 0, "xbrl_facts": 0}, "replay": {"written": 0, "superseded": 0, "rejected_conflicts": 2, "duplicates": 75, "gaps": 0, "unresolved_cells": 0, "conflict_details": ["net_income: 异值冲突：现有来源权威度更高或相同，拒收候选", "net_income: 异值冲突：现有来源权威度更高或相同，拒收候选"], "duplicate_details": ["operating_income 2025-12-31 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 'Operating income'：库内已有同值事实，保留先到者", "net_income 2025-12-31 'Net income'：库内已有同值事实，保留先到者", "net_income 2024-12-31 'Net income'：库内已有同值事实，保留先到者", "diluted_eps 2025-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者", "diluted_eps 2024-12-31 'Diluted earnings per share'：库内已有同值事实，保留先到者", "total_revenue 2025-06-30 'Total revenue'：库内已有同值事实，保留先到者", "total_revenue 2024-06-30 'Total revenue'：库内已有同值事实，保留先到者", "total_revenue 2023-06-30 'Total revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2025-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2024-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "cost_of_revenue 2023-06-30 'Total cost of revenue'：库内已有同值事实，保留先到者", "research_and_development 2025-06-30 'Research and development'：库内已有同值事实，保留先到者", "research_and_development 2024-06-30 'Research and development'：库内已有同值事实，保留先到者", "research_and_development 2023-06-30 'Research and development'：库内已有同值事实，保留先到者", "marketing 2025-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "marketing 2024-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "marketing 2023-06-30 'Sales and marketing'：库内已有同值事实，保留先到者", "general_and_administrative 2025-06-30 'General and administrative'：库内已有同值事实，保留先到者", "general_and_administrative 2024-06-30 'General and administrative'：库内已有同值事实，保留先到者", "general_and_administrative 2023-06-30 'General and administrative'：库内已有同值事实，保留先到者", "operating_income 2025-06-30 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2024-06-30 'Operating income'：库内已有同值事实，保留先到者", "operating_income 2023-06-30 'Operating income'：库内已有同值事实，保留先到者", "income_tax_expense 2025-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "income_tax_expense 2024-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "income_tax_expense 2023-06-30 'Provision for income taxes'：库内已有同值事实，保留先到者", "net_income 2025-06-30 'Net income'：库内已有同值事实，保留先到者", "net_income 2024-06-30 'Net income'：库内已有同值事实，保留先到者", "net_income 2023-06-30 'Net income'：库内已有同值事实，保留先到者", "cash_and_equivalents 2025-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者", "cash_and_equivalents 2024-06-30 'Cash and cash equivalents'：库内已有同值事实，保留先到者", "short_term_investments 2025-06-30 'Short-term investments'：库内已有同值事实，保留先到者", "short_term_investments 2024-06-30 'Short-term investments'：库内已有同值事实，保留先到者", "accounts_receivable_net 2025-06-30 'Accounts receivable, net of allowance for doubtful accounts of $944 and $830'：库内已有同值事实，保留先到者", "accounts_receivable_net 2024-06-30 'Accounts receivable, net of allowance for doubtful accounts of $944 and $830'：库内已有同值事实，保留先到者", "inventories 2025-06-30 'Inventories'：库内已有同值事实，保留先到者", "inventories 2024-06-30 'Inventories'：库内已有同值事实，保留先到者", "other_current_assets 2025-06-30 'Other current assets'：库内已有同值事实，保留先到者", "other_current_assets 2024-06-30 'Other current assets'：库内已有同值事实，保留先到者", "total_current_assets 2025-06-30 'Total current assets'：库内已有同值事实，保留先到者", "total_current_assets 2024-06-30 'Total current assets'：库内已有同值事实，保留先到者", "property_plant_equipment 2025-06-30 'Property and equipment, net of accumulated depreciation of $93,653 and $76,421'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-06-30 'Property and equipment, net of accumulated depreciation of $93,653 and $76,421'：库内已有同值事实，保留先到者", "goodwill 2025-06-30 'Goodwill'：库内已有同值事实，保留先到者", "goodwill 2024-06-30 'Goodwill'：库内已有同值事实，保留先到者", "intangible_assets 2025-06-30 'Intangible assets, net'：库内已有同值事实，保留先到者", "intangible_assets 2024-06-30 'Intangible assets, net'：库内已有同值事实，保留先到者", "total_assets 2025-06-30 'Total assets'：库内已有同值事实，保留先到者", "total_assets 2024-06-30 'Total assets'：库内已有同值事实，保留先到者", "accounts_payable 2025-06-30 'Accounts payable'：库内已有同值事实，保留先到者", "accounts_payable 2024-06-30 'Accounts payable'：库内已有同值事实，保留先到者", "total_current_liabilities 2025-06-30 'Total current liabilities'：库内已有同值事实，保留先到者", "total_current_liabilities 2024-06-30 'Total current liabilities'：库内已有同值事实，保留先到者", "long_term_debt 2025-06-30 'Long-term debt'：库内已有同值事实，保留先到者", "long_term_debt 2024-06-30 'Long-term debt'：库内已有同值事实，保留先到者", "other_long_term_liabilities 2025-06-30 'Other long-term liabilities'：库内已有同值事实，保留先到者", "other_long_term_liabilities 2024-06-30 'Other long-term liabilities'：库内已有同值事实，保留先到者", "total_liabilities 2025-06-30 'Total liabilities'：库内已有同值事实，保留先到者", "total_liabilities 2024-06-30 'Total liabilities'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2025-06-30 'Common stock and paid-in capital - shares authorized 24,000; outstanding 7,434 and 7,434'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-06-30 'Common stock and paid-in capital - shares authorized 24,000; outstanding 7,434 and 7,434'：库内已有同值事实，保留先到者", "retained_earnings 2025-06-30 'Retained earnings'：库内已有同值事实，保留先到者", "retained_earnings 2024-06-30 'Retained earnings'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2025-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2024-06-30 'Accumulated other comprehensive loss'：库内已有同值事实，保留先到者", "total_equity 2025-06-30 \"Total stockholders' equity\"：库内已有同值事实，保留先到者", "total_equity 2024-06-30 \"Total stockholders' equity\"：库内已有同值事实，保留先到者", "total_liabilities_and_equity 2025-06-30 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者", "total_liabilities_and_equity 2024-06-30 \"Total liabilities and stockholders' equity\"：库内已有同值事实，保留先到者", "diluted_eps 2024-06-30 'Diluted earnings per share'：库内已有同值事实，保留先到者", "diluted_eps 2023-06-30 'Diluted earnings per share'：库内已有同值事实，保留先到者", "cash_dividends_paid 2025-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者", "cash_dividends_paid 2024-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者", "cash_dividends_paid 2023-06-30 'Common stock cash dividends paid'：库内已有同值事实，保留先到者"]}, "warnings": ["LLM 补充通道未启用"]}
Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"document_id": "ashare-000001-2024", "sha256": "77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1", "pages": 296, "tables": 415, "active_facts": 100, "commit": {"written": 100, "superseded": 0, "rejected_conflicts": 0, "duplicates": 4, "gaps": 8, "unresolved_cells": 0, "conflict_details": [], "duplicate_details": ["cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：同批同值重复，保留先到者"]}, "extraction_gaps_written": 735, "gap_rows": 743, "accounted_gap_rows": 743, "replay_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0, "entities": 0, "facts": 0, "fact_gaps": 0, "metric_dict": 0, "xbrl_facts": 0}, "replay": {"written": 0, "superseded": 0, "rejected_conflicts": 0, "duplicates": 104, "gaps": 0, "unresolved_cells": 0, "conflict_details": [], "duplicate_details": ["property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者", "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者", "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者", "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者", "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者", "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者", "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "other_assets 2024-12-31 '其他资产'：库内已有同值事实，保留先到者", "other_assets 2023-12-31 '其他资产'：库内已有同值事实，保留先到者", "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者", "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者", "deposits 2024-12-31 '吸收存款'：库内已有同值事实，保留先到者", "deposits 2023-12-31 '吸收存款'：库内已有同值事实，保留先到者", "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者", "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者", "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者", "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者", "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者", "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者", "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者", "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者", "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者", "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者", "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "other_assets 2024-12-31 '其他资产'：库内已有同值事实，保留先到者", "other_assets 2023-12-31 '其他资产'：库内已有同值事实，保留先到者", "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者", "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者", "deposits 2024-12-31 '吸收存款'：库内已有同值事实，保留先到者", "deposits 2023-12-31 '吸收存款'：库内已有同值事实，保留先到者", "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者", "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者", "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者", "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者", "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者", "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者", "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者", "interest_expense 2024-12-31 '利息支出'：库内已有同值事实，保留先到者", "interest_expense 2023-12-31 '利息支出'：库内已有同值事实，保留先到者", "fee_commission_income 2024-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者", "fee_commission_income 2023-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者", "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者", "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者", "net_fee_commission_income 2024-12-31 '手续费及佣金净收入'：库内已有同值事实，保留先到者", "net_fee_commission_income 2023-12-31 '手续费及佣金净收入'：库内已有同值事实，保留先到者", "investment_income 2024-12-31 '投资收益'：库内已有同值事实，保留先到者", "investment_income 2023-12-31 '投资收益'：库内已有同值事实，保留先到者", "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者", "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者", "provision_for_credit_losses 2024-12-31 '信用减值损失'：库内已有同值事实，保留先到者", "provision_for_credit_losses 2023-12-31 '信用减值损失'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者", "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者", "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者", "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者", "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者", "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者", "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者", "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者", "interest_expense 2024-12-31 '利息支出'：库内已有同值事实，保留先到者", "interest_expense 2023-12-31 '利息支出'：库内已有同值事实，保留先到者", "fee_commission_income 2024-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者", "fee_commission_income 2023-12-31 '手续费及佣金收入'：库内已有同值事实，保留先到者", "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者", "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者", "net_fee_commission_income 2024-12-31 '手续费及佣金净收入'：库内已有同值事实，保留先到者", "net_fee_commission_income 2023-12-31 '手续费及佣金净收入'：库内已有同值事实，保留先到者", "investment_income 2024-12-31 '投资收益'：库内已有同值事实，保留先到者", "investment_income 2023-12-31 '投资收益'：库内已有同值事实，保留先到者", "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者", "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者", "provision_for_credit_losses 2024-12-31 '信用减值损失'：库内已有同值事实，保留先到者", "provision_for_credit_losses 2023-12-31 '信用减值损失'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者", "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者", "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者", "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者", "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者", "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "fx_effect_on_cash 2024-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者", "fx_effect_on_cash 2023-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "fx_effect_on_cash 2024-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者", "fx_effect_on_cash 2023-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者"]}, "warnings": ["跨页续表合并：表265 → 表264，页[123]", "跨页续表合并：表267 → 表266，页[125]", "跨页续表合并：表269 → 表268，页[127]", "跨页续表合并：表271 → 表270，页[129]", "跨页续表合并：表277 → 表276，页[135]", "跨页续表合并：表278 → 表276，页[136]", "跨页续表合并：表280 → 表279，页[138]", "跨页续表合并：表281 → 表279，页[139]", "LLM 补充通道未启用"]}
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
pdf_quarter_report_period_ambiguous
{"document_id": "ashare-600519-2024", "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30", "pages": 143, "tables": 367, "active_facts": 158, "commit": {"written": 158, "superseded": 0, "rejected_conflicts": 4, "duplicates": 0, "gaps": 3, "unresolved_cells": 0, "conflict_details": ["interest_expense 2024-12-31 '其中：利息费用'：同批已有同口径事实（值 105127802.03 ≠ 14474584.09），保留先到者", "interest_expense 2023-12-31 '其中：利息费用'：同批已有同口径事实（值 113500129.93 ≠ 12624628.35），保留先到者", "interest_income 2024-12-31 '利息收入'：同批已有同口径事实（值 3244917681.91 ≠ 1476991223.18），保留先到者", "interest_income 2023-12-31 '利息收入'：同批已有同口径事实（值 2866725322.31 ≠ 1942301920.98），保留先到者"], "duplicate_details": []}, "extraction_gaps_written": 527, "gap_rows": 530, "accounted_gap_rows": 530, "replay_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0, "entities": 0, "facts": 0, "fact_gaps": 0, "metric_dict": 0, "xbrl_facts": 0}, "replay": {"written": 0, "superseded": 0, "rejected_conflicts": 4, "duplicates": 158, "gaps": 0, "unresolved_cells": 0, "conflict_details": ["interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选", "interest_expense: 异值冲突：现有来源权威度更高或相同，拒收候选", "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选", "interest_income: 异值冲突：现有来源权威度更高或相同，拒收候选"], "duplicate_details": ["cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者", "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者", "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者", "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者", "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者", "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者", "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者", "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者", "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者", "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者", "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者", "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者", "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者", "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者", "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者", "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者", "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者", "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者", "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者", "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者", "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者", "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者", "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者", "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者", "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2024-12-31 '其他综合收益'：库内已有同值事实，保留先到者", "accumulated_other_comprehensive 2023-12-31 '其他综合收益'：库内已有同值事实，保留先到者", "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者", "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者", "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者", "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者", "total_equity 2024-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者", "total_equity 2023-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者", "cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者", "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者", "other_receivables 2024-12-31 '其他应收款'：库内已有同值事实，保留先到者", "other_receivables 2023-12-31 '其他应收款'：库内已有同值事实，保留先到者", "inventories 2024-12-31 '存货'：库内已有同值事实，保留先到者", "inventories 2023-12-31 '存货'：库内已有同值事实，保留先到者", "other_current_assets 2024-12-31 '其他流动资产'：库内已有同值事实，保留先到者", "other_current_assets 2023-12-31 '其他流动资产'：库内已有同值事实，保留先到者", "total_current_assets 2024-12-31 '流动资产合计'：库内已有同值事实，保留先到者", "total_current_assets 2023-12-31 '流动资产合计'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者", "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者", "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者", "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "total_noncurrent_assets 2024-12-31 '非流动资产合计'：库内已有同值事实，保留先到者", "total_noncurrent_assets 2023-12-31 '非流动资产合计'：库内已有同值事实，保留先到者", "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者", "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者", "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者", "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者", "contract_liabilities 2024-12-31 '合同负债'：库内已有同值事实，保留先到者", "contract_liabilities 2023-12-31 '合同负债'：库内已有同值事实，保留先到者", "other_payables 2024-12-31 '其他应付款'：库内已有同值事实，保留先到者", "other_payables 2023-12-31 '其他应付款'：库内已有同值事实，保留先到者", "total_current_liabilities 2024-12-31 '流动负债合计'：库内已有同值事实，保留先到者", "total_current_liabilities 2023-12-31 '流动负债合计'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "total_noncurrent_liabilities 2024-12-31 '非流动负债合计'：库内已有同值事实，保留先到者", "total_noncurrent_liabilities 2023-12-31 '非流动负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者", "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者", "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者", "total_equity 2024-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者", "total_equity 2023-12-31 '所有者权益（或股东权 益）合计'：库内已有同值事实，保留先到者", "total_operating_revenue 2024-12-31 '一、营业总收入'：库内已有同值事实，保留先到者", "total_operating_revenue 2023-12-31 '一、营业总收入'：库内已有同值事实，保留先到者", "total_revenue 2024-12-31 '其中：营业收入'：库内已有同值事实，保留先到者", "total_revenue 2023-12-31 '其中：营业收入'：库内已有同值事实，保留先到者", "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者", "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者", "cost_of_revenue 2024-12-31 '其中：营业成本'：库内已有同值事实，保留先到者", "cost_of_revenue 2023-12-31 '其中：营业成本'：库内已有同值事实，保留先到者", "interest_expense 2024-12-31 '利息支出'：库内已有同值事实，保留先到者", "interest_expense 2023-12-31 '利息支出'：库内已有同值事实，保留先到者", "fee_commission_expense 2024-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者", "fee_commission_expense 2023-12-31 '手续费及佣金支出'：库内已有同值事实，保留先到者", "marketing 2024-12-31 '销售费用'：库内已有同值事实，保留先到者", "marketing 2023-12-31 '销售费用'：库内已有同值事实，保留先到者", "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者", "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者", "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者", "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 '三、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "operating_income 2023-12-31 '三、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "income_before_tax 2024-12-31 '四、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者", "income_before_tax 2023-12-31 '四、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者", "net_income 2024-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "net_income 2023-12-31 '五、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者", "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者", "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者", "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者", "total_revenue 2024-12-31 '一、营业收入'：库内已有同值事实，保留先到者", "total_revenue 2023-12-31 '一、营业收入'：库内已有同值事实，保留先到者", "marketing 2024-12-31 '销售费用'：库内已有同值事实，保留先到者", "marketing 2023-12-31 '销售费用'：库内已有同值事实，保留先到者", "general_and_administrative 2024-12-31 '管理费用'：库内已有同值事实，保留先到者", "general_and_administrative 2023-12-31 '管理费用'：库内已有同值事实，保留先到者", "research_and_development 2024-12-31 '研发费用'：库内已有同值事实，保留先到者", "research_and_development 2023-12-31 '研发费用'：库内已有同值事实，保留先到者", "interest_expense 2024-12-31 '其中：利息费用'：库内已有同值事实，保留先到者", "interest_expense 2023-12-31 '其中：利息费用'：库内已有同值事实，保留先到者", "interest_income 2024-12-31 '利息收入'：库内已有同值事实，保留先到者", "interest_income 2023-12-31 '利息收入'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 '二、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "operating_income 2023-12-31 '二、营业利润（亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "income_before_tax 2024-12-31 '三、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者", "income_before_tax 2023-12-31 '三、利润总额（亏损总额以\"－\"号填 列）'：库内已有同值事实，保留先到者", "net_income 2024-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "net_income 2023-12-31 '四、净利润（净亏损以\"－\"号填列）'：库内已有同值事实，保留先到者", "basic_eps 2024-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者", "basic_eps 2023-12-31 '（一）基本每股收益(元/股)'：库内已有同值事实，保留先到者", "diluted_eps 2024-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者", "diluted_eps 2023-12-31 '（二）稀释每股收益(元/股)'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者", "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者", "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者", "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者", "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "capital_expenditure 2024-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者", "capital_expenditure 2023-12-31 '购建固定资产、无形资产和其他长期 资产支付的现金'：库内已有同值事实，保留先到者", "cfi_investing 2024-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfi_investing 2023-12-31 '投资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cash_dividends_paid 2024-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者", "cash_dividends_paid 2023-12-31 '分配股利、利润或偿付利息支付的现 金'：库内已有同值事实，保留先到者", "cff_financing 2024-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cff_financing 2023-12-31 '筹资活动产生的现金流量净额'：库内已有同值事实，保留先到者", "net_change_in_cash 2024-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者", "net_change_in_cash 2023-12-31 '五、现金及现金等价物净增加额'：库内已有同值事实，保留先到者", "cash_at_end_of_period 2024-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者", "cash_at_end_of_period 2023-12-31 '六、期末现金及现金等价物余额'：库内已有同值事实，保留先到者"]}, "warnings": ["跨页续表合并：表124 → 表123，页[59]", "跨页续表合并：表126 → 表123，页[60]", "跨页续表合并：表128 → 表123，页[61]", "跨页续表合并：表131 → 表129，页[62]", "跨页续表合并：表133 → 表129，页[63]", "跨页续表合并：表136 → 表134，页[64]", "跨页续表合并：表138 → 表134，页[65]", "跨页续表合并：表141 → 表139，页[66]", "跨页续表合并：表144 → 表142，页[67]", "跨页续表合并：表149 → 表147，页[69]", "LLM 补充通道未启用"]}
pdf_quarter_report_period_ambiguous
[INFO] 2026-10-03 12:32:41,461 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-10-03 12:32:41,759 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_det_small.onnx
[INFO] 2026-10-03 12:32:41,760 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_det_small.onnx
[INFO] 2026-10-03 12:32:41,941 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-10-03 12:32:41,961 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\ch_ppocr_mobile_v2.0_cls_mobile.onnx
[INFO] 2026-10-03 12:32:41,961 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\ch_ppocr_mobile_v2.0_cls_mobile.onnx
[INFO] 2026-10-03 12:32:42,067 [RapidOCR] base.py:23: Using engine_name: onnxruntime
[INFO] 2026-10-03 12:32:42,124 [RapidOCR] download_file.py:60: File exists and is valid: C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_rec_small.onnx
[INFO] 2026-10-03 12:32:42,125 [RapidOCR] main.py:63: Using C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\rapidocr\models\PP-OCRv6_rec_small.onnx
{"document_id": "ashare-601318-2024", "sha256": "6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2", "pages": 346, "tables": 185, "active_facts": 54, "commit": {"written": 54, "superseded": 0, "rejected_conflicts": 2, "duplicates": 0, "gaps": 22, "unresolved_cells": 0, "conflict_details": ["long_term_debt 2024-12-31 '应付债券'：同批已有同口径事实（值 122040 ≠ 967042），保留先到者", "long_term_debt 2023-12-31 '应付债券'：同批已有同口径事实（值 135161 ≠ 964007），保留先到者"], "duplicate_details": []}, "extraction_gaps_written": 510, "gap_rows": 532, "accounted_gap_rows": 532, "replay_delta": {"documents": 0, "pages": 0, "blocks": 0, "tables": 0, "table_cells": 0, "chunks": 0, "entities": 0, "facts": 0, "fact_gaps": 0, "metric_dict": 0, "xbrl_facts": 0}, "replay": {"written": 0, "superseded": 0, "rejected_conflicts": 2, "duplicates": 54, "gaps": 0, "unresolved_cells": 0, "conflict_details": ["long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选", "long_term_debt: 异值冲突：现有来源权威度更高或相同，拒收候选"], "duplicate_details": ["cash_and_equivalents 2024-12-31 '货币资金'：库内已有同值事实，保留先到者", "cash_and_equivalents 2023-12-31 '货币资金'：库内已有同值事实，保留先到者", "goodwill 2024-12-31 '商誉'：库内已有同值事实，保留先到者", "goodwill 2023-12-31 '商誉'：库内已有同值事实，保留先到者", "property_plant_equipment 2024-12-31 '固定资产'：库内已有同值事实，保留先到者", "property_plant_equipment 2023-12-31 '固定资产'：库内已有同值事实，保留先到者", "intangible_assets 2024-12-31 '无形资产'：库内已有同值事实，保留先到者", "intangible_assets 2023-12-31 '无形资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2024-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "deferred_tax_assets 2023-12-31 '递延所得税资产'：库内已有同值事实，保留先到者", "other_assets 2024-12-31 '其他资产'：库内已有同值事实，保留先到者", "other_assets 2023-12-31 '其他资产'：库内已有同值事实，保留先到者", "total_assets 2024-12-31 '资产总计'：库内已有同值事实，保留先到者", "total_assets 2023-12-31 '资产总计'：库内已有同值事实，保留先到者", "short_term_borrowings 2024-12-31 '短期借款'：库内已有同值事实，保留先到者", "short_term_borrowings 2023-12-31 '短期借款'：库内已有同值事实，保留先到者", "accounts_payable 2024-12-31 '应付账款'：库内已有同值事实，保留先到者", "accounts_payable 2023-12-31 '应付账款'：库内已有同值事实，保留先到者", "deposits 2024-12-31 '吸收存款'：库内已有同值事实，保留先到者", "deposits 2023-12-31 '吸收存款'：库内已有同值事实，保留先到者", "long_term_debt 2024-12-31 '长期借款'：库内已有同值事实，保留先到者", "long_term_debt 2023-12-31 '长期借款'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2024-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "deferred_tax_liabilities 2023-12-31 '递延所得税负债'：库内已有同值事实，保留先到者", "total_liabilities 2024-12-31 '负债合计'：库内已有同值事实，保留先到者", "total_liabilities 2023-12-31 '负债合计'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2024-12-31 '资本公积'：库内已有同值事实，保留先到者", "additional_paid_in_capital 2023-12-31 '资本公积'：库内已有同值事实，保留先到者", "retained_earnings 2024-12-31 '未分配利润'：库内已有同值事实，保留先到者", "retained_earnings 2023-12-31 '未分配利润'：库内已有同值事实，保留先到者", "minority_interest 2024-12-31 '少数股东权益'：库内已有同值事实，保留先到者", "minority_interest 2023-12-31 '少数股东权益'：库内已有同值事实，保留先到者", "total_equity 2024-12-31 '股东权益合计'：库内已有同值事实，保留先到者", "total_equity 2023-12-31 '股东权益合计'：库内已有同值事实，保留先到者", "investment_income 2024-12-31 '投资收益'：库内已有同值事实，保留先到者", "investment_income 2023-12-31 '投资收益'：库内已有同值事实，保留先到者", "other_income 2024-12-31 '其他收益'：库内已有同值事实，保留先到者", "other_income 2023-12-31 '其他收益'：库内已有同值事实，保留先到者", "operating_income 2024-12-31 '营业利润'：库内已有同值事实，保留先到者", "operating_income 2023-12-31 '营业利润'：库内已有同值事实，保留先到者", "income_before_tax 2024-12-31 '利润总额'：库内已有同值事实，保留先到者", "income_before_tax 2023-12-31 '利润总额'：库内已有同值事实，保留先到者", "net_income 2024-12-31 '净利润'：库内已有同值事实，保留先到者", "net_income 2023-12-31 '净利润'：库内已有同值事实，保留先到者", "net_income_attributable_parent 2024-12-31 '归属于母公司股东的净利润'：库内已有同值事实，保留先到者", "net_income_attributable_parent 2023-12-31 '归属于母公司股东的净利润'：库内已有同值事实，保留先到者", "basic_eps 2024-12-31 '基本每股收益'：库内已有同值事实，保留先到者", "basic_eps 2023-12-31 '基本每股收益'：库内已有同值事实，保留先到者", "diluted_eps 2024-12-31 '稀释每股收益'：库内已有同值事实，保留先到者", "diluted_eps 2023-12-31 '稀释每股收益'：库内已有同值事实，保留先到者", "cfo_operating 2024-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "cfo_operating 2023-12-31 '经营活动产生的现金流量净额'：库内已有同值事实，保留先到者", "fx_effect_on_cash 2024-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者", "fx_effect_on_cash 2023-12-31 '汇率变动对现金及现金等价物的影响'：库内已有同值事实，保留先到者"]}, "warnings": ["无文本图像页 346 OCR 无输出，保留原页和图像；未生成可检索文本", "跨页续表合并：表38 → 表37，页[63]", "跨页续表合并：表80 → 表79，页[156]", "跨页续表合并：表81 → 表79，页[157]", "跨页续表合并：表83 → 表82，页[159]", "跨页续表合并：表87 → 表86，页[163]", "LLM 补充通道未启用"]}
运行硬门：PDF真实人工网格两通道
运行硬门：严格真库：来源/版本链/并发/冲突账目
{"schema_version": "p2-evaluation-v1", "dataset_id": "p2-data-pilot-v2", "status": "incomplete", "metrics": {"counts": {"match": 166, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [166, 166], "coverage": [166, 166], "end_to_end_exact": [166, 166]}, "slices": {"document_id": {"ashare-000001-2024": {"counts": {"match": 40, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [40, 40], "coverage": [40, 40], "end_to_end_exact": [40, 40]}, "ashare-600519-2024": {"counts": {"match": 70, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [70, 70], "coverage": [70, 70], "end_to_end_exact": [70, 70]}, "ashare-601318-2024": {"counts": {"match": 50, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [50, 50], "coverage": [50, 50], "end_to_end_exact": [50, 50]}, "msft-2025": {"counts": {"match": 6, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [6, 6], "coverage": [6, 6], "end_to_end_exact": [6, 6]}}, "market": {"A_SHARE": {"counts": {"match": 160, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [160, 160], "coverage": [160, 160], "end_to_end_exact": [160, 160]}, "SEC": {"counts": {"match": 6, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [6, 6], "coverage": [6, 6], "end_to_end_exact": [6, 6]}}, "split": {"development": {"counts": {"match": 166, "mismatch": 0, "no_data": 0, "unscored": 0}, "returned_precision": [166, 166], "coverage": [166, 166], "end_to_end_exact": [166, 166]}}}, "checks": {"returned_precision": true, "coverage": true, "end_to_end_exact": true, "market_slices": true, "serious_errors_zero": true, "runtime_gates": true}, "official_within_tolerance": [6, 6], "readiness": ["试运行集不能关闭 P2", "缺少绑定 manifest SHA256 的人工审批", "核心集须有 SEC/A股各10份年报", "可评分事实不足400条或有文档不足20条", "文档级未见 holdout 不足20%", "官方双来源可比较事实不足100条（辅助来源不计入）"], "serious_errors": []}
实测记录：C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\expanded-evaluation-v2\report.md

```

## 完整评测证据封存：代码、全部原文、manifest、审计输入与回滚同源复核

- 开始时间（UTC）：`2026-10-03T04:36:11+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-seal.py`
- 退出码：`0`

```text
{
  "checks": {
    "production_code_unchanged": true,
    "evaluator_code_unchanged": true,
    "frozen_manifest_unchanged": true,
    "all_audit_inputs_unchanged": true,
    "audit_script_unchanged": true,
    "all_166_cases_returned": true,
    "transaction_rollback_unchanged": true
  },
  "summary": {
    "schema_version": "p2-evaluation-v1",
    "dataset_id": "p2-data-pilot-v2",
    "status": "incomplete",
    "metrics": {
      "counts": {
        "match": 166,
        "mismatch": 0,
        "no_data": 0,
        "unscored": 0
      },
      "returned_precision": [
        166,
        166
      ],
      "coverage": [
        166,
        166
      ],
      "end_to_end_exact": [
        166,
        166
      ]
    },
    "slices": {
      "document_id": {
        "ashare-000001-2024": {
          "counts": {
            "match": 40,
            "mismatch": 0,
            "no_data": 0,
            "unscored": 0
          },
          "returned_precision": [
            40,
            40
          ],
          "coverage": [
            40,
            40
          ],
          "end_to_end_exact": [
            40,
            40
          ]
        },
        "ashare-600519-2024": {
          "counts": {
            "match": 70,
            "mismatch": 0,
            "no_data": 0,
            "unscored": 0
          },
          "returned_precision": [
            70,
            70
          ],
          "coverage": [
            70,
            70
          ],
          "end_to_end_exact": [
            70,
            70
          ]
        },
        "ashare-601318-2024": {
          "counts": {
            "match": 50,
            "mismatch": 0,
            "no_data": 0,
            "unscored": 0
          },
          "returned_precision": [
            50,
            50
          ],
          "coverage": [
            50,
            50
          ],
          "end_to_end_exact": [
            50,
            50
          ]
        },
        "msft-2025": {
          "counts": {
            "match": 6,
            "mismatch": 0,
            "no_data": 0,
            "unscored": 0
          },
          "returned_precision": [
            6,
            6
          ],
          "coverage": [
            6,
            6
          ],
          "end_to_end_exact": [
            6,
            6
          ]
        }
      },
      "market": {
        "A_SHARE": {
          "counts": {
            "match": 160,
            "mismatch": 0,
            "no_data": 0,
            "unscored": 0
          },
          "returned_precision": [
            160,
            160
          ],
          "coverage": [
            160,
            160
          ],
          "end_to_end_exact": [
            160,
            160
          ]
        },
        "SEC": {
          "counts": {
            "match": 6,
            "mismatch": 0,
            "no_data": 0,
            "unscored": 0
          },
          "returned_precision": [
            6,
            6
          ],
          "coverage": [
            6,
            6
          ],
          "end_to_end_exact": [
            6,
            6
          ]
        }
      },
      "split": {
        "development": {
          "counts": {
            "match": 166,
            "mismatch": 0,
            "no_data": 0,
            "unscored": 0
          },
          "returned_precision": [
            166,
            166
          ],
          "coverage": [
            166,
            166
          ],
          "end_to_end_exact": [
            166,
            166
          ]
        }
      }
    },
    "checks": {
      "returned_precision": true,
      "coverage": true,
      "end_to_end_exact": true,
      "market_slices": true,
      "serious_errors_zero": true,
      "runtime_gates": true
    },
    "official_within_tolerance": [
      6,
      6
    ],
    "readiness": [
      "试运行集不能关闭 P2",
      "缺少绑定 manifest SHA256 的人工审批",
      "核心集须有 SEC/A股各10份年报",
      "可评分事实不足400条或有文档不足20条",
      "文档级未见 holdout 不足20%",
      "官方双来源可比较事实不足100条（辅助来源不计入）"
    ],
    "serious_errors": []
  },
  "actual_facts": 387,
  "runtime_gates": [
    {
      "name": "PDF真实人工网格两通道",
      "exit_code": 0
    },
    {
      "name": "严格真库：来源/版本链/并发/冲突账目",
      "exit_code": 0
    }
  ],
  "hashes": {
    "production": "f47fb427be3355c213455eafba2df621c537bf981956d35edec7413f5e4a0cd4",
    "evaluator": "4b89f1322308c902090484d15d94ebfff1e9d55755e52c0478616a52ae38eac8",
    "manifest": "fc4463a0b5424d324c4c3c9d7c80eb4279b6e3777120ff65f620779a2f1fb641",
    "audit_json": "35cf321f7e93a2d8215f047ac107cf9524eaeba0d2aeb04cb9ab5f5752ce90c0",
    "summary.json": "052349c13718bbcfb3d66b06a8d4b2d7efd96f339800df8aa73c11d0f5dd3afd",
    "details.json": "44b031bf1bf4b08d52b82e6bdb005737f9f19fff8a97e87c6e5e2a1f66b83a45",
    "cases.csv": "592c08af4c248a22e5810f93f6a06831c3af4a6f324b910f80c51af1af729bfa",
    "report.md": "3dc764d65e7ba1f4b3b401adab8fc51e50879ccf06f24c306671ac9043d7e782"
  }
}

```

## 完整业务硬门原始结果抽核：PDF两通道与39条严格真库测试

- 开始时间（UTC）：`2026-10-03T04:36:16+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -c 'import json,pathlib; d=json.loads(pathlib.Path("docs/reviews/p2-data-evaluation-v1/details.json").read_bytes()); print("actual_facts",len(d["actual_facts"])); print("documents",[(r["document_id"],r["active_facts"]) for r in d["documents"]]); print("rollback_same",d["rollback_counts"]["before"]==d["rollback_counts"]["after"]); [print(g["name"],g["exit_code"],g["stdout"],g["stderr"]) for g in d["gates"]]'`
- 退出码：`0`

```text
actual_facts 387
documents [('msft-2025', 75), ('ashare-000001-2024', 100), ('ashare-600519-2024', 158), ('ashare-601318-2024', 54)]
rollback_same True
PDF真实人工网格两通道 0 Consider using the pymupdf_layout package for a greatly improved page layout analysis.
{"case": "pdf-01", "human_label": "healthy", "needs_review": false, "rule_candidates": 44, "llm_candidates": 42, "independent_suggestions": 136, "rejected_suggestions": 94, "example": [{"metric": "cash_and_equivalents", "value": "59295822956.89", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "69070136376.12", "source_cell": [2, 3]}]}
{"case": "pdf-02", "human_label": "healthy", "needs_review": false, "rule_candidates": 40, "llm_candidates": 38, "independent_suggestions": 79, "rejected_suggestions": 41, "example": [{"metric": "cash_and_equivalents", "value": "77252079198.82", "source_cell": [2, 2]}, {"metric": "cash_and_equivalents", "value": "72639127443.08", "source_cell": [2, 3]}]}
{"case": "pdf-03", "human_label": "healthy", "needs_review": false, "rule_candidates": 32, "llm_candidates": 32, "independent_suggestions": 93, "rejected_suggestions": 61, "example": [{"metric": "total_operating_revenue", "value": "174144069958.25", "source_cell": [1, 2]}, {"metric": "total_operating_revenue", "value": "150560330316.45", "source_cell": [1, 3]}]}
{"case": "pdf-04", "human_label": "healthy", "needs_review": false, "rule_candidates": 22, "llm_candidates": 22, "independent_suggestions": 51, "rejected_suggestions": 29, "example": [{"metric": "total_revenue", "value": "94526736836.41", "source_cell": [1, 2]}, {"metric": "total_revenue", "value": "81415570788.59", "source_cell": [1, 3]}]}
{"case": "pdf-05", "human_label": "healthy", "needs_review": false, "rule_candidates": 10, "llm_candidates": 6, "independent_suggestions": 61, "rejected_suggestions": 55, "example": [{"metric": "cfo_operating", "value": "92463692168.43", "source_cell": [27, 2]}, {"metric": "cfo_operating", "value": "66593247721.09", "source_cell": [27, 3]}]}
{"case": "pdf-06", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-07", "human_label": "healthy", "needs_review": false, "rule_candidates": 14, "llm_candidates": 10, "independent_suggestions": 50, "rejected_suggestions": 40, "example": [{"metric": "cfo_operating", "value": "36826593268.70", "source_cell": [11, 2]}, {"metric": "cfo_operating", "value": "28896651387.31", "source_cell": [11, 3]}]}
{"case": "pdf-08", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-09", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 5, "rejected_suggestions": 5, "example": []}
{"case": "pdf-10", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 9, "rejected_suggestions": 9, "example": []}
{"case": "pdf-11", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-12", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 6, "rejected_suggestions": 6, "example": []}
{"case": "pdf-13", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-14", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 7, "rejected_suggestions": 7, "example": []}
{"case": "pdf-15", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 20, "rejected_suggestions": 20, "example": []}
{"case": "pdf-16", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 20, "rejected_suggestions": 20, "example": []}
{"case": "pdf-17", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-18", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 4, "rejected_suggestions": 4, "example": []}
{"case": "pdf-19", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 16, "rejected_suggestions": 16, "example": []}
{"case": "pdf-20", "human_label": "healthy", "needs_review": false, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 6, "rejected_suggestions": 6, "example": []}
{"case": "pdf-21", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-22", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 11, "rejected_suggestions": 11, "example": []}
{"case": "pdf-23", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-24", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 60, "rejected_suggestions": 60, "example": []}
{"case": "pdf-25", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 22, "rejected_suggestions": 22, "example": []}
{"case": "pdf-26", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 12, "rejected_suggestions": 12, "example": []}
{"case": "pdf-27", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 58, "rejected_suggestions": 58, "example": []}
{"case": "pdf-28", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 36, "rejected_suggestions": 36, "example": []}
{"case": "pdf-29", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 14, "rejected_suggestions": 14, "example": []}
{"case": "pdf-30", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 45, "rejected_suggestions": 45, "example": []}
{"case": "pdf-31", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 44, "rejected_suggestions": 44, "example": []}
{"case": "pdf-32", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-33", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-34", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 59, "rejected_suggestions": 59, "example": []}
{"case": "pdf-35", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 54, "rejected_suggestions": 54, "example": []}
{"case": "pdf-36", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 1, "rejected_suggestions": 1, "example": []}
{"case": "pdf-37", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 22, "rejected_suggestions": 22, "example": []}
{"case": "pdf-38", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 56, "rejected_suggestions": 56, "example": []}
{"case": "pdf-39", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 8, "rejected_suggestions": 8, "example": []}
{"case": "pdf-40", "human_label": "fragmented", "needs_review": true, "rule_candidates": 0, "llm_candidates": 0, "independent_suggestions": 33, "rejected_suggestions": 33, "example": []}
{"counts": {"healthy": 20, "fragmented": 20, "fragmented_with_rule_candidates": 0, "fragmented_with_grounded_llm_candidates": 0, "healthy_rejected_by_gate": 0, "fragmented_received_suggestions": 20}, "fragment_leaks": [], "status": "passed"}
 
严格真库：来源/版本链/并发/冲突账目 0 .......................................                                  [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
39 passed, 1008 deselected, 1 warning in 21.81s
 

```

## 封存提交后原字节复核：Git对象与工作树、代码及manifest摘要全部一致

- 开始时间（UTC）：`2026-10-03T04:43:07+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data-postcommit-check.py`
- 退出码：`0`

```text
{
  "verified_commit": "1d4aa0667096b11003a55195982800113aee28e2",
  "checks": {
    "summary.json_git_blob": true,
    "summary.json_worktree_bytes": true,
    "details.json_git_blob": true,
    "details.json_worktree_bytes": true,
    "cases.csv_git_blob": true,
    "cases.csv_worktree_bytes": true,
    "report.md_git_blob": true,
    "report.md_worktree_bytes": true,
    "manifest_git_blob": true,
    "production_same": true,
    "evaluator_same": true
  }
}

```
