# P2 统一评测结果

状态：**failed**。开始时间：2026-10-04T12:14:24.956245+00:00。
代码版本：`38dad177e4dc441fa44bc821da9871a6a14a339f`；manifest：`2a9ac68189ab180dc6f6de7556454e25a91fa8e34bcd2561e3f603fd62b3ee88`。

production_sha256：`af61d836a72b2ca704e7cb272ed9370979eeac4d92bf053722cd5c7f60475b5e`。
evaluator_sha256：`fe28740525739f8f99078fe18f1dc4c0f793682c70d834b7275d0a4b2a37b8c4`。
运行用途：regression；实际未见保留报告：0/1。

计数：match=34，mismatch=0，no_data=0，unscored=0。
返回精确率：34/34。
覆盖率：34/34。
全分母 exact：34/34。
A_SHARE exact：34/34。
官方比对：0/0。
严重错误：0。
未通过的门：market_slices。
尚未满足：试运行集不能关闭 P2；缺少绑定 manifest SHA256 的人工审批；核心集须有 SEC/A股各10份年报；不足3个行业；不足2个报告期；可评分事实不足400条或有文档不足20条；文档级未见 holdout 不足20%；已消费样本回归运行不能关闭 P2；官方双来源可比较事实不足100条（辅助来源不计入）。
运行硬门：成功退出 2/2；跳过测试 0。

完整数值与分组：[summary.json](summary.json)；逐事实结果：[cases.csv](cases.csv)；来源审计、重放、回滚和硬门原始输出：[details.json](details.json)。
此文仅保留最终结果；完整核心、真实审批和全部硬门同时通过才能关闭 P2。
