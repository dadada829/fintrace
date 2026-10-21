# P6 续批竞争与恢复证据

最终分母：final-v2.xml 为 16 项新增集成，regression.xml 为既有模块回归，unit-hook.xml 为当前工作区强制单元。results.json 汇总数字；final-v2/ 保存受限登录和来源流程实测回执。

candidate.json 保存测试时源码/配置和解释器依赖摘要，source/ 保存本轮 4 文件和仅行尾不同的既有迁移原字节。完整源代码可按结果中的 code_commit 还原；SHA256SUMS.json 覆盖本目录除清单本身外全部文件。

复跑：在仓库根设置 PYTHONPATH 为仓库根、PYTHONUTF8=1，进入 backend，执行 .venv/Scripts/python.exe -m pytest tests/test_p6_renewal_races_integration.py -m integration。P6_DECISION_EVIDENCE_DIR 设置为新的输出目录可保存 JSON。需要现有私有测试 PostgreSQL；夹具创建随机 schema/临时受限角色并 finally 清理，不需要任何付费模型请求。

repro.xml 为原始 7 项中的 5 个缺陷失败/2 个正对照；repro-start.xml 是旧 prepare 误关闭新待批动作的真实反例。repro-workflow.xml 为 fixture 别名修正前的 2 个测试搭建错误，不作为产品缺陷；repro-workflow-v2.xml 的 2 个失败为实际来源恢复阶段缺失。fix-v1、final 和 workflow-fix 是中间通过记录，最终数字只取 final-v2。既有回归启动于最后来源续批补丁前，结果的复用范围见实施记录，不冒充完整统一候选。

所有时间/预算/许可变更只作用于测试自有行；无私钥、生产连接配置或令牌配置归档。URI 密码遮盖记录见 redaction.json。standalone 与来源流程身份边界不同，不能合并宣称 16 个实际受限登录用例。
