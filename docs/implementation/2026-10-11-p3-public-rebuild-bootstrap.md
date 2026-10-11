# P3 新版公开语料重建：目标与空库验收

新版独立公开目标已建立并验收。CentOS 同一公开评测实例的新数据库为 `192.168.100.128:15432/fintrace_eval_20261011_v2`，固定 revision `20261011_0200_p3_drop_dup_idx`，独立摄入/只读角色各 1。本阶段尚未运行报告生产、向量化或新版 202 请求；P3 正式验收仍开放。

| 验收项 | 精确结果 |
|---|---|
| 登记目标/角色/revision 回归 | 10 条 |
| 定向 / 当前工作树单元 | 63 passed / 2866 passed；失败、错误、跳过均 0；单元排除 106 integration |
| 实际 SQL 拒绝 | 3/3：只读账号 DELETE、摄入账号 CREATE TABLE、摄入账号 UPDATE 迁移版本 |
| 原公开账号的新库连接权限 | 摄入、只读均 false；2/2 核验 |
| 新库完整业务指纹 | 13 张表均 0 行；`7d28d7b045bf255dc6f623fb28162554f2d65508965fa5ffc66f99a781c9f90b` |
| 原库完整 corpus | 24 份报告，仍为 `ffd76a08d6a1c96920e8c8f40929d6d0fd51f7177dff07c017aac5a59521aaa2` |
| 静态检查 | Ruff、395 文件格式、246 源文件 mypy 通过 |

新角色无 superuser/createdb/createrole/bypassrls；只读角色默认只读事务，摄入角色只获登记的业务表写权限，不能改表或迁移。公开目标由 `FINTRACE_P3_PUBLIC_RUNTIME` 显式选登记版本；未设置时沿用旧版本，未知版本/开发端口/私有目标/错角色/跨版本连接均拒绝。凭证只写 `backend/var/p3-eval-v2` 忽略目录。

用户在了解重建与原件/已确认题目复用、旧库及历史结果保留之后明确回复“可以”；[ADR-0033](../adr/0033-p3-public-corpus-rebuild.md)记录采纳的独立重建选择。仅新空库执行固定迁移，开发库和旧公开业务表未迁移或删除。CentOS 磁盘实测可用 22,740,082,688 字节，原公开库约 1.47 GB；未启动 VM，SSH/私有权限未改动，未读 Holdout。

当前工作区含用户原有摄入及迁移改动。13 个既有路径保持且不收入本阶段提交；实际执行的迁移和本次代码字节已保存于 executed-source.zip，并用 setup.json / summary.json 的文件摘要绑定，不以干净 Git HEAD 冒充实际迁移源码。首次回归的 URL 构造错误已修正，失败 JUnit 与最终质量门分别保存，最终仅采用 63/2866 的通过结果；同源第三方 Starlette 告警 1 条。

下一阶段冻结当前完整生产配方，重新解析 24 份已见公开原件，经真实事实与切片流水线入新库；核验内容及模型配置后复用合法旧公开向量，其余由真实 API 生成。随后新建绑定包、负例前提收据，再运行当前完整候选 160+42。旧 Gold、旧库和原成绩保持。

证据：[最终摘要](./2026-10-11-p3-public-rebuild-bootstrap-evidence/summary.json)、[新库与角色](./2026-10-11-p3-public-rebuild-bootstrap-evidence/setup.json)、[实际拒绝](./2026-10-11-p3-public-rebuild-bootstrap-evidence/permissions.json)、[新空库](./2026-10-11-p3-public-rebuild-bootstrap-evidence/new-empty-corpus.json)、[旧库](./2026-10-11-p3-public-rebuild-bootstrap-evidence/legacy-before.json)、[静态输出](./2026-10-11-p3-public-rebuild-bootstrap-evidence/setup-static.json)、[源码字节](./2026-10-11-p3-public-rebuild-bootstrap-evidence/executed-source.zip)、[原始质量门](./2026-10-11-p3-public-rebuild-bootstrap-evidence/raw-quality.zip)、[文件摘要](./2026-10-11-p3-public-rebuild-bootstrap-evidence/files.sha256.json)。

目标建立命令拒绝接管已存在的新数据库/角色；后续只读快照从项目根运行：

```powershell
$env:FINTRACE_P3_PUBLIC_RUNTIME='public-v2-20261011'
backend/.venv/Scripts/python.exe scripts/p3_public_corpus.py snapshot --output backend/var/p3-v2-snapshot-new
```
