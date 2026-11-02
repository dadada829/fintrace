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
