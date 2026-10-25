# 五项周转来源复核证据

五项实际共同答复“值得提醒 已核对原文”保存为来源意见，T1/T3/T5 新增三条正例，T2/T4 保留提醒但暂缓单侧标签。累计 74 Gold（36 正／38 负），22 项定向检查通过。详见[实施记录](../../implementation/2026-10-25-p5-turnover-source-review.md)。

- `input-manifest.json` 固定 K1/K2/K10/K11/J7、十份已曝光原件、已有意见排除及元数据摘要；先排除保护主体再读取原件。
- `prepare.py` 重验全部源格和重叠佐证，`verify.py` 独立解读 iXBRL 并核对期间、完整语境及未取得的资格；50 次源格出现对应 36 个不同坐标。
- `render.py` / `review.md` / `contexts.json` 保存提问时的中立卡和 16 个完整原文块；模板与候选判断保持准备时的空值，实际结果另存。
- `record_review.py` / `review-response.json` / `notice-records.json` 保存真实原话、空的本人理由及投射边界；新旧 Gold 后继不重写旧文件。
- `test_evidence.py` / `tests.xml` 是 22 项有效结果；`record_result.py` / `summary.json` 绑定实际验收与最终源代码，`legacy-gap-scope.json` 澄清旧 36／17 及 M4 子集 18／7 的分母。

原件继续使用登记 private 缓存；研究与历史失败日志保留在 `backend/var/p5-turnover-review-20261025`。源码格式整理前的汇总绑定副本保留为 `attempt001`，最终结果只看当前 `summary.json`。没有新数据库、模型或运行输入。

```powershell
# 仓库根，离线只读校验已有结果；缺原件或摘要变化即失败，不下载替换
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-turnover-review-evidence/verify.py
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-turnover-review-evidence/record_result.py
```

`execution-bindings.json` 登记本批代码与解析依赖摘要。产品变化后不能用新版本覆盖旧证据；原件主体在 P3 的 Train/Dev 身份保持，P5 曝光后继不恢复任何未见资格。
