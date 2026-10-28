# ADR-0065 多来源画像实施

用户已于2026-10-28明确要求根据ADR-0065继续推进，方案A据此采纳为开发实施；不批准四案金融资格。

模型阶段已加入不可变来源需求、真实来源引用及画像证据包：稳定排序、重复／身份冲突拒绝、日期证据成对、删源保留缺口、主财务来源与快照的主体／环境／原件核对。`ReportingProfile.evidence_bundle`缺省省略，既有命题摘要与输入身份保持。XML只在画像模型内保留unknown，财务类型不放宽。

当前尚未开放输入v3：旧输入拒绝非空多来源包。来源登记核验、v3资源并集、比较与报告／R12接线尚待后继实现，不能以模型测试代替运行资格。

实际定向检查72项通过，失败0、跳过0，含9项新证据契约检查及既有同业、业务、政策签收和R12检查。原CRWD／OKTA工程探针逐字复放一致；单文件mypy及定向Ruff通过。首次扩展测试因缺仓库根PYTHONPATH发生2项收集错误，设置正确路径后完成上述同组检查；保留[最终与失败收据](../review/2026-10-28-p5-r10-profile-model-evidence/tests-final.xml)。现有Starlette/httpx弃用提示仍存在。没有调用模型或读写数据库，未计Gold。

复跑（仓库根，需将仓库根与backend加入PYTHONPATH）：`backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p5_profile_evidence.py backend/tests/test_p5_peers.py backend/tests/test_p5_business.py backend/tests/test_p5_reviewed_policies.py backend/tests/test_p5_policy_timing.py -q`。

下一步接受限来源核验及v3冻结登记，再完成离线比较／报告和日期边界回归；四案公开日期、完整业务画像与集团判断继续独立保留缺口。
