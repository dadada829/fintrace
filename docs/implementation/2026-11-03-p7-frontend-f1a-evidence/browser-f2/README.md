# P7 前端 F2 浏览器与 F1 回归证据

- 采集时间：2026-11-04 19:15–19:32（Asia/Shanghai）
- 候选：工作树 `.worktrees/p7-frontend-f0`，分支 `codex/p7-frontend-f0`，HEAD `ee866fd1` + 未提交改动（未提交/未推送）。
- 浏览器：Chrome `156.0.8078.74`（headless，puppeteer-core 25.16.0 置于仓库外临时目录）。
- 入口：同源代理 `http://127.0.0.1:3000` → Next `3001` / FastAPI `8000`；后端为隔离 schema `p7_fe_dev_12c8c8e5feaf43efa999af0a3be56e9e`。
- 身份：`fe-owner`（view/operate/create/report/read_source）。令牌只从被 Git 忽略的 manifest 读取，不进入本目录任何文件。

## 1. 本次实跑

| 脚本 | 结果 | 说明 |
| --- | --- | --- |
| `scripts/p7_f2_browser_check.mjs` | **38/38 PASS** | 任务列表/详情、阶段与步骤、事件时间线、创建→执行→终态、取消受理、断网重连、刷新重认证、退出清空、桌面 1440×900 + 移动 390×844、键盘进入创建页、无横向溢出、无未处理控制台错误 |
| `scripts/p7_f2_resume_check.mjs` | **10/10 PASS** | 真实挂起 run（旧引擎进程推进产生）→ UI 受理恢复 → 权威状态收敛到“已成功”；事件包含“已受理恢复”“任务成功” |
| `scripts/p7_f2_revoke_check.mjs` + `p7_f2_suspend_fixture.py revoke/restore` | **5/5 PASS** | 运行中真实移除 `view_run` → 服务端 `authorization_changed` → 页面停止订阅、清空内容并提示“服务端已撤销…本页已清除内容”；验收后恢复权限 |
| `scripts/p7_source_consistency_check.mjs` | **2/2 PASS** | HTML/PDF 发布身份不一致时停止混合渲染并提示重新加载 |
| `scripts/p7_f1c_real_check.mjs` | **32/32 PASS** | CRWD 真实 PDF 第 85/136 页、3,953,624 覆盖与留白、缩放、跨页返回、认证 Range 206、三视口 |
| 正常 HTML 来源导航（一次性探针） | **1/1 PASS** | `deac563a…` 报告 → 引用 1 → HTML 表格目标单元格 `285,508` → 返回原引用 |

原始结果：`browser-check-f2.json`、`browser-check-resume.json`、`browser-check-revoke.json`、`f1-regression/browser-check-real.json`、`f1-regression/browser-check-source-identity.json`。

截图：

- 任务与创建：`desktop-01-tasks.png`、`desktop-03-create.png`、`mobile-01-tasks.png`、`mobile-02-create.png`
- 详情与实时：`desktop-02-detail-terminal.png`、`desktop-04-live-stale.png`、`desktop-05-detail-created.png`、`mobile-03-detail.png`
- 取消：`desktop-06-cancel-accepted.png`
- 恢复：`desktop-01-suspended.png`、`desktop-02-resume-accepted.png`、`desktop-03-resumed-terminal.png`
- 撤权：`desktop-01-revoked.png`
- F1 回归：`f1-regression/desktop-1440x900-*.png`、`mobile-390x844-*.png`、`narrow-900x800-*.png`、`*-identity-mismatch.png`

## 2. 挂起 run 的来源（与真实业务数据分开）

恢复验收需要一个 `suspended / engine_version_unavailable` 的 run。当前隔离库没有现成挂起 run，因此使用
`scripts/p7_f2_suspend_fixture.py` + `p7_frontend_dev_stack.py serve --engine-version`：

1. 以 `serve --no-inline-worker` 启动创建用后端，真实 `POST /p7/runs` 创建 pending run（记录 v1 引擎版本）；
2. 以 `serve --port 8002 --engine-version p7-f2-old-engine-v0` 启动“旧引擎”进程，其 scanner 领取该 run，
   既有 `workflow.advance()` 因持久版本与进程版本不一致真实挂起并释放租约；
3. 停用旧引擎，恢复常规后端；通过 UI 提交 `resume`（真实 202），worker 继续执行到 `succeeded`。

数据库业务事实、报告和事件序号均不由夹具写入；`runs.execution_config` 有不可变触发器，夹具也无法改它。
这条证据只证明“恢复命令 + 后续执行”闭环，不表示生产环境发生过引擎升级。

## 3. 历史与边界（不要与本轮实跑混算）

- `browser-f1b/` 的 36/36 是 2026-11-03 的历史结果；其浏览器脚本未保留在仓库，本轮未原样重跑。
  本轮用正常 HTML 导航探针（1/1）和 HTML/PDF 身份一致性（2/2）做必要回归。
- `browser-f1c/geometry/` 的 72/72 属合成几何夹具（5 页、非零 CropBox、四种旋转），不是真实年报；
  本轮未重跑该夹具，也未把它计入 F1c 真实成绩。
- 首次 `p7_f1c_real_check.mjs` 运行出现 1 个桌面目标尺寸为 0 的失败（量测早于目标布局）；脚本已改为等待
  目标非零尺寸后再测量，重跑 32/32。该失败是检查时序问题，不是页面缺陷，但不再保留被覆盖的旧 JSON。
- 正式 100 有效/20 无效引用矩阵、10 个 holdout run、生产反向代理/TLS/限流验收均未在本轮执行。
