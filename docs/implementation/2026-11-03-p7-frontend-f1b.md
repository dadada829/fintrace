# P7 前端 F1b：HTML 来源阅读与精确定位（实施与验证记录）

- 日期：2026-11-03（Asia/Shanghai）。
- 状态：**F1b 工程退出条件满足**；F1c/F2/F3/F4 未开始，P7 正式验收门未触及。
- 依据：[P7 总体方案](2026-10-24-p7-master-plan.md) §5 WP03、[P7 前端实施方案](../plans/2026-11-02-p7-frontend-implementation-plan.md) §7 F1b、[F1a 记录](2026-11-03-p7-frontend-f1a.md)、用户 2026-11-03 范围与验收要求。
- 基线：工作树 `codex/p7-frontend-f0`，HEAD `ee866fd`；F1a 未提交改动全部保留，未回退、未覆盖。

## 1. F1a 基线与 P7 集成测试修复

启动前保护了 F1a 的报告阅读、企业名称快照、指标名称、单位说明和排版修改；未创建提交，未触碰主工作区。

复核 P7 集成测试失败时发现两个初始化问题，而不是一个：

1. `test_p7_report_integration.py` 依赖 `backend/var/samples/html/aapl-10k.htm`，该文件当时不存在。已从仓库已公开的 AAPL 原件复制到该隔离测试路径；哈希由测试对报告引用核验。
2. `tests/p6_support.make_p6_app` 只注入了 `runs_session_factory`，没有注入 `ingest_session_factory`。应用启动时索引恢复使用默认引擎/`public` search_path，因而不在随机测试 schema 内，报 `relation "index_jobs" does not exist`。已同时注入 `ingest_session_factory=factory`，与 P4/P5 测试的隔离边界一致。

复验：`tests/test_p7_report_integration.py` **3 passed**（约 69s）。没有修改正式数据库，也没有修改任何正式业务数据。

## 2. 复用的来源能力与最小补充

现有能力：

- `GET /p7/runs/{run_id}/sources/{doc_id}/file`：受控原件字节、单段 Range、`read_source` 权限、报告引用归属和原件哈希核验。
- `GET /p7/runs/{run_id}/sources/{doc_id}/text`：安全块文本（段落定位）。
- 报告引用包含稳定的 `doc_id`、`file_sha256`、`table_id/table_ordinal/cell_id/row/col` 或 `block_ids/start/end`。
- L1 `documents` / `tables` / `table_cells` / `blocks` 保留合并跨度 `row_span/col_span`、页、表头路径和原文。

最小补充：`GET /p7/runs/{run_id}/sources/{doc_id}/html?citation=N`。

- `citation` 是报告内 1 起的引用序号；服务端从不可变报告 payload 取引用，不接受客户端提交 cell/block 坐标。
- 返回 `p7-source-html-v1` 结构化 JSON：目标、表元数据、可见格（含跨度/表头/原文）、段落及 UTF-16 高亮范围；原始 HTML **不返回**。
- 权限顺序：`READ_SOURCE` → 报告 `read` 授权 → 文档属于报告 `analysis_scope` → 哈希与**文档版本**一致 → 引用归属与目标坐标一致。
- 合并格：目标落在 `covered` 格时受控失败，不做近似；正常表按 anchor 的 `row_span/col_span` 渲染，不重新编号。
- 段落：要求 `block_ids` 全部存在，拼接文本的 `start:end` 与冻结 `raw_text` 完全一致；不一致时 `RunStateConflictError`，不用相似文本搜索。Python 字符偏移转换为浏览器 UTF-16 高亮范围。
- 表超过 50,000 格或响应超过 2 MB 时受控失败，不截断冒充完整表。

契约同步：`SourceHtmlView`、`SourceTableView`、`SourceCellView`、`SourceTableTargetView`、`SourceNarrativeTargetView`、`SourceParagraphView`；`ClaimInputView.citation_ids` 只返回与该输入源完全一致的引用。`frontend/contracts/p7-openapi.json` 已重新生成并通过 `--check`。

### 2.1 定位时序、表头上下文与链接文案（收尾修复）

复现与测量后确认的根因：

- 旧实现用固定 `setTimeout(50)` 在数据加载后滚动，且用固定 `72px` 作为粘性表头偏移；实际表头高度约 150–210px，目标行会落在表头下方/被遮挡，移动端尤其明显。
- 页面滚动判断在表格容器滚动之前计算；容器滚动后目标位置变化，未重新测量，导致目标仍可能不在首屏可视区。
- 旧逻辑把 `header_path` 整体当作目标“表头”，把整表跨列标题 `ASSETS:` 显示给 `Total liabilities`，既不准确也不符合业务理解。

修复：

- 改为 `useLayoutEffect` + `requestAnimationFrame`，不再使用固定延时；先滚动表格容器，再重新测量目标，按实际 `thead` 高度、粘性首列宽度、固定顶栏和视口调整纵向/横向位置，最后 `focus({preventScroll:true})`。
- `alignedKey` 保证每个来源只自动定位一次，不在用户开始阅读后反复抢焦点或重置滚动。
- 后端从同一行目标格之前的非空单元计算 `row_label`，从覆盖目标列的最具体表头（跨度较小、层级较深）计算 `column_header`；不复用整表跨列标题，不按文本猜测分组。
- 目标上方的业务上下文改为“目标：负债合计 · 2025-09-27 · 285,508 · 原文单位：百万”；原始行标签 `Total liabilities` 和表列标题 `September 27, 2025` 作为辅助信息保留；若行标签或列标题无法可靠确认，明确显示“未登记”，不补写。
- 相关数值链接改为“直接值 · 负债合计 · 2025-09-27”“派生值 · R01 资产负债权益勾稽 · 残差 · 2025-09-27”等，编号只在同名项时作为辅助；仍指向原 `#claim-N` 锚点。
- 移除“按服务端登记的行列跨度显示”“页面不重新编号”等实现说明；保留“已标记引用位置；宽表可左右滑动”和“原件表格的安全阅读视图，不是整份 HTML 原始版式”的使用提示。
- 表头展示只把含至少两个非空表头单元的行放入粘性 `thead`；跨列分组标题仍按原文显示在表体，不再固定覆盖目标行。

