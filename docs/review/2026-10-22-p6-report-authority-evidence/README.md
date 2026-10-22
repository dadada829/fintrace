# 报告授权与内容签核阶段证据

对应代码提交 `cbecb5b`，范围与结果见 [实施记录](../../implementation/2026-10-22-p6-report-authority.md)。本目录保留最终有效检查及首轮失败，不包含数据库凭据、报告存储库或候选通过回执。

`results.json` 按集成用例身份去重；`source-bindings.json` 绑定提交内 19 个文件；`redactions.json` 记录 URI 脱敏的原始摘要及数量；`SHA256SUMS.json` 覆盖除自身外的全部证据文件。

原始未脱敏材料位于本地忽略目录 `backend/var/p6-report-export-20261022/`。本轮不是新候选总验收或真实业务签核，生产保持关闭。
