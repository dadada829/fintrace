# other 表修复：采用 ADR-0069 的 C0/C1 实施结果

- 日期：2026-10-30。
- 实施依据：用户明确授权采用 [ADR-0069 修订版 2](../adr/0069-first-batch-note-evidence-contract.md)，作为原[统一修复方案](../plans/2026-10-28-other-table-facts-repair-proposal.md) other 分支的具体操作方案。
- 当前结果：C0 基线与 C1 来源证据/快照兼容已实现并离线验证；C2 准入抽取、C3 写入复查、C4 真库及 C5 集成尚未完成。未 commit、未 push。

## 实现与验证

| 内容 | 改动及结果 | 验证 |
| --- | --- | --- |
| C0 真实基线 | 按冻结 plan 核对三份原件 SHA-256、259 张表；原有事实候选仍为 354 | [原件探针结果](2026-10-30-other-table-repair-evidence/c1-source-evidence.json) |
| C1 原始标签 | 接入现有 TableCollector 事件，不另生成表序号；逐格保留全部标签属性、可见数字文本、隐藏状态和作用域内命名空间 | 多标签不覆盖、隐藏标签及局部命名空间回归 |
| C1 context/unit | 保存实际引用的原始资源树；重复 ID 保留为列表，缺失资源不填默认结果 | 重复资源/缺资源边界；17/17 参考格取得唯一可见绑定与对应资源 |
| C1 快照 | 新写 facts-source-v3；v1/v2 按原字段集合读取，来源证据为空；旧格式不能携带新证据 | 旧原件快照、字段篡改、新版往返和旧版矩阵 |
| C1 持久形态 | 新证据进入既有 tables.extract_quality.inline_source_evidence，坐标键按 row,col 转换，JSON 往返一致 | 纯构造与序列化验证，尚未真库读回 |

受影响回归本次 **398 通过、0 失败、0 错误、0 跳过**，见 [JUnit](2026-10-30-other-table-repair-evidence/affected-tests.xml) 和[汇总](2026-10-30-other-table-repair-evidence/summary.json)。范围按 ingest、inline、source_snapshot、upload_facts、facts_production、PDF 修复相关测试筛选，其他 5696 项未执行，不是全量通过。Ruff 及 6 个受改动生产文件的 mypy 检查通过；有 1 条既有第三方 FastAPI/Starlette 弃用告警。

“17 格证据采集完成”不等于“17 格附注业务资格恢复”：主体/合并范围、指标净额/合计、期间及变换语义尚待 C2 逐项判断，Committer 防线尚待 C3 接通。other 的旧抽取拒绝行为继续保留，未新增附注活跃事实，未把采集成功标为 qualified。

本阶段没有数据库、模型或 embedding 调用。C4 真库仍需重新检查之前的维护连接状态。PDF 历史成绩保留，本次共享字段/快照改变后的相关测试已补跑，不能将早先数据库候选直接视为本次候选。

## 接续步骤

按 ADR-0069 接续 C2/C3：实现共用资格判断、格级期间及三类抽取；从受信任持久来源重建证据，校验先于去重，并保持 rule/html_table/note 权威。随后才升级完整附注生产器、运行 C4/C5。主表优先、17 格裁决和 WF-2 新样本实际补缺分别验收。

复跑：在仓库根执行 `backend/.venv/Scripts/python.exe scripts/other_table_evidence_probe.py`；测试在 backend 运行 `python -m pytest tests -k "source_snapshot or upload_facts or facts_production or inline or ingest or pdf_text_recovery or p3_complete_source"`。原始开发样本的曝光身份保持不变。
