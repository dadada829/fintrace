# G4 独立标注与签收回执

送审范围为五组各 12 个场景和 6 个权限与重放反例，共 66 题。题册和来源清单已绑定至下列空白表单，由独立侧按原件填写。 [题册及来源](g4-independent-handoff-v1.md)

| 文件 | 填写内容 |
|---|---|
| `gold-form.json` | 按题号和步骤填写 `expected`。可答步骤记录主体、期间、指标、口径、币种、单位、原值和对应 PDF 原格。`source_cells` 记录报告 ID、原件摘要、零基页索引和格坐标；同比题分别记录本期和基期。澄清、拒绝及隐藏内容按预期出口填写。`allowed` 和 `gold_episode_ids` 分别登记检查点可见候选及召回参考事件。 |
| `scoring-manifest-form.json` | 仅保留已签题作为正式独立组，按实际曝光检查填写 `exposure`，将 `score_step` 的 `expected`、`allowed` 和 `gold_episode_ids` 同步到正式判分题单。题号、脚本族、来源族由题册生成。 |
| `return-form.json` | 记录资料保管者、独立标注与复核人员、签收日期、已签和排除题号、分歧处理、标准答案和正式判分题单的文件 SHA-256。由保管者确认私有曝光范围和合格报告。 |

标注表中的步骤编号和选中材料以原题册为准。标准答案及含答案字段的判分清单由独立侧保管，交给运行方的是填完的 `return-form.json`。

从仓库根目录生成同版空表。

```powershell
.\backend\.venv\Scripts\python.exe scripts/adr0079_g4_handoff.py prepare <新输出目录>
```

核对返回的签收范围和每组缺额。

```powershell
.\backend\.venv\Scripts\python.exe scripts/adr0079_g4_handoff.py verify <签收回执.json>
```

独立侧在拥有私有附件时加上 `--gold <已封存的标准答案.json> --manifest <正式判分题单.json>`。工具会对照文件摘要、原题号和来源族，并逐题比较封存答案与实际判分输入。该检查属于首跑前的资料核对。 [G4 验收协议](../../fintrace-v1-acceptance.md#3-分阶段放行拟定值)
