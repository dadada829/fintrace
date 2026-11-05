# P7 前端 F1a：已发布报告阅读（实施与验证记录）

- 日期：2026-11-03（Asia/Shanghai）。
- 依据：[P7 总体方案](2026-10-24-p7-master-plan.md) §5 WP03、[P7 前端实施方案](../plans/2026-11-02-p7-frontend-implementation-plan.md) §7 F1a、[F1a 实施计划](2026-11-03-p7-frontend-f1a-implementation-plan.md)、[F0 交付](2026-11-02-p7-frontend-f0.md)、用户 2026-11-03 批准的设计方向。
- 工作区：`.worktrees/p7-frontend-f0`，分支 `codex/p7-frontend-f0`，基线提交 `06d084d`。主工作区未改动。
- 状态：**F1a 工程退出条件满足**；F1b/F1c/F2/F3/F4 未开始，P7 正式验收门未触及。

## 1. 交付范围

| 项 | 内容 |
| --- | --- |
| 报告入口 | 任务列表“已发布”改为 `阅读报告` 链接；授权仍由服务端逐请求判定，入口不预判权限 |
| 报告身份 | Run、报告键、制品 ID、版本、读取契约、载荷契约、发布/字节摘要、字节大小、决定 ID、冻结输入/政策/证据身份、政策依据 |
| 分析范围 | 主体、口径、币种、期间、依据文档（doc_id、原件摘要、版本、来源类型、解析器版本） |
| 结论与发现 | `findings`（assertion/severity/verified/evidence_strength/claim_ids/citation_ids）、命题（statement/status/reason）、支持证据与反证（`evidence[].polarity`）、风险排序；无发现时如实说明 |
| 规则结果 | `rules[]` 的 code/version/period/outcome/reason/explanation/inputs/measures/peer_comparison；未评估显示原因，不当作通过 |
| 数值与依赖 | 全部 `claims[]`；金额/单位/币种/scale/期间/来源类型/公式身份；展开后读取 `/claims/{id}` 的输入事实与直接来源 |
| 证据与引用 | `citations[]` 的引用身份、supports、来源文档与摘要、表序/行列/表头或页/锚点、原文片段、关联数值；明确标注精确定位属 F1b/F1c |
| 未评估与限制 | 章节状态与原因、input_gaps、gaps、external_failures、政策变更、客户应收方法（含信息截止日与原文精度） |
| 报告正文 | 服务端 `p5-markdown-v1` 的受控渲染（标题/列表/段落/code/粗体/claim 锚点），不执行 HTML |
| 状态区分 | 加载、未发布、不存在或无权、权限不足、会话失效、服务不可用、版本不兼容、结构不兼容；404 在用户仍有 run 查看权时用快照状态细分 |
| 设计系统 | 浅色纸面、冷灰外壳、`#1A56B8` 强调色、细线、tabular-nums、4px 间距、32/4/999 圆角；桌面 ≥1200px 目录+正文，窄屏单栏 |
| F0 小范围统一 | 任务类型/阶段中文化、短时间格式、长标识换行、表格可换行与数字对齐、表单边界 `--rule-strong`、未登录隐藏导航、状态页返回任务 |

未新增或修改后端产品代码、API 契约、配置默认值或迁移；未启用报告导出；未引入 Tailwind、组件库、图标库或新依赖。

## 2. 真实契约核对（关键修正）

