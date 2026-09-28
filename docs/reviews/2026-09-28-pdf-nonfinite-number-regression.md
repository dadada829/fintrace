# PDF 金额非有限值回归记录

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-28 | `e8cfd31` + 工作树 | 五份真实 HTML/PDF 年报孪生样本；PDF 全量生产解析 | 修复 `Decimal` 特殊值误入 PDF 金额比较的问题；目标测试 52 通过，PDF 全量解析退出码 0 |

## 1. 修复范围

`Decimal()` 会把 `NaN`、`Infinity` 和 `-Infinity` 解析成 Decimal 对象，而不会抛出 `InvalidOperation`。这些特殊值不是有效财报金额；若流入 PDF 表格的金额排序逻辑，诸如 `abs(value) >= 1000` 的判断会抛出 `InvalidOperation`。

`parse_number()` 现在在 Decimal 转换后检查 `value.is_finite()`，将非有限值作为无效文本返回 `None`。新增参数化回归用例覆盖 `NaN`、`nan`、`Infinity`、`-Infinity`、`+Infinity`。拒绝非有限值的注释放在解析边界，说明原因及受影响的后续比较。

## 2. 真实样本 PDF 全量解析

复跑命令：

```powershell
backend/.venv/Scripts/python.exe scripts/p1_pdf_truncation_eval.py
```

脚本使用 HTML 主路径三大表科目名作为真值，对同一申报的 PDF 表格检查质量闸门通过情况与第 0 列标签完整率。本次 JSON 明细生成于 `backend/var/samples/pdf-truncation-eval.json`（Git 忽略文件）。

| 孪生样本 | PDF 表数 | 低质量表 | 通过质量闸门的三大表 | 通过表的标签完整率 |
|---|---:|---:|---:|---|
| Apple `aapl-10k` | 1040 | 1015 | 0 | — |
| Alibaba `baba-20f` | 272 | 188 | 7 | 0.061、0.111、1.000、0.146、0.106、1.000、0.087 |
| JPMorgan `jpm-10k` | 5873 | 5552 | 0 | — |
| Microsoft `msft-10k` | 372 | 153 | 3 | 0.125、0.118、0.286 |
| Tesla `tsla-10k` | 1396 | 1361 | 0 | — |
| **合计** | **8953** | **8269** | **10** | — |

健康 HTML 参照表共 56 张，标签独行率中位数 **0.10**、p95 **0.22**、最大 **0.90**。因此标签独行率不能作为拒绝 PDF 表格的固定阈值：健康 HTML 表也可能达到高值。

样本结果同时显示，低质量闸门通过不等于标签完整：BABA 七张通过表中有五张完整率低于 0.15；MSFT 三张的完整率均低于 0.29。**本记录不据此关闭 P2 5.7**；事实层 `pdf_guard` 对碎标签的拒收及健康 PDF 表的事实可用性还需单独用生产抽取路径验证。

## 3. 回归测试与静态检查

命令及真实输出：

```powershell
cd backend
.venv/Scripts/python.exe -m pytest tests/test_ingest_normalize.py tests/test_ingest_pdf_context.py
# 52 passed, 1 warning in 0.25s

.venv/Scripts/ruff.exe check app/ingest/normalize.py tests/test_ingest_normalize.py tests/test_ingest_pdf_context.py
# All checks passed!

.venv/Scripts/ruff.exe format --check app/ingest/normalize.py tests/test_ingest_normalize.py tests/test_ingest_pdf_context.py
# 3 files already formatted
```

pytest 输出 1 条既有 Starlette/httpx deprecation warning，不影响退出码 0。

## 复跑方法

```powershell
backend/.venv/Scripts/python.exe scripts/p1_pdf_truncation_eval.py
cd backend
.venv/Scripts/python.exe -m pytest tests/test_ingest_normalize.py tests/test_ingest_pdf_context.py
.venv/Scripts/ruff.exe check app/ingest/normalize.py tests/test_ingest_normalize.py tests/test_ingest_pdf_context.py
.venv/Scripts/ruff.exe format --check app/ingest/normalize.py tests/test_ingest_normalize.py tests/test_ingest_pdf_context.py
```
