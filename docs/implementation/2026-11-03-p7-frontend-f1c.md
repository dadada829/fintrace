# P7 前端 F1c：PDF 来源阅读与坐标定位（实施与验证记录）

- 日期：2026-11-03（Asia/Shanghai）。
- 状态：**F1c 工程退出条件满足**：真实 PDF 主路径、非零/不对称 CropBox + 四种旋转的浏览器几何、缩放、双视口、页级回退与一次返回目标均已实测；真实旋转 PDF 样张和正式 100 有效/20 无效引用矩阵仍开放。
- 2026-11-04 收尾：修正 cropbox/PDF.js 坐标契约、返回目标与移动端裁切、来源版本一致性、认证 Range；新增合成几何夹具与真实浏览器检查。
- 基线：工作树 `codex/p7-frontend-f0`，HEAD `ee866fd`；F1a/F1b 未提交修改全部保留，未提交、未推送、未合并。
- 依据：P7 总方案 §5 WP03、前端实施方案 §6.4/§7、F1a/F1b 实施记录及 2026-11-03 用户验收要求。

## 1. 依赖与数据核对

- 阅读器：`pdfjs-dist 6.5.438`（Node >=22.13/24，当前 Node 24；Apache-2.0，前端本地打包）。只使用 canvas 渲染，不启用注释/链接层，不把操作者令牌放入 URL 或第三方服务。
- 真实 PDF：`crwd-annual-sec.pdf`，698,480 bytes，SHA-256 `277cc25bddb88726a26ffc6672f8b7209ab996d502b40c4685d1627863edef8b`，136 页；取自 R10 peer 证据中的公开原件，摘要与 CRWD 快照登记一致。
- 目标页：第 85 页，Consolidated Statements of Operations；目标 `3,953,624`（2025 年 Total revenue），bbox `[441.2099, 179.1331, 480.0099, 189.8751]`，页面 594×774 pt，rotation 0，cropbox 与 mediabox 均为 `[0,0,594,774]`。
- 为得到真实 P5 报告，隔离夹具从该 PDF 页面抽取 2024/2025/2026 三个期间的 revenue、cost of revenue、gross profit 共 9 个事实及各自 bbox，仍由真实 `analyze_diligence` 生成报告，经真实 publication/verify/授权流程发布；报告为 15 claims、9 citations，R04 三个期间均 `clear`。这是**从真实 PDF 文本/坐标构造的隔离验收夹具**，不是正式生产 P5 报告；不修改正式库。

## 2. 后端读取契约

新增：

```text
GET /p7/runs/{run_id}/sources/{doc_id}/pdf?citation=N
```

响应 `p7-source-pdf-v1` / `p7-safe-pdf-v1`：

- 报告内 1 起引用序号；服务端从冻结报告引用取 `page`、`bbox`、`raw_text`，客户端不能提交坐标。
- 文档名称、PDF 页数、目标页、页宽高、rotation、cropbox、mediabox 和坐标原点 `pdf_points_top_left`。
- 目标：`region` + bbox（来自 citation 或冻结 block 并集）或 `page` + 无 bbox；`bbox_source` 明确 `citation/block/none`。
- 复用 `READ_SOURCE`、报告 `read` 授权、报告 `analysis_scope` 文档归属、文件哈希和版本校验；文件字节仍从受保护的 `/file` 读取。
- bbox 必须是有限数、`x0<x1`、`y0<y1` 且在 cropbox 宽高内；越界/缺页/文档版本不一致受控失败，不按相似文本搜索。
- 页面几何按**未旋转 cropbox** 返回；PyMuPDF 文本坐标以 cropbox 左上角为原点，前端再映射到 PDF.js viewport 的旋转/cropbox 变换。
- 无 bbox 的 narrative 只有同页冻结 block 区域可证明时才给 region，否则明确页级回退。

## 3. 前端阅读器

- 来源页按文档 `source_kind` 分流：HTML 继续使用 F1b 安全表格/段落；PDF 并行读取定位元数据和受保护原件字节。
- 来源入口：引用卡、直接数值依据、派生值每个具体输入；派生值不冒充原文单值，用户选择具体输入后再进入 PDF。
- 阅读器：上一页/下一页、页码、缩小/放大（60%–220%）、回到目标；canvas 按容器宽度自适应，缩放后重新渲染。
- 高亮：bbox 经 cropbox 原点/高度和 PDF.js viewport 变换后定位；目标有 3px 边框、目标区域 chip、`aria-label` 和可聚焦 `role=note`，不只依赖颜色。
- 加载后使用 `useLayoutEffect` + `requestAnimationFrame` 等待文档/页面实际渲染，再滚动目标；滚动后重新测量页面并避免被顶栏遮挡；用 `alignedKey` 保证每个目标只自动定位一次，用户开始阅读后不反复抢焦点。
- 只有页码：显示“已定位到第 N 页，暂无精确区域”，不画伪 bbox；无原件/渲染失败/越界/版本不符均显示受控错误。
- PDF.js 不加载注释/链接层；无 iframe/object/embed；canvas 之外不注入 PDF 内 HTML；不执行 PDF 脚本、附件或外部链接。

