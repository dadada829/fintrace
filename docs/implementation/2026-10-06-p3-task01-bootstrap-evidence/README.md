# P3 Task 0/1 本轮原始证据

报告见 [交付记录](../2026-10-06-p3-task01-bootstrap.md)。本目录证据按原始字节保存；
`.gitattributes` 和三个文本修正 pre-commit hook 只对本目录禁用文本改写，
JSON/密钥/文件大小/代码门仍有效。凭证不进入这里。

| 文件 | 用途 |
|---|---|
| [baseline.json](./baseline.json) / original-*.snapshot | 原 HEAD、1084 个既有文件 hash、10 个可修改原稿快照；其余 1074 个文件受保护 |
| [public-pilot-perf.json](./public-pilot-perf.json) | 最终三轮真实公开试测、逐请求耗时、生产模型配置 hash |
| [public-pilot-perf-initial.json](./public-pilot-perf-initial.json) | 初版预热不足的测量，保留不用作最终门 |
| [runtime-roles.json](./runtime-roles.json) | 实际权限及禁用 readonly 默认后写入仍拒绝 |
| [final-database-state.json](./final-database-state.json) | 正式空库与公开生产 pilot 的 readonly 计数/revision |
| [g1-readonly-final.log](./g1-readonly-final.log) | 当前 readonly G1 10/10 |
| [gold-validation.json](./gold-validation.json) / [gold-formal-rejected.json](./gold-formal-rejected.json) | annotation_valid 与 pilot 正式入口拒绝 |
| [protocol-draft-rejected.json](./protocol-draft-rejected.json) | 四项采纳阻断，不能拿草案启动验收 |
| [gold-final-tests.log](./gold-final-tests.log) | 38 个定向契约测试 |
| [real-roa-source-proof.json](./real-roa-source-proof.json) | 原始 PDF 三个输入、行标签/表头与已批准 P2 身份独立重放一致 |
| [pytest-attempt-2.log](./pytest-attempt-2.log) | 2036 passed / 105 deselected；默认不跑 integration |
| [ruff-check-attempt-2.log](./ruff-check-attempt-2.log) / [ruff-format-attempt-2.log](./ruff-format-attempt-2.log) | 全项目 lint/format 通过 |
| [mypy-final.log](./mypy-final.log) | 219 文件类型检查通过，旧失败另存 attempt 日志 |
| [owner-package.json](./owner-package.json) / [owner-shell-syntax.json](./owner-shell-syntax.json) | 私有源码/依赖包 hash 与 Bash 语法核验；部署执行=false |
| [offline-schema-attempt.json](./offline-schema-attempt.json) | 无连接 SQL 导出失败，后改在线迁移，不改历史 migration |
| [delivery-verification.json](./delivery-verification.json) | 原稿/受保护文件/HEAD、生成 schema、包/链接/凭证忽略核验 |

`run-quality.py`、`verify-runtime.py`、`sync-live-docs.py`、`verify-delivery.py` 保存本轮
执行命令及检查逻辑。文档同步脚本是本轮一次性转换记录，不作为重跑入口；
协议重建应使用项目 `scripts/p3_prepare_protocol.py --pilot-result ...`。
首次失败日志不删除、不覆盖；历史 review 的 evidence 不改。
