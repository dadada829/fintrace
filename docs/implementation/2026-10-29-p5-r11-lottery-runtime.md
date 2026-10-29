# Lottery FY2023后继原件真实摄取与只读回读

已将负责人独立签收的FY2023完整SEC原件摄取至本批新建专用开发库，并以独立只读角色、提交后新连接回读。原件SHA `9418056864d9e92f9b4ec23dabe1c438094401798052e4fb76b558f40c700595`，1,983,073字节；签收仅用于开发候选。

实际结果：1文档、1307块、65表、1063切片，事实0、向量0、模型调用0。完整审计上下文16块逐项核对原文与锚点；意见段落落入唯一生产文本切片，已形成绑定真实doc／chunk／block的NarrativeSource。[摄取收据](../review/2026-10-29-p5-r11-lottery-runtime-evidence/ingestion.json)与[只读回执](../review/2026-10-29-p5-r11-lottery-runtime-evidence/readback.json)分别保存。原排版表保留在原件解析证据中，未宣称其完整网格已持久化为L1表。

本批由负责人运行脚本创建独立开发库及受限reader，沿用既有迁移和store_document；不是工程账户新部署验收。凭据仅存私有backend/var目录，未归档Git。原件库保留供后继绑定，不涉及原画像来源库或已有验收库。

首次摄取提交后，回读校验把数据库NULL与解析空字符串判成不一致；按旧来源核验约定统一空文本表示后，16块回读一致。恢复时复用已提交文档，禁止重复创建主体；回读恢复前一次重复执行曾触发CIK唯一约束并回滚，没有重复文档。脚本现按冻结摄取回执恢复，成功回执存在时拒绝重跑。Ruff／格式及提交检查通过；没有修改产品核心或运行全量业务测试。

复现入口为scripts/p5_register_lottery_fy2023_source.py。后继需冻结实际来源环境、为完整Disclosure构造命题并绑定已签收分类，再执行数字类型／引用／R11报告核验。当前只有来源摄取和回读完成，没有新增Gold或将旧图片案未评估项改为通过；旧R11分母保持。

## 后继环境冻结

摄取提交4cc99f3后自动继续，以受限reader完成snapshot_environment及verify_environment，两次连接确认实际来源环境一致。reader-binding.json冻结数据库／角色／迁移／结构及表计数等身份，environment-verification.json绑定该文件SHA；均在上述证据目录归档。复核入口为同一脚本--freeze-environment，不重摄取、不新增事实或Gold。Disclosure及R11运行准入仍待后继构造。