### 3.1 2026-11-04 可读性收尾修复

复现与根因：

- target 元素使用 `border: 3px` + 24% 琥珀色填充，`box-sizing: border-box` 让边框画进 bbox 内部，窄窗口/100% 时直接压住数字字形；标签又在 target 上方，覆盖相邻行。
- “100%” 是“适合宽度”的相对倍数，不是 PDF 的实际显示比例：桌面 canvas 被放大到 193%，手机被压缩到约 58%，但标签仍写 100%；窄窗口下用户看到的是被压缩的整页。
- 报告名称 fallback 直接写“此历史报告未记录企业名称”，没有依据判断报告年代。
- `citationLocator` 对 `table_cell` 无条件输出 `表 0 · 行 0 · 列 0`；PDF 引用的 `table_ordinal/row/col` 是占位值，真实定位是 page/bbox。

修复：

- target 改为 `border:0; background:transparent; outline:2px solid; outline-offset:2px`，边框绘制在 bbox 外侧，填充透明；不改变后端 bbox。标签从 target 上移除，移到读者附近的 sticky 摘要。
- 缩放改为**实际 PDF scale**：初始 `clamp(容器宽/页宽, 1.0, 1.3)`，标签显示实际比例，步进 ±20%。桌面初始约 130%，窄窗约 103%，手机 100%；手机保持 100% 实际比例并允许横向滚动，不再把整页压到 58%。
- 读者工具栏下增加 sticky 目标摘要：指标名、期间、数值、原文单位、页码、区域/页级定位；摘要来自引用绑定的 claims/period/unit 与 source target raw_text，缺失时显示“指标名称未登记”/“数值未登记”，不猜。
- 报告名称 fallback 改为中性的“本报告未记录企业名称”，保留“分析文件：crwd-annual-sec.pdf”帮助识别。
- PDF 引用卡：有 page 时显示 `PDF 第 N 页 · 区域定位/页级定位`；无 page 的 HTML table_cell 仍显示真实 `表/行/列`，零值不隐藏。PDF badge 改为“PDF 表格区域”，不冒充 HTML 表格。
- 移除“冻结引用”“未执行脚本”等实现文案，改为页码/定位精度/翻页缩放提示。

实测视觉：

- 桌面 1440×900：canvas 772×1006（130%），target 50.4×14.0 px，outline 2px/offset 2px，背景透明；3,953,624 完整可读。
- 窄窗 900×800：canvas 610×794（103%），target 39.8×11.0 px；数字、2025 年列和“Total revenue”行可读。
- 手机 390×844：canvas 594×774（100%），target 38.8×10.7 px；允许横向滚动，sticky 摘要持续显示“销售收入 · 2025-01-31 · 3,953,624 · 原文单位：千 · 第 85 页”。
- 引用卡显示“PDF 第 85 页 · 区域定位”，不再出现表 0/行 0/列 0；报告头显示“本报告未记录企业名称”及 PDF 文件名。

### 3.2 2026-11-04 坐标、返回目标、一致性与 Range 收尾

**CropBox 坐标契约**

- 根因：`PdfSourceViewer.tsx` 用 PyMuPDF `cropbox[3]` 作为 PDF.js 的纵向基准。PyMuPDF CropBox 是 top-left/y-down；PDF.js `page.view` 是 PDF 原生 CropBox（y-up、MediaBox 原点）。只有上下边距对称时才偶然相等。
- 已确认案例：MediaBox `[0,0,300,200]`，PyMuPDF CropBox `[20,30,280,180]`，PDF.js `page.view=[20,20,280,170]`；旧转换在 0/90/180/270 度分别造成上/右/下/左 10pt 偏移。
- 统一契约：后端 bbox 以**未旋转 CropBox 左上角**为原点，x 向右、y 向下，单位 PDF point，`/Rotate` 不改变 bbox；前端 `lib/reports/pdf-geometry.ts` 用 `pdf_x=view[0]+x`、`pdf_y=view[3]-y`，再乘 `viewport.transform`。没有样例偏移常量，也没有改原始 bbox。
- PDF.js 从实际字节读出的 `page.view` 宽高必须与后端未旋转 CropBox 宽高一致（1pt 容差）；不一致时停止高亮并提示重新加载，不叠两份来源。
- 后端 `_pdf_page_view` 继续返回未旋转 CropBox 宽高；测试覆盖 MediaBox/CropBox/rotation 与 PDF.js `page.view` 的对应关系。