| 位置 | 原实现（错误） | 实际契约 | 处理 |
| --- | --- | --- | --- |
| payload 版本 | 读 `payload.schema_version` → 真实响应为“未知” | `payload.report.schema_version`（`p5-diligence-report-v2/v3`） | `reportPayloadVersion()` 改为读 report；新增单测 |
| 规则结果 | `evaluations[].triggered/finding_ids` | `rules[].outcome/reason/explanation/measures` | 重写 `RuleResults`，删除臆造字段 |
| 发现 | `finding.title/conclusion/evidence_ids/counter_evidence_ids/hypothesis_ids` | `finding.assertion/severity/verified/claim_ids/citation_ids` + `hypotheses[].evidence[].polarity` | 重写 `FindingsList/FindingCard` |
| 数值单位 | `×10^scale` | `scale` 是单位倍数（如 1000000），不是指数 | 显示“单位倍数 ×1,000,000”，不做乘法 |
| claim 请求 | `fetchClaim(claimId, runId)` | `(runId, claimId)` | 修正并加 URL 顺序回归测试（浏览器实测 URL 已记录） |
| Hooks | `ReportPayload` 提前 return 后调 `useState`；页面/依赖面板 effect 内同步 setState | React Hooks 规则 | `useMemo` 前置、keyed state + 异步 setState；ESLint 零告警 |
| 报告授权 | — | `view_report_content` + ReportGrant `read`；与 `report_export` 解耦 | 集成测试在无 `report_export` 的隔离环境读取成功 |

## 3. 设计方向与 Skills 的实际作用

| Skill | 采用内容 | 未采用/限制 |
| --- | --- | --- |
| `impeccable` | Operate 模式（克制、任务优先）、Nielsen 评分与认知负荷审查、`critique` 报告结构、状态文字标签、焦点/错误恢复 | 引擎二进制未下载，`context/detect/live` 未运行；未生成 `.impeccable` 快照 |
| `ui-ux-pro-max` | `Financial Trust`（IBM Plex Sans 作为可选拉丁字形，未下载）、表格横向滚动、长标识断行、65–75ch 正文、焦点可见、颜色不单独承载状态、Data-Dense Dashboard 的 drill-down 结构 | 设计系统模式两次误路由到 “Hero + Features + CTA”，已按 Skill 规则判为无效匹配并改用细分检索 |
| `frontend-design` | 视觉方向来自“审计工作底稿/申报文书”：固定元数据条、细线、等宽标识、tabular 数字、单一强调色；避免模板化卡片、全大写标签、入场动效 | 未引入展示字体/动效；未做营销页式 hero |

技能 vendor 文件保留在 `.agents/skills/`（5.9 MB，未纳入本次提交），来源与提交哈希见该目录 `README.md`。

## 4. 验证（本轮实际执行）

环境：Windows / Node 24.19.0 / npm 11.17.0 / Next 16.4.3 / Chrome 156.0.8078.74；隔离 schema `p7_fe_dev_364160bcdd8c46dea1d0d3e1054ceac0`（最终候选；验证后已删除）；真实 FastAPI + 同源入口 `127.0.0.1:3000`。

```powershell
# 前端静态与构建
npx tsc --noEmit                                   # 0 error
npx eslint .                                       # 0 error / 0 warning
npx vitest run                                     # 6 files, 69 passed
npx next build                                     # 成功；/reports/[runId] 动态路由
python ../scripts/export_p7_openapi.py --check     # 退出码 0

# 真实 API（隔离环境，经 Next 同源入口）
python scripts/p7_frontend_dev_stack.py setup / serve / seed-runs / grant-reports
npm run build && npm run start
FINTRACE_DEV_MANIFEST=<M> npx vitest run --config vitest.integration.config.ts
# 25 passed | 2 expected fail（G-01、G-02 既有缺口，以 it.fails 记录）

# 浏览器
node check-f1a.mjs <M> <evidence>/browser http://127.0.0.1:3000
# Chrome 156.0.8078.74；52/52 PASS
```

结果要点：