## 3. 用户路径
- 引用卡：`查看原文` → `/reports/{runId}/source/{文档序号}?citation={引用序号}&from=citation-N`。
- 直接数值依据：展开后显示 `查看原文`，返回 `from=claim-N`。
- 派生值：展开后每个计算输入单独显示来源、期间、原文与 `查看原文`；用户选择具体输入，不把派生值伪装成原文单个数值。样例三个输入分别落到表 22 行 6/11/12 列 9。
- 来源页：面包屑、申报文件名称/类型、引用支持内容、“目标：负债合计 · 2025-09-27 · 285,508 · 原文单位：百万”、技术行列位置、原件行标签/表列标题、带名称的相关数值；返回原引用或原数值。
- 目标单元格：边框 + “目标单元格”文字标记 + `aria-current="true"` + 可聚焦；加载完成后自动滚动到表头下方，窄屏保留首列行标签，目标同时可见。
- 段落目标：块身份 + 冻结字符范围 `<mark>` + “目标段落”文字标记；仅在范围不能高亮时明确说明能力不足。
- 键盘：来源页目标可聚焦，表格滚动区可聚焦，返回链接可用 Enter；焦点样式沿用全局 `:focus-visible`。
- 安全：来源内容只经 React 文本/表格节点渲染；无 `dangerouslySetInnerHTML`、无 iframe、无来源内容链接；外部资源不加载。

## 4. 定向样例与边界

真实样例（公开 AAPL 10-K）：

- 引用 1：表 24、行 33、列 4（1 起显示），目标 `285,508`；合并跨度格存在（150 个带 span 的元素）。
- 数值 2（直接值 391,035 百万 USD）：表 22、行 7、列 10，目标 `391,035`。
- 派生值 22：三个输入分别链接引用 5/11/21，点击第二个得到 `210,352`，返回 `#claim-22`。
- 跨期/重复文本：通过稳定 `cell_id`/行列/表头匹配，不按文本搜索。

合成边界测试（`backend/tests/test_p7_source_html.py`）：

- 2×2 合并锚点 + covered 格：covered 不渲染，anchor 跨度保留。
- Unicode `😀 收入`：Python 码点与 UTF-16 码元偏移分别正确。
- 重复段落文本：按冻结字符范围而非首次文本匹配高亮。

无效引用：端点对越界引用返回 404；报告缺少引用/文档版本不一致/段落范围不一致均为受控失败。没有在真实样例中伪造段落引用。

## 5. 验证结果（最终候选）

- 前端：`npx tsc --noEmit` 0；`npx eslint .` 0；单测/渲染 **87 passed**；`next build` 成功。
- 后端：`tests/test_p5_foundation.py` **55 passed**；`tests/test_p7_source_html.py` **4 passed**；`tests/test_p7_report_integration.py -m integration` **3 passed**。
- 真实 API 集成：**27 passed + 2 expected fail**（含 HTML 来源目标单元格与稳定格身份）。
- 真实浏览器（Chrome 156，1440×900 与 390×844）：**36/36 PASS**；覆盖引用入口、直接数值、派生值具体输入、精确目标可见性、合并格、粘性表头、焦点、返回原引用/数值、无控制台错误。
- 证据：[browser-f1b](2026-11-03-p7-frontend-f1a-evidence/browser-f1b/)；结果 [browser-check-f1b.json](2026-11-03-p7-frontend-f1a-evidence/browser-f1b/browser-check-f1b.json)；新增派生输入截图 `desktop-1440x900-05-derived-inputs.png` 与 `desktop-1440x900-05-derived-source.png`。

## 6. 剩余缺口与边界

- 当前公开样例只有表格引用；段落分支已实现并通过纯函数/边界测试，但没有真实段落引用截图，不能声称真实段落链路已验收。
- PDF 精确页/坐标定位属 F1c；PDF 引用在 F1b 明确显示“PDF 精确定位属 F1c，尚不可用”，不伪装支持。
- 表格只显示目标表，不重建整份 HTML 文档；这是“最小可用来源阅读”，不是原文版式复刻。
- 表内跨列分组标题（如 `ASSETS:`）仍按原文保留在表体；只把含多个期间列的表头行放入粘性 `thead`，不把分组标题作为目标所属分组。极宽表在手机上同时保留首列标签和目标格时，可读列数有限，需要横向滑动。
- 来源文档需要 L1 `documents`/`tables`/`table_cells`/`blocks` 与 `ingest_jobs.source_data`；开发环境由隔离脚本登记，生产历史报告若缺登记仍受控失败。
- 未提交、未推送、未合并；主工作区未改动。

## 7. 预览

- 前端 `http://127.0.0.1:3000`；后端 `http://127.0.0.1:8000`；隔离 schema `p7_fe_dev_12c8c8e5feaf43efa999af0a3be56e9e` 保持运行。
- 报告：`/reports/deac563a-cb96-43c6-98ba-186e5e176f6c`；来源：`/reports/deac563a-cb96-43c6-98ba-186e5e176f6c/source/1?citation=1&from=citation-1`。
- 演示令牌只在交付回复中给出，不写入仓库。

F1c（PDF 来源阅读与坐标定位）见 [实施记录](2026-11-03-p7-frontend-f1c.md)。
