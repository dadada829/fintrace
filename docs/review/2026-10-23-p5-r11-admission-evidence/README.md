# R11 首批离线开发准入证据

本批接续既有 P1～P6 本人意见，新增独立标签 **0**。五份 HTML 原件通过现有
`parse_document → store_document` 写入新建专用开发库，再以受限只读角色回读；
没有改写 P3 保护源、既有公开副本、旧快照、旧报告或签核。

## 最终结果

六案中 **4 案准入、2 案暂缓**。准入的是 Faraday Future、Canoo、Mullen、AGBA
的审计师持续经营直接结论。各保存前驱/后继输入和报告，**48 项规则结果：4 触发、44 未评估**；
只有 R11 从未评估变为触发，无关规则的结果、原因、输入及算式不变，未绑定数字 **0**。
这是单规则披露开发输入，不是完整财务报告验收或 M4/M5。

SunPower 的完整直接陈述含 `Note 1`；现有 TextNumber 没有附注编号类型，保持未决，
未截取含编号句的局部从句规避分类。Lottery.com 的意见在图片里，现有助手视觉转录不升格为
运行原文。两者原本人正例标签保留，不转为负例，也不要求重新确认旧判断。

原件合计 **16,823,849 字节**，实际库内 **9,749 块、7,487 切片、673 表、105,314 格**。
完整审计报告邻域 **155 块**。其中 **8 张排版表**未被既有摄取过滤规则写入 L1，完整原件
网格及摘要另行保存并标明 `persisted_in_l1=false`，没有冒充实际落库表。
Canoo 的独立排版主表标题未被现有解析器提升为 statement；本批仅据真实相邻标题/主表
的美元口径界定披露范围，保存表号和网格摘要，不改变 authority 或准入任何表格数值事实。

运行引用仅为真实段落中的**完整直接结论句**。完整原段落、财报审计意见、报告标题至签署
边界和表格上下文全部保留；整段的附注编号/其他数字没有被标成已获运行资格。
引用的真实 doc/block/chunk、块内区间和切片内区间均已回查，不拼接句子或删除句内数字。

原开发标签登记与新库摄取的文档 UUID 不同，[identity-map.json](identity-map.json)按同一
case_id/文件摘要显式映射五项身份；不修改原 Gold，不新增样本，不把数据库副本计作新原件。
全局独立开发标签仍为 **64（26 正、38 负）**，逐规则仍缺 **42 正、34 负**；
消费清单仍为 **42 文件、39 家族**，17 项 R07/R08 运行缺口保持开放。

## 验证与复跑

本次定向检查 **11 通过、0 失败、0 跳过**，覆盖真实结论、附注编号拒绝、上下文缺失/改写、
错误期间、切片不符、图片来源边界及撤去资格后的未评估。离线逐字重放、实际只读环境
全表/结构冻结复核、完整段落/切片回读及五项标签身份映射均通过。
产品源码/迁移未修改；未无故重跑全量。模型发送、未见读取、新财务事实准入均 **0**。

仓库根执行：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-r11-admission-evidence/admit.py --check
backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-r11-admission-evidence/register.py --check-db
backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-23-p5-r11-admission-evidence/test_admission.py -q --override-ini addopts=''
backend/.venv/Scripts/python.exe docs/review/2026-10-23-p5-r11-admission-evidence/verify.py
```

数据库复核依赖本机已保留的私有 reader.env；缺失即失败，不回落到应用写库或 P3 原库。
`--initialize` 是本批历史建库入口；已有冻结摄取记录会拒绝再次建库。
开发库和只读角色保留以供复查，不宣称已清理；生产仍关闭。

- [来源及完整上下文](sources.json)、[实际摄取计数](ingestion.json)
- [只读环境冻结](reader-binding.json)、[生产实现及前置证据绑定](input-manifest.json)
- [逐案及完整分母](summary.json)、[离线重放](offline-replay.log)
- [实际数据库复核](readonly-check.log)、[定向检查](tests.log)

下一步继续处理其余 R09/R08 表格事实及 R07 来源准入；附注编号和图片若需扩展运行资格，
按既有决策流程另列具体方案，不以本批正例自动改变契约或阈值。