- 真实报告：`status=degraded`，32 条规则、41 条数值（直接值 23 / 派生值 18）、23 条引用、11 个章节，0 条已核实发现；页面如实显示“未形成已核实发现；未评估规则不属于已排除风险”。
- 计算依赖：展开首个派生值触发 `GET /api/v1/p7/runs/{runId}/claims/{claimId}`（浏览器记录 URL），面板显示 3 个输入角色、单位倍数、期间、表序/行/列/表头、原文片段与公式。
- 权限：fe-owner 可读本人报告；fe-reader（有 `view_report_content` 无 read 授权）→ 权限不足；fe-peer 与随机 UUID 同为拒绝且不可区分；fe-no-run → 403；匿名 → 401；未发布 run → “尚未发布”。
- 双视口：1440×900 为 192px 目录 + 904px 正文；390×844 单栏；页面无横向溢出，宽表在区域内部滚动；移动端展开按钮 44px；键盘 Enter 可展开依赖；每页 1 个 h1；无未捕获页面错误。
- 对比度（WCAG 实算）：正文 17.13:1、次要文字 6.99:1、信息/警告/危险/成功底纹均 ≥6.6:1、白字对强调色 6.85:1；新增控件边界 `#7D899B` 对白 3.55:1（满足 3:1）。

证据目录：[2026-11-03-p7-frontend-f1a-evidence](2026-11-03-p7-frontend-f1a-evidence/)（JUnit、浏览器结果 JSON、12 张双视口截图、浏览器检查脚本）。已扫描，不含测试令牌。

## 5. 未完成与剩余边界

| 项 | 状态 | 说明 |
| --- | --- | --- |
| G-01 同源 POST 被 Origin 校验拒绝 | 未修复 | 阻塞 F2 写命令；本阶段只读 GET 不受影响 |
| G-02 认证响应缺 `Cache-Control: no-store` | 未修复 | 读取响应仍可能被中间缓存；需后端或正式反向代理 |
| G-03 转发 30s 超时截断 SSE | 未修复 | F2 依赖 |
| G-04 `npm audit` 不可用 | 未修复 | 镜像限制 |
| B-01 运行列表缺企业/期间 | 未修复 | 后端读模型缺口，页面不补造 |
| B-02 无 whoami | 未修复 | 登录后不显示身份 |
| 精确来源定位 | 不在本阶段 | F1b（HTML 单元格）/F1c（PDF 坐标）；本页只展示基础定位 |
| 报告版本显示 | 观察项 | 首次发布显示 `v0`；是否改为“首次发布”待产品决定，不擅自解释 |
| 源文件渲染/导出 | 未实现 | 不在 F1a 范围 |

F1a 完成不等于 P7、WP03 或 M7.1 完成：正式引用导航、SSE 恢复、审批/回放、费用与压缩门均未触及。

## 6. 文件与提交

新增：`frontend/lib/reports/{payload,labels,markdown}.ts`、`frontend/features/reports/{Claims,Citations,ReportBody,RuleResults}.tsx`、`frontend/tests/{reports,reports-render}.test.ts`、`frontend/tests/integration/reports.test.ts`、`frontend/tests/fixtures/p5-report-v3-dev.json`、本记录与证据目录。
修改：`frontend/app/globals.css`、`frontend/app/reports/[runId]/page.tsx`、`frontend/features/reports/*`、`frontend/features/tasks/{RunList,RunTable}.tsx`、`frontend/components/AppShell.tsx`、`frontend/lib/api/{schemas,reports}.ts`、`frontend/lib/ui/{format,labels}.ts`、`frontend/tests/integration/real-api.test.ts`、`scripts/p7_frontend_dev_stack.py`。
未纳入提交：`.agents/skills/`（vendor，按用户决定单独处理）、`backend/var/`（隔离环境、临时克隆与设计检索输出）。

隔离环境验证后已停止本地服务并删除随机 schema；未访问 P5 密封材料，未修改正式业务数据。

## 7. 读者视图修复（2026-11-03，未提交）

问题：报告页首屏与正文大量展示哈希、UUID、契约版本、制品 ID、解析器版本，分析结论被内部元数据淹没。

处理：

