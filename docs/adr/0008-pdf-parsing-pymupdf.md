# ADR-0008：PDF 解析选 PyMuPDF（接受 AGPL 许可）

- **状态**：已采纳
- **日期**：2026-09-17
- **关联阶段**：P1
- **相关代码**：`app/ingest/parser.py`（待实现）

## 背景

财报解析是本项目的技术壁垒所在（表格还原质量直接决定后续所有指标），
所以 PDF 解析库的选择权重很高。而 PDF 解析库的许可证差异极大，
这个选择会直接影响项目整体的许可证。

## 决策

**选 PyMuPDF（`fitz`），并接受 AGPL-3.0 许可。**

理由：本项目是**个人非商业项目**，AGPL 的传染性约束在现阶段不构成实际限制。
换取的是：

- 单依赖覆盖文本层抽取、版面 block 切分、内嵌表格识别（`page.find_tables()`）、
  页面渲染图四件事，不需要组合多个库
- 表格识别有 `strategy="lines"`（线框表）与 `strategy="text"`（无框表）两种策略，
  正好对应 planned 的降级路线
- 渲染页面图直接供 OCR 使用（扫描件场景）

## 备选方案

| 方案 | 许可证 | 为什么没选 |
|---|---|---|
| `pypdfium2` + `pdfplumber` | BSD/Apache + MIT | 许可证友好，但需要两个库配合，表格识别能力弱于 PyMuPDF，会显著拉长 P1 工期 |
| `pdfplumber` 单用 | MIT | 无文本层渲染能力，扫描件场景缺手段 |
| `camelot` | MIT（但依赖 Ghostscript，Ghostscript 为 AGPL） | 事实上没有规避许可问题，且依赖外部二进制 |
| `unstructured` | Apache-2.0 | 抽象层过厚，表格结构细节可控性差；依赖体积大 |
| 自研 PDF 解析 | — | 投入产出比完全不成立 |

## 代价

1. **AGPL 是传染性许可**：若未来需要闭源分发或商用，必须整体替换。
   为此 `app/ingest/parser.py` 必须保持为**可替换的接口层** ——
   对外只暴露统一的 `PageData` / `TableData` 结构，不把 `fitz` 的类型泄漏到业务代码
2. 需要在 README 与本节显式声明 AGPL 依赖，避免后续使用者误判许可
3. PyMuPDF 为 C 扩展，需确认目标平台有 wheel（Windows / macOS / Linux 主流平台均有）

## 回退路径（已记录，避免临时决策）

若需切回宽松许可：

1. 用 `pypdfium2` 替代文本层与渲染（API 差异小，`PageData` 结构不变）
2. 用 `pdfplumber` 替代表格识别（线框表效果可用）
3. 无框表与扫描件的效果会下降 → 通过 `TATR`（表格结构识别模型）补足

因此**接口层设计比实现选型更重要**：只要 `parser.py` 的返回结构稳定，
替换成本可控。

## 备注

本决策原记录于 [ARCHITECTURE.md](../../ARCHITECTURE.md) 的 ADR-07（架构总览表），
此处为正式记录并补全背景与回退路径。ADR-07 已指向本文件。
