# ADR-0069 泛化路线修订记录

- 日期：2026-10-31；用户采纳 A → B → C 建议并要求优化 ADR。
- 交付：[ADR-0069 修订版 3](../../adr/0069-first-batch-note-evidence-contract.md)，同步统一方案、总体方案及进度索引。
- 决策：A 三类跨公司泛化；B 按余额、细分口径、年度费用收益、现金流、行业/特殊单位扩展；C 按无标签 HTML、简单/复杂文本型 PDF、扫描 PDF 扩展；事实维度在 C 后另案。
- 技术边界：公共语义校验与来源适配分离，保留唯一写入器、完整期间证据、版本兼容和主表优先；新增支持按指标与格式分别登记。
- 验收：每类至少两家独立发行主体，开发与独立样本分离；保留失败和样本转用记录，未覆盖不计通过。泛化与自然补缺价值分别报告。
- 状态纠偏：历史开发 17 格与 C4 专项通过，Apple 0/5，A 未通过；新增 B/C 路线尚未实现。原始结果只读核对，未重新运行产品测试。

文档核对通过：7 份原稿摘要一致，49 个相关本地链接有效；历史开发参考格合计 17，Apple 0/5。产品测试未运行，数据库与模型调用均为 0。

原稿与摘要见 [before-manifest.json](before-manifest.json)；文档核对结果见 [verification.json](verification.json)。复跑入口：在仓库根目录执行 `backend/.venv/Scripts/python.exe docs/review/2026-10-31-other-generalization-plan-evidence/verify.py`。

本次仅修订方案、进度索引及文档核对材料；没有数据库/模型调用，未 commit、未 push。