- 首屏改为“分析对象 / 报告期间 / 报告状态 / 报告概览（发现、规则、章节、数值、引用）”，并用业务语言解释降级缺少什么、影响哪些结论。
- 移除报告身份卡、分析范围卡、发布/字节摘要、制品 ID、决定 ID、读取/载荷契约、输入/政策/证据身份、解析器版本、规则版本、文档 UUID/摘要、事实 ID、引用 UUID 与 claim UUID；页内锚点改为 `claim-N` / `citation-N` / `finding-N`。
- 业务名称：规则名称取自 `backend/app/rules/catalog.py`，指标中文名由 `backend/app/facts/metric_dict.py` 生成 `frontend/lib/reports/metric-labels.json`（89 项），输入角色映射为中文；未登记名称显示“指标名称未登记”“申报文件 N（文件名未在报告中登记）”，不从 UUID/哈希推导。
- 正文按已知字段值与固定行结构清洗：主体/冻结输入/政策行、文档/来源行、声明/命题后缀、规则结果枚举、缺口标识、单位；不使用“删除所有长十六进制串”的宽泛正则。
- 引用改为“申报文件 N · 表格位置 · 原文片段”；计算依据改为“指标名称、数值、单位、期间、公式”。保留数值锚点、引用关联与依赖展开。
- “未触发 / 未评估 / 未形成已核实发现”分别措辞，明确未评估不等于没有风险。
- 未修改后端接口、权限或数据；页面隐藏不作为服务端权限控制。（第二轮补充只读字段，见 7.1）

验证：`tsc --noEmit` 0；`eslint .` 0；单测/渲染 **72 passed**；真实 API **25 passed + 2 expected fail**；`next build` 成功；Chrome 156 双视口 **62/62 PASS**；证据与截图已刷新。新增测试覆盖“整页无 UUID/SHA/契约标识”“正文无内部标识”“规则/指标业务名称与单位”。

剩余数据缺口：报告契约未包含企业名称、文档文件名及部分指标中文名；当前以“名称未登记 / 申报文件 N”明确提示，需后端契约补充后才能显示真实名称。本次修复按用户要求未提交、未推送。

### 7.1 业务名称、单位与正文（第二轮）

**名称来源与绑定**

| 名称 | 来源 | 绑定/校验 | 结果 |
| --- | --- | --- | --- |
| 直接数值指标 | 报告冻结输入事实（`DiligenceInputs.facts()`）的 `metric_code` + `metric_dict.name_cn` | 只按该报告的 `input_sha256` 加载冻结输入；缺失不补 | `ReportDocument.claim_metrics`、`ClaimView.metric_code/metric_name`、`ClaimInputView.metric_name` |
| 原始文档名 | `documents` 表的 `filename` | 仅当 `doc_id` 相同且 `file_hash` 等于报告登记 `file_sha256` 时返回，否则 `null` | `ReportDocument.document_names` |
| 企业名称 | `entities.name` 存在，但与报告只有 `entity_id` 对应，没有可校验的名称版本 | 第二轮**不使用**当前可变名称 | 第二轮保持“企业名称未在报告中登记”；第三轮新增发布版本内的名称快照，见 7.2 |

以上 `report_document` 新增字段为附加只读字段，不改 `payload`、发布摘要或历史报告内容；`p7-report-read-v1` 保持兼容（新增字段，未删除/改义）。
隔离环境还登记了测试文件名 `aapl-10k.htm`（`doc_id` + 报告 `file_sha256` 一致），用于验证名称绑定；生产报告只有在 `documents` 行存在且哈希一致时才显示文件名，否则显示“文件名未登记”。

**数值与单位**

- 直接值：`unit=million`、`scale=1000000`，显示“百万 USD”，不做乘法。
- 派生值 / 规则容差：计算使用 `FactView.scaled_value`（绝对货币单位），`Measure.unit="currency"`、`scale=1`，因此“364,980 USD”“391,035 USD”是**绝对额**而非百万单位；原实现显示单位正确但缺少口径说明。
- 现在数值块显示“直接值 / 派生值”与“金额口径：百万 / USD（绝对额）”，规则表头标注“指标（派生值）”，并在两处说明两类口径不可直接比较、页面不做换算。未修改任何金额、公式或计算。

**首屏与结论**

