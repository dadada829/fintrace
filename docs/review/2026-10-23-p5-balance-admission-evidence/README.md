# D4 商誉／库存事实准入与算式重放

承接本人已确认的 S1～S4，**14 条表格事实**通过 P2 Committer 及 P5 源格／行片资格校验，
形成 **3 份开发快照、4 案计算输入**。本轮新增独立标签 **0**，阈值选择 **0**；
限定报告共 **72 项规则、72 项未评估**，没有将计算完整当成触发、无需提醒或质量通过。

## 实际准入

| 案例 | 本批实际事实 | 由快照复算的结果 | 运行判断 |
| --- | --- | --- | --- |
| S1/S2 Tesla FY2024 原件两个年末 | 两期商誉、含非控股权益的合并 Total Equity，共 4 条 | 244/73,617 = 0.3314%；253/63,367 = 0.3993% | 缺阈值，未评估；本人原正例保留 |
| S3 Target FY2022 及 FY2021 辅助原件 | 3 个库存时点、2 期成本，共 5 条 | 59.6162→60.6475 天，增加 1.0313 天 | 缺阈值，未评估 |
| S4 Kohl’s FY2022 及 FY2021 辅助原件 | 3 个库存时点、2 期成本，共 5 条 | 90.0213→99.3796 天，增加 9.3583 天 | 缺阈值，未评估 |

五份均为已曝光原件，通过原生 `submit_job → IngestRuntime`（embed=False）摄取；
原件正文由真实成功任务保留在库内。冻结开发格子清单逐项验证文件／整表／整行摘要、
原格、inline 概念、无分部上下文、发行人 CIK、完整期间、币种及倍率，再经唯一
`commit_facts` 入口写入。**不是通用规则抽取器自动覆盖率成绩**；没有扩展全局别名或
用人工直接 INSERT 绕过 P2 事实入口。inline 证明来自同一原件，不冒充独立 XBRL 交叉校验。

专用新库实际 **5 文档、5 成功摄取任务、4,431 块、4,607 切片、681 表、65,183 格**；
**14 事实、0 fact_gaps、0 向量**，保留原件 **12,263,347 字节**。受限只读角色的默认
只读、无表／schema／数据库写权限及完整结构／内容指纹已按既有环境协议核验。
三份快照均由原 `read_snapshot` 入口生成，库内原件逐字匹配登记原件。

Tesla 分母逐期与归母权益＋非控股权益勾稽；不使用 72,913／62,634 代替
73,617／63,367。Kohl’s 的事实保存显示值 2,590／3,067／3,189 等及百万倍率，
没有将已换算美元的候选值再次乘百万。来源 authority 使用现有函数结果，不人为提升。
Target 与 Kohl’s 均为连续 364 天年度，成本组成不同，不能据本批合并选择统一阈值。

四案复用原 case_id，原 Gold 文档 UUID 与新库实际 UUID 在 identity-map.json 显式映射；
同一原件副本不增加来源文件／家族或独立标签。真实独立开发标签仍 **64（26 正、38 负）**，
逐规则仍缺 **42 正、34 负**，来源消费仍 **42 文件／39 家族**。本批表格事实不消除
三份原开发目标的既有 **17 项 R07/R08 运行缺口**。

## 验证与剩余条件

**12 项定向检查全通过**：真实候选、归母权益误替、期间误标、Kohl’s 倍率二次换算、
异文件复用和不自动选择阈值。原生产库存算式与 Decimal28 结果从实际快照重放，
另以 Fraction 核对四案，**4/4 通过**；离线输入／报告逐字重放与真实只读环境／快照回查通过。
未绑定数字 **0**。产品源码／迁移未修改，未无故重跑全量；模型发送、未见读取均 **0**。

每份 coverage.json 保留通用输入盘点器的原输出，其中 label_gaps 是工具初始提示，
不作为本批或全局独立标签统计；实际本人意见／Gold 绑定来自上轮已封存记录。
本批仅使 R09/R08 计算输入齐全，不选择阈值，不迁移旧报告／签核，也不宣称 M4/M5。
专用开发库与只读角色保留供回查，生产仍关闭。R07 客户应收的段落来源资格、R11
附注编号／图片文本资格、同业及其他规则配额继续开放。

仓库根复跑：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-balance-admission-evidence/replay.py --check
backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-balance-admission-evidence/run.py --check-db
backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-23-p5-balance-admission-evidence/test_admission.py -q --override-ini addopts=''
backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-balance-admission-evidence/verify.py
```

数据库检查需要本机本批私有 reader.env，缺失即失败，不回退其他库；已有冻结摄取记录
拒绝重新建库或写入。生产实现、原意见／展示摘要由 input-manifest.json 绑定，相关变化后需
重新判断资格，不能复用旧结果。

- [实际摄取与 Committer 结果](ingestion.json)、[实际只读计数](source-readback.json)
- [环境冻结](reader-binding.json)、[实现／原意见绑定](input-manifest.json)
- [四案算式与事实链](calculations.json)、[完整结果分母](summary.json)
- [离线重放](offline-check.log)、[实际数据库复核](readonly-check.log)、[定向检查](tests.log)