**返回目标与移动端裁切**

- 根因：阅读器 `interactedRef` 被任意 pointer/wheel/keydown 永久置真；翻页后点“回到目标”仍被该守卫拦住，目标留在内部滚动容器视野外。`scrollIntoView({block:"center",inline:"nearest"})` 只保证最近可见，手机目标右边缘贴住裁切边，外描边 4px 被切掉。
- 修复：区分首次自动定位与用户显式请求；显式请求在目标页 ready 后强制执行一次，不受 `interactedRef` 阻止；自动定位仍只在首次/翻到目标页时执行，用户滚动阅读不抢焦点。
- 新增容器级滚动：按 `.pdf-stage` 实际矩形居中目标，再按四边留 12px 与外描边（2px+offset2）校正；横向滚动同样处理；随后把阅读器本身从 sticky 摘要/顶栏下方移出。
- 实测：桌面 1440×900、手机 390×844、窄窗 900×800 均在“下一页→内部滚到底部→一次点击回到目标”后目标完整可见；真实 CRWD 第 85 页与合成四旋转页均通过。

**报告/引用/来源版本一致性**

- 静态核实：同一 run 的发布身份不可变——`report_authorities.source_run_id` 唯一，`published_sha256`/`artifact_id`/`source_run_id` 由数据库触发器禁止改写（`backend/app/db/report_guards.py`）；报告读取在 `REPEATABLE READ, READ ONLY` 事务内完成。因此正常发布流程不会在同一 run 产生第二个版本。
- 补契约：`SourceHtmlView`/`SourcePdfView` 新增 `report_key`、`report_artifact_id`、`report_published_sha256`、`report_bytes_sha256`。来源页先读报告，再分别请求定位元数据与原件；前端逐项核对 run、发布身份、citation_no/citation_id、doc_id/file_sha256，并用 WebCrypto 核对原件字节 SHA-256。任一不一致显示“不是同一发布版本…请重新加载”，不混合显示。
- HTML/PDF 共用同一 `assertSourceIdentity`；PDF 额外核对原件字节。
- 没有虚构“发布竞态已复现”：本轮只做了静态保证核对与错误响应拦截演示（把来源响应的发布哈希改为不一致，PDF/HTML 均停止渲染并提示重新加载）。

**认证 Range**

- `apiGetBytes` 改为服务端既有单段 Range：默认 4 MiB/段、最大 8 MiB，逐段发送 `Range`、处理 206/`Content-Range`/ETag/总长度，拼装后返回完整 `ArrayBuffer`；服务端忽略 Range 返回 200 时按完整响应接受。取消中止在途 fetch；不把令牌放进 URL。
- 保持服务端 `MAX_SOURCE_BYTES=64 MiB`、`MAX_SOURCE_RANGE_BYTES=8 MiB` 上限；未扩展超大文件流式阅读。
- 浏览器真实请求实测 `Range: bytes=0-4194303`、响应 206；小体积几何 PDF 与 698,480 字节 CRWD PDF 均走该路径。

### 3.3 F2 前置

同源代理、SSE、认证 JSON no-store 与创建输入授权/预算天花板见 [F2 前置记录](2026-11-04-p7-frontend-f2-preconditions.md)；本轮不扩展为 F2 页面。

## 4. 验证

实际运行（最终候选，2026-11-04；入口为 `p7_same_origin_proxy.py` → Next 3001/后端 8000）：

