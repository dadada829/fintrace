# F-02：问答校准加载与离线准备

## 当前状态

按用户选择，维持剩余 **3.33227264 元**，本阶段只完成应用接线与离线准备，新增模型调用 **0**、费用 **0 元**。旧调用和未知费用均保留，没有启动新一轮真实评分或拟合。

**加载接线完成；真实校准与业务验收尚未完成，F-02 不关闭。** 默认注册表仍为空，没有将隔离测试数据或失败的旧校准启用到应用。

## 旧结果不能直接复用

复查原有 880 次调用的冻结结果。`Qwen/Qwen3-Reranker-8B` 的旧阈值为 `0.9439706206321716`；Dev 正例 42、反例 13，命中正例 41、误收反例 2，误报率 **2/13 = 15.38%**，超过 5% 门槛。另有 3 个反例没有可贡献分值，仍保留在原分母内。其余三条路径亦未通过，原记录未登记生产校准。

当前上传语料与旧语料、检索实现不同，不能仅凭模型名称相同复用。见 [旧校准审计](2026-11-09-answer-calibration-evidence/legacy-audit-v1.json)。

## 应用接线

- 新增 `retrieval.calibration_file` 与 `calibration_sha256` 静态配置；两项须同时设置。应用创建时核验摘要、格式和既有 Train/Dev 资格，每个应用独立持有注册表，重启后重新读取。
- 首版只支持 **纯文本问题、text_retrieval 路由、实际 rerank 评分**。校准绑定模型、供应商、向量维度、检索参数、检索源码摘要、持久语料快照及请求的解析版本；失配时仍返回 `score_uncalibrated`。不将该资格扩到数值题、诊断题或降级路径。
- `/retrieve` 与上传问答 `/answers` 传递同一应用的校准。引用回查、充分性判断和原有冲突判定继续生效；有校准不代表缺证据时也能回答。
- 未配置时保持独立空表，不回退到其他应用或进程测试登记的表，也不新增全语料摘要查询。配置了非空表时，每个存在排名链的请求核对当前语料快照；本阶段未测量该模式的生产性能。
- 校准引用带产物 SHA，可从返回的排名记录追溯。没有生产启用或业务库迁移。

语料摘要覆盖原件身份、实际切片正文与定位、词项、向量正常写入的生成时间和索引作业身份。新文档、重切片或重新索引都会使旧快照失配；后续评分与部署须核对相同绑定。当前绑定见 [binding-v1.json](2026-11-09-answer-calibration-evidence/binding-v1.json)。

F-03 的历史解析器身份缺口仍保留：旧持久语料不追认为当前源码解析的产物；请求未显式提供版本时仍显示按应用版本绑定的告警。本次没有借校准关闭该缺口。

## 离线题集草案

| 用途 | 发行人 | 正例 | 反例 |
|---|---|---:|---:|
| Train | Chevron、Walmart、Okta | 20 | 20 |
| Dev | Microsoft、NVIDIA | 10 | 10 |
| 回归，不进入 Train/Dev | Rubrik | 2 | 2 |

共 **64 题**，原件摘要逐份与持久原件核对，32 个拟定正例均找到原文入口，64 题均离线解析为文本问题。PDF 使用零起始物理页索引；HTML 只记录归一化文本定位，不伪造页码。这些定位用于复核，不能冒充产品已交付的引用。

题集是**草案**，反例语义复核仍待完成，未按模型成绩调整标签。反例包括无关问题、主题相关但报告不足以回答的问题，以及缺失或未来材料。各报告都是项目既有曝光来源；Dev 仅表示本轮发行人未参与 Train，不声称全新未见报告。原文存在也不代表检索已能交付充分证据。

见 [完整题集草案](2026-11-09-answer-calibration-evidence/questions-draft-v1.json) 与 [只读回执](2026-11-09-answer-calibration-evidence/offline-read-receipt-v1.json)。原库提问记录 **8 → 8**、模型调用记录 **9 → 9**；没有新增数据库或角色，旧来源费用账目摘要未变。

## 定向验证

**221 个不同检查通过，最终无未解决失败或跳过。** 新增加载检查 23 项；复用本阶段先前已通过且未受后续加载资格收窄及测试调整影响的 198 项。另重查上传依赖保留用例 1 项，不重复累计。覆盖模型/语料/源码/解析版本失配、降级和题型边界、失败验证不导出、发行人及问题分组隔离、重启加载、应用隔离、真实请求依赖接线、空证据与冲突。

这些是隔离合成数据的工程检查，**不是 64 道真实题的测量成绩**。初测 216 项中 1 项失败：匹配用例误用诊断题，超出文本校准适用范围。修正测试问法并保留诊断题拒绝检查后通过；初始 XML 未覆盖。

8 个 Python 文件按 backend 工作目录的定向 Ruff 与格式检查通过，6 个应用源码文件的 mypy 通过，没有运行全量后端。最后仅按项目 Ruff 配置调整导出 CLI 的导入分组与换行，应用和测试源码未变，原检查直接复用。详见 [检查汇总](2026-11-09-answer-calibration-evidence/checks-v2.json)、[原字节归档清单](2026-11-09-answer-calibration-evidence/candidate-evidence-v2.json) 及其 ZIP；归档包含候选源码、测试、原始 XML 和离线准备探针，不包含连接凭据或原件缓存。

## 后续使用

先完成题集语义复核并冻结；具备费用授权后，再执行真实检索评分。沿用既有门槛：Train 至少 20 正例与 20 反例、误报率不高于 5%；Dev 至少 10 正例与 10 反例、误报率不高于 5%、正例召回率不低于 80%。失败和未标注样本不删分母，Dev 不改阈值。

已提供不调用模型的两阶段导出工具。以下命令从仓库根执行，`train-scores.json`、`dev-scores.json` 必须来自真实评分，不可用题集草案或工程测试分值代替：

```powershell
backend/.venv/Scripts/python.exe scripts/export_score_calibration.py fit --rows train-scores.json --binding docs/implementation/2026-11-09-answer-calibration-evidence/binding-v1.json --path rerank --dataset-id upload-text-calibration-v1 --output train-frozen.json
backend/.venv/Scripts/python.exe scripts/export_score_calibration.py validate --rows dev-scores.json --train train-frozen.json --output validation.json --artifact-output calibration.json
```

评分行需包含 `path/query_id/split/issuer_group/score/support_label/actual_path/status/model/config_ref`，与冻结绑定一致。Dev 不得与 Train 共享发行人或问题身份。输出文件不覆盖已有冻结文件；验证失败只保留报告并返回非零退出码，不生成可加载产物。

真实验证及跨公司回归通过后，将产物放到部署目录，在 `backend/config.yaml` 设置其路径与 SHA-256 并重启；相对路径以 backend 为基准。确认日志 `score_calibrations_loaded`、返回的 `ranking.calibration_ref` 及适用绑定。当前两项配置均为 null，**尚无合格真实产物可启用**。仍需实测 Rubrik、其他公司、证据不足与冲突场景，才能判断 F-02 业务目标是否达成。
