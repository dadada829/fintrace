# 三案 PDF 主表恢复证据

最终结果见[实施记录](../../implementation/2026-10-25-p2-pdf-text-alignment.md)。这是原生解析／抽取候选资格验证，不是入库或同业业务准入。

| 文件 | 用途 |
| --- | --- |
| `sources.json` | 复用已曝光、字节冻结的 S／OKTA／CRWD／RBRK 完整原件 |
| `capture.py` | 从完整原件捕获三份主表及 Okta 相邻页；夹具在 `backend/tests/fixtures/p2/pdf-text-alignment.json` |
| `probe_native.py`、`native-*.json` | 四份完整原件的实际原生解析／候选及源表，绑定测量期间源码和运行版本 |
| `verify.py`、`results.json`、`summary.json`、`bindings.json` | 重放原页快照、完整测量绑定、三年度 36 个唯一输入及本期算式；不调用数据库 |
| `focused-final.*`、`evidence-final.*`、`validation.json` | 最终 40 项聚焦产品／4 项证据回归，精确汇总与原始结果 |
| `before.*`、`targeted.*`、`targeted-retest.*` | 初始失败、早期受影响组及旧预期更新后的定向复测，不能冒称最终候选整体成绩 |
| `continuation-before.*`、`focused-before-title.*`、`before-title.patch` | Okta 误合并的实际复现及仅分策略尾表仍不充分的中间状态 |
| `before-continuation-boundary/` | 首次完整测量误合并时的 Okta 原生结果、汇总、脚本、夹具及产品补丁 |

所有历史失败和旧候选保留；最终输出在本目录顶层。运行材料不删除，不覆盖上一阶段的同业研究、Rubrik 摄取或工程数据库。

## 快速离线复核

```powershell
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p2-pdf-text-alignment-evidence/verify.py --check
```

该命令从完整 PDF 重新捕获相关原页，核对夹具、源码和已完成的全文解析结果；不会再次解析四份全文，也不会连接数据库或发送模型请求。三年度金额逐期间绑定，不能只比较金额集合；独立主表视图不能混入相邻报表页。旧源码绑定的证据不因新代码变化而回写。

## 必要时的全文测量

仅在原件、代码或相关依赖变化后，为新候选另建后继目录并显式运行。下列入口会写顶层 `native-*.json`，不得覆盖本次已提交的历史快照来掩盖变化：

```powershell
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p2-pdf-text-alignment-evidence/probe_native.py --run --ticker S
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p2-pdf-text-alignment-evidence/probe_native.py --run --ticker OKTA
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p2-pdf-text-alignment-evidence/probe_native.py --run --ticker CRWD
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p2-pdf-text-alignment-evidence/probe_native.py --run --ticker RBRK
```

四份测量均有开始／结束绑定校验；测量过程中修改源码或夹具会拒绝封存。本轮没有调用 Committer、持久摄取、写入脚本或生产入口。
