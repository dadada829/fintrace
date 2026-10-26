# Alphabet／NVIDIA R06 双年度事实输入准备

2 份既有原件、249 表／2540 原块、8 个准确年度主表候选，15 项检查通过。Gold 74 不变，无写库、模型或新独立意见。工程摄取和快照验收由下一阶段接续。

[阶段记录](../../implementation/2026-10-26-p5-r06-goog-nvda-preparation.md)、[源清单及八候选](source-spec.json)、[字节绑定](bindings.json)、[最终汇总](summary.json)。`tests.xml` 为早期 14 项成功检查，最终采用 `final-tests.xml` 的 15 项，不重复计数。

在仓库根离线重放（只读已有原件，无网络、数据库或模型）：

```powershell
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r06-goog-nvda-preparation-evidence/prepare.py
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r06-goog-nvda-preparation-evidence/record_result.py
```

当前来源曝光清单继续使用 Chevron 时间补证的 60 文件／48 家族及对应实体级排除后继；本批未取新正文、未恢复任何来源的未见资格。新源清单只用于本案工程事实准备，不扩大比较政策或自动生成新标签。
