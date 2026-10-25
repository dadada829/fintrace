# R10 四案业务／成本与来源后继证据

最终结论见[实施记录](../../implementation/2026-10-25-p5-r10-business-comparability.md)，政策见[待拍板 ADR-0063](../../adr/0063-p5-r10-business-cost-and-size-policy-proposal.md)。本目录不产生画像收据、规则 Gold、产品事实或数据库写入。

## 数据与复核

| 文件 | 用途 |
| --- | --- |
| `sources.json`、`structured-sources.json` | 四份完整 PDF、两份 companyfacts 及两份 submissions 的实际字节绑定 |
| `acquisition.json` | 本轮所有成功／失败的原始获取记录，不把 403 失败改为成功 |
| `mapping-input.json`、`source-mapping.json` | 14 项中文助手来源判断、相关页和短锚点，后者由原件重放页摘要 |
| `financial-source-cells.json` | 四案主表三年度金额、源格坐标、算式、组合诊断及重大权利的近似量级 |
| `structured-periods.json` | 仅指定申报的准确期间、原标签与金额匹配；ARS／10-K 来源差异及税项概念差异明确保留 |
| `native-*.json` | 三份完整原件的真实解析／抽取、源表和拒收原因；不是事实入库结果 |
| `dataset-with-comparability.json`、`remaining-web-exposure.json` | 59 文件／48 家族的曝光后继，另两份 submissions 不虚增正文 |
| `summary.json`、`bindings.json` | 最终精确数字与源码／输入绑定 |
| `validation.json`、`validation.xml`、`validation.log` | 最终定向测试的精确汇总及原始结果 |
| `attempt001/` | 首次探针源码／输出与枚举误用说明；最终结果不用它拼接 |

完整原件及 SEC API JSON 保存在 `backend/var/` 下已登记路径，不将公开年报大文件或私有缓存提交 Git。API 是多期间可变集合，本轮仅消费指定主体的冻结申报，未按 `frame` 或最新金额补值；主体级开发曝光继续有效。

SEC API 语义依据为[官方说明](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)。两案确认是同一发行人／年度，不能称为独立来源；CrowdStrike ARS 与 10-K 申报号不同，PDF 不是原始 10-K 字节。API 当前快照不等于截止时刻的 API 字节，也不提供原实例上下文 ID。

## 复跑

在仓库根运行：

```powershell
# 快速纯离线重放，不重新解析三份完整 PDF
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p5-r10-comparability-evidence/verify.py --check

# 定向拒绝／边界回归，不连接数据库
backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-25-p5-r10-comparability-evidence/test_evidence.py -q --override-ini addopts=''

# 仅在输入或代码变化后显式重新测量；这是只读解析，不是 Rubrik 写入入口
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p5-r10-comparability-evidence/probe_native.py --run --ticker S
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p5-r10-comparability-evidence/probe_native.py --run --ticker OKTA
backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p5-r10-comparability-evidence/probe_native.py --run --ticker CRWD
```

`--run` 会写本目录的后继测量 JSON，因此新源码／新原件研究应先另建证据目录，不覆盖本次已提交快照。`verify.py --write` 只生成研究派生文件，不连接数据库；它不是绕过旧证据变化的验收方式。

原生输出绑定产品基线 `6197615`、探针及依赖清单；以后代码变化导致旧快照重放拒绝是预期行为，应在对应版本复核，后继另留新证据。不能把快速重放冒称重新跑了完整解析。

测试验证来源字节／摘要漂移、保护主体提前拒读、错误主体／申报／期间／币种／冲突／日期／类型拒收、其他申报不能覆盖冻结输入、来源判断不能升级业务签收，以及原生探针绑定真正生效。没有用这些工程测试证明业务判断已获独立复核。
