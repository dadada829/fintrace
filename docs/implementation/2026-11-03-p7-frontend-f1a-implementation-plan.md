# P7 前端 F1a：已发布报告阅读实施计划

- 日期：2026-11-03（Asia/Shanghai）
- 依据：用户授权、[P7 总方案](2026-10-24-p7-master-plan.md) §5 WP03、[F0 交付](2026-11-02-p7-frontend-f0.md)
- 工作区：继续使用 `.worktrees/p7-frontend-f0`，分支 `codex/p7-frontend-f0`
- 基线：F0 提交 `06d084d`
- 状态：**已实施并验证**；实际范围、契约修正与测试结果见 [F1a 实施与验证记录](2026-11-03-p7-frontend-f1a.md)。本文保留为当时的实施计划快照。

## 1. F1a 范围与边界

### 1.1 包含功能

1. **报告入口**：从任务列表或直接 URL 访问已发布报告
2. **报告文档显示**：
   - 报告身份（run_id、版本、发布哈希、字节哈希）
   - 报告状态（已完成/降级/未评估章节）
   - 报告章节结构
3. **财务发现展示**：
   - 数值声明（值、单位、标度、币种、期间）
   - 计算公式与派生关系
   - 评估结果（通过/触发/未评估，含原因）
   - 证据、反证、假设
4. **计算依赖查看**：
   - 点击数值展开其输入
   - 显示角色、来源事实、公式版本
   - 追溯到原始事实或派生链
5. **引用预览**：
   - 引用身份与所属发现
   - 基本引用内容（不含精确 HTML/PDF 定位）
6. **错误状态**：
   - 未发布、无权访问、会话失效
   - 报告不可用、服务不可用
   - 版本不兼容

### 1.2 明确排除

- F1b：HTML 原件渲染与精确单元格导航
- F1c：PDF 原件渲染与精确边界框高亮
- F2：任务创建、取消、恢复、SSE 实时更新
- F3：审批与签核动作
- 自动刷新或轮询
- 报告编辑或导出操作

### 1.3 已知限制

- 引用只展示引用对象本身，不实现源文件渲染（F1b/F1c）
- 计算依赖只展示到 API 提供的层级，不重算或补充
- 所有数值使用字符串展示，禁止 JavaScript 浮点计算
- 原件引用标记存在但不可导航（等待 F1b/F1c）

## 2. 技术设计

### 2.1 前端组件架构

```
app/reports/[runId]/
  page.tsx                 # 报告页面入口

features/reports/
  ReportView.tsx           # 报告主视图
  ReportHeader.tsx         # 报告身份与状态
  ReportSections.tsx       # 章节列表
  FindingsList.tsx         # 发现列表
  FindingCard.tsx          # 单个发现卡片
  ClaimView.tsx            # 数值声明
  ClaimDetails.tsx         # 计算依赖面板
  CitationPreview.tsx      # 引用预览
  EvaluationBadge.tsx      # 评估状态徽章

lib/api/
  reports.ts               # 报告 API 客户端
  schemas.ts               # 扩展 ReportDocument/CitationView/ClaimDocument schemas
```

### 2.2 API 契约扩展

F0 已有契约框架，F1a 需要：

1. 将 `ReportDocument`、`CitationView`、`ClaimDocument` 加入 `CONTRACT_BINDINGS`
2. 从 `p7-openapi.json` 派生前端 Zod schemas
3. 扩展 `lib/api/client.ts` 支持报告相关端点
4. 运行时校验 payload schema version

### 2.3 数据流

```
page.tsx
  → useReport(runId)
    → fetchReport(runId) → GET /api/v1/p7/runs/{runId}/report
    → validates ReportDocument
    → extracts payload (p5-diligence-report-v2/v3)

ClaimView (claim clicked)
  → useClaim(runId, claimId)
    → fetchClaim(runId, claimId) → GET /api/v1/p7/runs/{runId}/claims/{claimId}
    → validates ClaimDocument
    → renders dependencies

CitationPreview (citation clicked)
  → useCitation(runId, citationId)
    → fetchCitation(runId, citationId) → GET /api/v1/p7/runs/{runId}/citations/{citationId}
    → validates CitationView
    → renders citation content
```

### 2.4 状态管理

使用 React hooks + local state，不引入全局状态库：
- `useState` 管理加载/错误/数据状态
- `useEffect` 处理数据获取
- Props drilling 传递 runId/reportSha256

## 3. 实施步骤

### 3.1 API 层（lib/api）

1. 在 `schemas.ts` 添加 ReportDocument/CitationView/ClaimDocument Zod schemas
2. 在 `reports.ts` 实现：
   - `fetchReport(runId): Promise<ApiResponse<ReportDocument>>`
   - `fetchCitation(runId, citationId): Promise<ApiResponse<CitationView>>`
   - `fetchClaim(runId, claimId): Promise<ApiResponse<ClaimDocument>>`
3. 单元测试：schemas 解析、错误分类

### 3.2 UI 组件（lib/ui, components）

