# R10 已有年报服务组合诊断

原件复用 Okta 和 CrowdStrike FY2026 完整 PDF。2 原件、14 个主表源格、6 个合并金额与既有快照一致，2 个完整原页经 Poppler 渲染并目视核对，12 项定向检查通过。全部合并 GAAP 原值保留，诊断不替换事实或判断影响是否重大。

复跑：`backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r10-service-mix-evidence/diagnose.py`；检查：`backend/.venv/Scripts/python.exe -B -m pytest docs/review/2026-10-26-p5-r10-service-mix-evidence/test_diagnostics.py -q`。`record_result.py` 绑定本地 JUnit、原件、快照、页面与计算；冻结证据变化时拒绝覆盖。原件和原页 PNG 均保留 private，未复制进 Git。

见[独立复核卡](review.md)与[精确结果](summary.json)。来源访问失败沿用前批收据，未再请求网络。最终控制关系及完整画像批准仍开放，本卡不能代签回执。Gold 74（36 正／38 负）保持，写库、模型及准入增量均 0。
