# R10 同业准入研究证据

最终结果与后续范围见[实施记录](../../implementation/2026-10-24-p5-r10-peer-admission-research.md)。本包只登记公开开发来源；`peer` 是研究用途，未签发同业资格。

- `cohort-intent.json`：读取本批毛利前固定四家来源候选、期间、截止和不替换原则。
- `sources.json` / `acquisition.json`：成功取得的原件及入口摘要、下载失败；原始字节保存在 `backend/var/p5-r10-admission-research-20261024/`，未随 Git 再分发。
- `cases.json`：两份完整 PDF 的 6 个 GAAP 源格、2 条毛利算式、数字坐标、实际核对页及未决期间资格；没有人工 Gold。
- `size-sensitivity.json`：既有三对的精确收入比及四档诊断，共 12 项、通过 0；没有选定规模政策。
- `dataset-with-research.json`：有本地原件摘要的开发曝光后继，53 文件/46 家族；包含 1 份补充 XBRL 展示文件。
- `web-exposure.json`：额外 2 个已通过网页内容曝光的家族，原件摘要缺失；与前述台账合计 48 个曝光家族，均不得充未见。
- `bindings.json` / `summary.json`：输入及脚本绑定、PDF 库版本和精确汇总。

离线重放：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r10-peer-admission-research/verify.py --check
```

重放依赖已登记的本地来源缓存；缺失原件应明确失败，不以搜索摘要替代。`--write` 仅用于本次证据生成，后续复核使用 `--check`。业务准入 0、新增 Gold 0、累计 Gold 69、模型发送 0；原件缺口和业务政策继续开放。