1. 扩展 `StatusView` 支持报告特定状态
2. 新增 `Badge` 组件（评估状态、章节状态）
3. 新增 `Collapsible` 组件（章节、依赖展开）
4. 新增 `MonoValue` 组件（财务数值等宽展示）

### 3.3 报告功能组件（features/reports）

按自底向上顺序：

1. `EvaluationBadge`：评估状态标记
2. `ClaimView`：数值声明卡片（值/单位/币种/期间）
3. `CitationPreview`：引用内容预览（无源文件）
4. `ClaimDetails`：计算依赖面板（输入角色/来源/递归展开）
5. `FindingCard`：发现卡片（标题/结论/证据/反证/数值）
6. `FindingsList`：发现列表（触发/全部/未评估分组）
7. `ReportSections`：章节列表（状态/缺口原因）
8. `ReportHeader`：报告身份（版本/哈希/决定状态）
9. `ReportView`：主视图（组装以上组件）

### 3.4 报告页面（app/reports）

1. 创建 `app/reports/[runId]/page.tsx`
2. 服务端不预渲染，客户端获取数据
3. 处理加载/错误/未发布/无权状态
4. 更新 `AppShell` 导航高亮

### 3.5 集成与测试

1. 单元测试：每个组件的各状态渲染
2. 契约测试：API schemas 与 openapi 一致性
3. 集成测试：隔离环境真实报告读取
4. 浏览器测试：1440×900 与 390×844 双视口

## 4. 数据依赖

### 4.1 开发环境准备

F0 已建立隔离环境，F1a 需要补充：

1. 使用 `scripts/p7_frontend_dev_stack.py` 创建至少一个已发布报告
2. 使用 `scripts/p6_report_authorize.py` 为测试主体授予报告 read 权限
3. 确保报告 payload 符合 `p5-diligence-report-v2` 或 `v3`
4. 验证引用、数值声明、计算依赖的完整性

### 4.2 测试数据清单

- 至少 1 个完整报告（所有章节 completed）
- 至少 1 个降级报告（含 unassessed 章节）
- 至少 1 个未发布 run（用于负向测试）
- 至少 1 个无权访问 run（跨主体）
- 至少 3 个不同类型的数值声明（直接事实/派生/跨期）
- 至少 2 个引用（不同 finding_ids）

## 5. 验收标准

### 5.1 功能验收

| 项 | 标准 |
|---|---|
| 报告显示 | 显示版本、哈希、状态、章节；财务值精确匹配后端（字符串比较） |
| 数值展开 | 点击数值展开依赖，显示角色/来源/公式；递归展开到事实 |
| 引用预览 | 显示引用内容与所属发现；明确标记"源文件功能待实现" |
| 状态区分 | 已发布/未发布/降级/无权/服务不可用/版本不兼容各有明确 UI |
| 响应式 | 1440×900 与 390×844 均可读，无横向滚动，无内容遮挡 |
| 无副作用 | 只读操作，不触发新任务、不修改报告、不重算数值 |

### 5.2 技术验收

| 项 | 标准 |
|---|---|
| TypeScript | `tsc --noEmit` 零错误 |
| ESLint | `eslint .` 零错误、零警告 |
| 单元测试 | features/reports 组件覆盖各状态分支 |
| 契约测试 | ReportDocument/CitationView/ClaimDocument schemas 与 openapi 一致 |
| 集成测试 | 真实 API 读取已发布报告、引用、数值声明，状态正确 |
| 构建 | `next build` 成功 |
| 浏览器测试 | headless Chrome 双视口截图无错误、无空白、无截断 |

### 5.3 不通过项明确标记

| 项 | 原因 | 后续 |
|---|---|---|
| HTML 单元格定位 | F1b 范围 | 明确标记"需 F1b" |
| PDF 坐标高亮 | F1c 范围 | 明确标记"需 F1c" |
| 实时进度更新 | F2 范围 | 当前为静态读取 |

## 6. 风险与依赖

| 风险 | 缓解 |
|---|---|
| 报告 payload schema 未冻结 | F1a 支持 v2/v3，明确不兼容版本拒绝 |
| 开发环境无已发布报告 | 补充环境脚本，F1a 实施前验证 |
| 计算依赖 API 不完整 | 先显示 API 提供部分，缺失明确标记 |
| 引用无源文件可导航 | F1a 只展示引用对象，明确标记 F1b/F1c 待实现 |

## 7. 时间估算

| 步骤 | 估算（小时） |
|---|---|
| API 层扩展 | 2 |
| UI 基础组件 | 2 |
| 报告功能组件 | 6 |
| 页面集成 | 2 |
| 测试与修复 | 4 |
| 文档与证据 | 2 |
| **总计** | **18** |

## 8. 交付清单

1. 前端源码：`app/reports`、`features/reports`、`lib/api/reports.ts`
2. 单元测试：`tests/features/reports/*.test.tsx`
3. 集成测试：`tests/integration/reports.test.ts`
4. 契约检查：扩展 `scripts/export_p7_openapi.py --check`
5. 浏览器截图：`docs/implementation/2026-11-03-p7-frontend-f1a-evidence/`
6. 实施记录：本文件的"交付与验证"章节