- “规则 9/32”改为“已评估 9 项 / 未评估 23 项”；“章节 6/11”改为“已完成 6 节 / 未评估 5 节”。
- 主要结论列出已完成章节、无法判断的章节、未评估规则数量及原因（章节原因与规则原因分开），区分“已评估且未触发”和“未评估”，明确未触发不等于没有风险。

**正文与引用**

- 正文不再渲染完整 Markdown，只保留“输入质量”“方法与限制”两个解释性章节；规则明细、数值清单、引用清单由结构化章节承载，去掉重复的“来源：申报文件 1”和孤立数字。
- 已知实现短语（冻结政策/冻结输入/Decimal/结构化产物）转为业务语言；不使用宽泛正则删除哈希或英文。
- 引用显示“申报文件 N（文件名）· 表格位置 · 原文”，关联数值显示“数值 N · 指标名/公式”。

**验证（最终候选）**

- `tsc --noEmit` 0；`eslint .` 0；前端单测/渲染 **75 passed**。
- 真实 API **26 passed + 2 expected fail**；新增“指标名称来自冻结输入”“文档名与 doc_id+hash 绑定”断言。
- 后端 P7 契约/访问/报告扩展/来源单元测试通过；`next build` 成功；Chrome 156 双视口 **62/62 PASS**。
- 样例实测：41 个数值中 23 个直接值获得真实指标名；文档名 `aapl-10k.htm` 仅在登记后出现；未登记时返回 `null` 并显示缺失提示。

**未覆盖/缺口**

- 企业名称仍无法可靠显示：报告只绑定 `entity_id`，`entities.name` 没有版本关系；需要 P5 快照/发布契约增加名称字段后才能安全展示。
- 文档名称依赖 `documents` 行；生产历史报告若未登记或哈希不符，仍显示“文件名未登记”。
- 指标字典外代码显示“指标名称未登记”；未猜测名称。
- 计算结果语义已核对：派生值为绝对货币额；如需按百万展示必须另行定义显示换算并明确标注，本次未做。
- 以上名称/单位/正文改动尚未提交、未推送；主工作区未改动。

### 7.2 企业名称快照、首屏结论与阅读排版（第三轮）

**名称快照（最小契约）**

- 现状核查：`AnalysisScope` / 冻结快照没有企业名称；`entities.name` 可变且只按 `entity_id` 关联，没有名称版本，继续**不使用**。历史报告不能从当前档案、文件名、UUID 或样例身份补写名称。
- 新契约：`AnalysisScope.subject_name` 为可选 `SubjectNameSnapshot`（`p5-subject-name-v1`），包含 `name`、`source="sec-registrant-name"`、`document_sha256`。校验要求该摘要属于本范围唯一冻结文件，且 SEC 名称只绑定 HTML 申报；未设置时序列化不变，旧快照摘要仍为 `fe4fcbae…a2af247`。
- 新报告：`read_snapshot` 从本次冻结 HTML 原件的 `dei:EntityRegistrantName` 提取；只有唯一名称时才写入，多文档冲突、缺失或 PDF 保持为空。名称随 `AnalysisScope` 进入冻结输入与发布报告，不读取当前企业档案。
- 历史报告：旧 payload 缺少字段时保持为空，页面显示固定文案“此历史报告未记录企业名称”，不冒充完整报告。
- 隔离演示同时登记原历史输入与从同一冻结原件生成的新输入；新报告显示 `Apple Inc.`，历史报告显示缺失提示。实测 API 见 [name-snapshot-check.json](2026-11-03-p7-frontend-f1a-evidence/browser-round4/name-snapshot-check.json)。

**首屏与主要结论**

- 首屏顺序：标题 → 分析对象（名称/期间/文件/口径）→ 报告期间 → 可用状态 → 一句结论 → 可展开的“覆盖统计与说明”。详细数字不再占据首屏。
- 主要结论拆成三组：**已完成的检查**、**检查结果**、**尚无法判断的事项**。样例来自真实规则记录：
  - 已完成 4 类业务检查（R01 资产负债权益、R02 资产组成、R03 负债组成、R04 收入成本毛利），共 9 个期间检查项，均未触发；
  - 未形成已核实发现、无待核实/已排除事项；
  - 8 类业务检查、23 个期间检查项未评估：判断标准尚未确定 14 项、未完成独立核验 9 项。
