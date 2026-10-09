# 作废权限探针快照

这些文件保存账号名称不符时的原始日志和当时错误汇总，**不能作为最终通过证据**。最初探针硬编码不存在的 `fintrace-holdout-runner/scorer`，将 runuser 执行失败误计为读取拒绝；权限计数、deployment passed 及 verification passed 在这份快照中无效。

已按真实 UID 1000/1001/1002 解析实际账号 `fintrace-engineer/runner/scorer`，校验身份后重测。新探针只有 test -r 明确返回专用退出码 42 才计拒绝，任何启动错误或 stderr 均失败；实际错误日志已转为回归用例。最终结果位于上级 deployment.json 和最终 verification.json，旧日志不重写。