- **真实 CRWD F1c：32/32 PASS**（1440×900 / 390×844 / 900×800）。覆盖第 85/136 页、3,953,624、990,172、直接值/派生输入返回原锚点、引用卡页/区域定位、名称中性回退、认证 Range、跨页滚到底后一次返回目标、目标在内部容器内且外描边留白、无控制台错误。
- **合成几何夹具：72/72 PASS**（3 视口 × 4 旋转 × 2 缩放 + 页级回退 + 返回目标 + Range）。每页目标框与 PDF.js `page.view`/`transform` 独立计算一致（归一化误差 <1.2%），并在 canvas 像素上确认目标区域实际覆盖文字；`/Rotate 90/270` 目标竖向、`0/180` 横向；页面级回退无 `[data-pdf-target]` 且显示“页级定位”；返回目标一次成功。
- 来源一致性拦截演示：PDF/HTML 各 1/1 PASS，均停止渲染并显示重新加载。
- F1b HTML 回归：**36/36 PASS**。
- 前端单测/渲染：**109 passed**；`tsc --noEmit`、`eslint .`、`next build` 通过；OpenAPI `--check` 通过。
- 真实 API 集成：代理入口 `real-api.test.ts` **17/17** + `reports.test.ts` **14/14**；`proxy.test.ts` **6/6**。Next rewrites 直连模式仍保留 1 个 expected fail（只记录 G-01 直连限制），不作为生产入口成绩。
- 后端：`test_p7_source_html.py` 7、`test_p7_input_access.py` 3、`test_p7_no_store.py` 3、其余 P7 单元批 68；`test_p7_report_integration.py -m integration` **3 passed**；`test_p7_read_model_integration.py -m integration` **12 passed**；`test_p5_foundation.py` **55 passed**。
- 代理探针：JSON no-store/Host/Origin、SSE 35.0s + 7 事件 + `: terminal`、短终止、客户端断线后仍服务，全部 PASS。
- 全新隔离 `setup` + `teardown` 通过（含输入授权登记）。

证据：

- [F1c 浏览器截图](2026-11-03-p7-frontend-f1a-evidence/browser-f1c/)
- [真实 CRWD 结果](2026-11-03-p7-frontend-f1a-evidence/browser-f1c/browser-check-real.json)（32/32）
- [合成几何结果](2026-11-03-p7-frontend-f1a-evidence/browser-f1c/geometry/browser-check-geometry.json)（72/72）
- [来源一致性结果](2026-11-03-p7-frontend-f1a-evidence/browser-f1c/browser-check-source-identity.json)（2/2）
- 合成夹具截图：`geometry/desktop-1440x900-rot{0,90,180,270}.png`、`mobile-390x844-rot*.png`、`narrow-900x800-rot*.png`、`*-page-fallback.png`、`*-return-target.png`
- 真实截图：`desktop-1440x900-01-real-target.png`、`mobile-390x844-01-real-target.png`、`narrow-900x800-01-real-target.png`、`02-zoom.png`、`03-return-target.png`、`04-direct-source.png`、`05-derived-input.png`
- F2 前置：`docs/implementation/2026-11-04-p7-frontend-f2-preconditions.md`

## 5. 未覆盖与剩余限制

- **真实旋转 PDF 样张仍开放**：四种旋转/非零不对称 CropBox 的浏览器验收使用**独立合成几何夹具**（由真实 `analyze_diligence` 生成报告并发布），不是真实旋转年报；真实 CRWD 页面 rotation=0、CropBox 原点为 0。两类结果分别登记，不混称“真实链路覆盖”。
- **页级回退使用合成 narrative 引用**：citation 10 是合成夹具中 page=5、block 无 bbox 的可追溯引用；真实 CRWD 报告全部带 bbox，不代表真实年报已出现页级回退。
- PDF 原件仍最终读入内存（服务端单次 64MB、单段 8MB 上限）；本轮接入认证 Range 分段读取，但没有实现超大文件的流式/分页渲染，超过 64MB 仍受控 413。
- 阅读器为 canvas 安全视图，不提供 PDF 文本选择、注释、附件、外部链接或下载按钮；不是完整 PDF 原生阅读器的功能等价物。
- 隔离报告由真实 PDF 事实/坐标构造，不是正式生产 P5 报告；未修改正式业务数据。
- F1b 的真实段落引用浏览器验收仍开放；本轮只复用并回归其表格路径（36/36）。
- 正式 100 有效/20 无效引用矩阵、10 个 holdout run 的 P7 正式门未执行；不能以本轮 72+32 项浏览器检查替代。
- F2 只有前置工程（同源代理/SSE/输入授权/预算天花板），F2 页面、SSE 客户端状态机与完整创建/取消/恢复验收未实现。
- 未提交、未推送、未合并；主工作区未由本次修改。

## 6. 预览

- 同源入口 `http://127.0.0.1:3000`（`p7_same_origin_proxy.py` → Next 3001 + 后端 8000）；隔离 schema `p7_fe_dev_12c8c8e5feaf43efa999af0a3be56e9e`。
- 真实 PDF 报告：`/reports/588621ba-9607-4678-bc2b-0f4de4f8566f`
- 真实来源：`/reports/588621ba-9607-4678-bc2b-0f4de4f8566f/source/1?citation=1&from=citation-1`
- 合成几何报告：`/reports/9c30e77e-5baf-4bb9-9bfa-8ea641f358b7`
- 合成页级回退：`/reports/9c30e77e-5baf-4bb9-9bfa-8ea641f358b7/source/1?citation=10&from=citation-10`
- 演示令牌只在交付回复中给出，不写入仓库。