- 规则种类与按期间展开的检查项分开计数：报告为“规则 12 类 · 期间检查项 32 个”；规则表按种类分组，组头显示该类的检查项数和结果，不再把 32 个检查项写成 32 种规则。
- “报告章节已生成”与“业务分析已完成”分开：11 节已生成、5 节未评估、6 节有内容；明确“章节已生成不等于业务检查已完成”，不把数字清单/方法说明/空发现章节包装为六项分析。
- 风险说明只在主要结论保留一处：“未评估不等于没有风险”；未评估区只保留可访问的章节原因、完整缺口记录和输入缺口，不再重复免责段落。

**排版与术语**

- 根字号 16px；首屏结论 16.96px/1.75（移动端 16px/1.7），企业名称桌面 23.2px、移动端 20.8px；正文 66ch、1.8 行高；说明文字 14.4px。桌面 1440×900 与移动 390×844 均无页面横向溢出。
- “报告降级”徽标改为用户可理解的“部分分析未完成”，保留隐藏的“报告状态：降级”语义；覆盖说明中解释“部分检查因缺少判断标准、输入或合格核验证据而未评估”。
- 普通阅读文案：`policy_unconfigured` → “判断标准尚未确定”，`unqualified_evidence` → “未完成独立核验”，`命题` → `事项`；直接事实不再显示“计算公式未登记”，直接值单位改为“原文单位：百万”，派生值保留“金额口径：USD（绝对额）”。
- “残差/容差”保留专业名称并各加一句业务解释；数值、单位、公式、引用、页内锚点与计算未改动。未增加装饰性图表或营销文案。

**验证（最终候选）**

- `npx tsc --noEmit` 0；`npx eslint .` 0；前端单测/渲染 **82 passed**（含名称正常/缺失、规则种类与检查项计数、字典外指标、文件名缺失）。
- 后端 `tests/test_p5_foundation.py` **55 passed**（含名称快照绑定、摘要不匹配拒绝、原件提取）；`next build` 成功。
- 真实 API 集成 **26 passed + 2 expected fail**（历史报告链路）；真实 API + 隔离数据 Chrome 156：桌面 1440×900 与移动 390×844 共 **55/55 PASS**；18 张截图见 [browser-round4](2026-11-03-p7-frontend-f1a-evidence/browser-round4/)，结果见 [browser-check-round4.json](2026-11-03-p7-frontend-f1a-evidence/browser-round4/browser-check-round4.json)。
- 实测数据（两类报告相同）：41 个数值、23 条引用、32 个规则期间检查项、11 节、6 节已生成/5 节未评估；历史报告 `subject_name=null`，新报告 `Apple Inc.` 且绑定 `ea53d605…57f700f`。
- 遗留：P7 报告集成测试在当前环境仍有一个既有失败（测试库未建 `index_jobs` 表，启动恢复报 `UndefinedTableError`），与本次名称/排版改动无关；本轮页面验收以真实 API + 隔离数据为准。PDF 新报告暂不提取名称；历史报告与未登记文件名继续明确提示。

**预览**

- 前端 `http://127.0.0.1:3000`，后端 `http://127.0.0.1:8000`；隔离 schema `p7_fe_dev_12c8c8e5feaf43efa999af0a3be56e9e` 保持运行，交付前不删除。
- 新报告 `/reports/deac563a-cb96-43c6-98ba-186e5e176f6c`；历史报告 `/reports/7d167288-aa90-4a2f-b284-bc1cd65b6ff0`；演示令牌只在交付回复中给出，不写入仓库。
- 以上改动未提交、未推送、未合并；主工作区未改动。

F1b（HTML 来源阅读与精确定位）见 [实施记录](2026-11-03-p7-frontend-f1b.md)。
