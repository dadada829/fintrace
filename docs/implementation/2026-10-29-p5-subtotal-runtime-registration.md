# SAP两原件隔离摄取、事实提交及独立回读

两份原件按版本分别创建专用开发来源环境，使用现有迁移、parse_document、store_document、原生extract_facts及唯一Committer。仅选择已签收24源格对应的原生候选，未人工构造数值、期间或范围。每份原件原生抽出12候选，各写入12条；冲突拒收、同值重复、缺口、溯源失败及被替代事实各0，合计24条。

独立reader在只读事务回读每条事实、真实源格坐标、金额、准确时点、EUR／百万和合并范围，24／24一致。2024比较列的两版本分别留在各自环境，不互相裁决覆盖；按来源分配的不同技术entity_id不代表不同经济发行人，均为SAP／CIK1000184。

随后由原生submit_job和IngestRuntime生成两条真实成功持久作业，复用已登记文档，分别保留12,810,994及12,023,468字节完整原件；原件字节一致。自动事实及embedding关闭，未二次生产事实或调用模型。持久作业后的后继环境已snapshot_environment并verify_environment通过，供原生read_snapshot使用。

[两版本摄取及回读目录](../review/2026-10-29-p5-subtotal-runtime-evidence)包含各自ingestion.json、readback.json及auditable-source/job.json、reader-binding.json。最初reader-binding是作业登记前的历史环境，后继快照须引用auditable-source下的绑定，不混用。

初次回读探针错误使用不存在的f.value列，摄取事务已提交；按模型改为value_num及实际源格关系后，恢复仅读取既有事实，没有二次提交。失败摘要另存initial-readback-failure.json。生产核心及原件均未改。

由负责人运行新批次专用环境脚本，非工程账户新部署验收；脚本复用旧bootstrap的资源命名前缀，不代表这些是R11案例。凭据只在私有backend/var批次目录，原件来源库保留。Ruff／格式及提交门通过；本次真实检查是源格／事实只读回读、成功作业原件逐字校验及环境复核。未新增Gold，Gold74，模型调用0。
