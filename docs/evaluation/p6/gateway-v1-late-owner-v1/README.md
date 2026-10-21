# P6 存活旧 owner 迟发专项

14 个真实独立 worker 场景：四工具 × 暂无回执/已有响应/无回执能力，另含 L2/L3 各一个撤权场景。假供应商幂等关闭，主线程与 heartbeat 一起暂停，lease 自然过期后接管。

[逐案结果](cases.csv)和[清单](manifest.json)包含身份、旧 worker PID、前后 fencing、发送/写入及预算；完整结论见[实施记录](../../../implementation/2026-10-20-p6-late-owner.md)。这不是全部 WP06 统一冻结。
