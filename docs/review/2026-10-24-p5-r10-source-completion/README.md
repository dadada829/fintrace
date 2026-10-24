# R10 原件及完整期间后继证据

[最终记录与下一步](../../implementation/2026-10-24-p5-r10-source-completion.md)。承接固定四家公司研究名单，没有因毛利结果或下载失败更换候选。

- `sources.json` / `acquisition.json`：Rubrik 年报、Rubrik/SentinelOne XBRL 包及发行人入口的原始字节摘要；保留 CrowdStrike 获取失败。原件留在 `backend/var/p5-r10-source-completion-20261024/`。
- `rubrik-source.json`：PDF 第 84 页源行、数字坐标、量级、年度列及业务/成本上下文页摘要。
- `xbrl-confirmation.json`：2 个准确完整年度、6 个 PDF/XBRL 金额匹配，属于同次申报确认，不是独立来源交叉校验。
- `native-probe.json`：完整 PDF 原流程解析/抽取实测，191 张表、准确年度候选 0；完整源码绑定。
- `period-diagnosis.json`：原件第 84 页的临时派生诊断，9 个候选为年份精度；不是生产输入。
- `dataset-with-completion.json` / `remaining-web-exposure.json`：56 有摘要文件/47 家族，另 1 网页曝光家族，合计 48 家族；附件和重复披露不增加独立标签。
- `bindings.json` / `summary.json`：复核输入、探针绑定与精确结果。同业准入 0、新 Gold 0、累计 Gold 69；数据库写入和模型发送 0。

离线复核：

```powershell
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r10-source-completion/verify.py --check
```

`--check` 校验原件并重算源格/期间，核对已有探针的源码与原件绑定。重新测量原流程时运行 `probe_native.py --run` 和 `diagnose_period.py --run`；原代码绑定变化后不得用旧探针成绩代表新版本。
