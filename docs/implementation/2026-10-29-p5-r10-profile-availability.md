# ADR-0065 后继画像可得性准备

登记及报告接线后，自动进入四案画像准备。使用既有18项来源目录与14项持股时间线，对照原冻结清单验证元数据摘要，并逐份解压32原件核对SHA，将实际申报公开日绑定到该份运行来源；持股事件日另存，不替代公开日。四案规模带从已采纳ADR-0063的真实快照／收入fact_id归属复用，不依毛利选择。

[准备汇总](../review/2026-10-29-p5-r10-profile-availability-evidence/summary.json)：32附加原件公开日已绑定，4规模归属已带入，主财报原PDF公开日仍仅CRWD一份有同字节依据。后继工程输入的运行缺口从51降至15＝3主财报公开日＋4适用性复核＋4技术资格＋4完整画像复核；这是工程字段的计数，不能替代真实业务画像完整性判断。[业务草稿](../review/2026-10-29-p5-r10-profile-availability-evidence/business-profile-drafts.json)中集团、完整行业／模式和复核仍为空，旧业务意见保持原明确范围。

[后继输入](../review/2026-10-29-p5-r10-profile-availability-evidence/inputs.json)仅是冻结准备候选，未重新登记或签发资格；仍使用明确的工程画像字段，不能导入正式业务画像。其摘要为`71fe1445049fa1a9022fc03c137cd5b52b8b501569140f6707df3a0859a4b4e0`。金融批准、Gold、数据库写入及模型调用均0。32归档原件及4既有财务快照均复用，来源账本没有新增完整原件。

S的固定官方ARS补查被工具以正文过大拒绝，工具报告16,866,135字节；既有财务PDF为1,980,037字节。[补查收据](../review/2026-10-29-p5-r10-profile-availability-evidence/s-ars-followup.json)记录的是工具拒绝，不是源站HTTP状态或已下载完整原件；没有新SHA，不能把该ARS申报日直接贴给原财务PDF。OKTA／RBRK此前不同长度ARS也不转移日期。

可复放：仓库根运行`backend/.venv/Scripts/python.exe scripts/p5_prepare_bound_profile_dates.py --verify-existing`，实际逐字一致；脚本Ruff／格式通过。验证会拒绝变化后的元数据、归档或快照／收入身份；不覆盖冻结结果。

剩余工作：取得S／OKTA／RBRK所选原PDF的可回查公开依据，整理适用时点和完整业务命题，完成真实技术资格登记及适用复核。已有控制包“通过”及四项成本业务意见不重问，也不代签集团身份。统计、Gold74、M4/M5和生产门保持。
