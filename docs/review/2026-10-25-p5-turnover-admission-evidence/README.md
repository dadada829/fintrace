# 五项周转的真实工程输入准入

本批自 2026-10-25 准备，2026-10-26 实际验收完成：十份原件成功摄取、19 条事实、三份快照、五组算式，负责人独立只读回查逐字一致。32 项预检及 19 项快照检查通过，Gold 保持 74，新增标签／来源家族／模型发送为 0。完整结果见[实施记录](../../implementation/2026-10-26-p5-turnover-admission.md)及 `summary.json`；本批已完成，不再次调用摄取、准备或启动入口。

- `native.py` / `native-preflight.json`：十原件、948 表初始只有 24/26 次源格资格；`capture_after.py` / `oracle-after.json`：局部复数 Revenues 修复后 26/26，1087 候选没有新增或删除，仅两张 Oracle 收入主表各 33 个来源等级恢复。
- `source.py` / `source-spec.json` / `prepare.py`：固定完整原生候选、原件、实际工程 SID、独立目录、限定 writer/reader 和运行清单。原件按固定顺序提交，同值 Oracle 余额保留较早来源；20 候选产生 19 条身份事实及一次同值重复。
- `run.py`：十个原生任务关闭 embedding/OCR；事实通过唯一 Committer，在同一事务形成三主体，reader 由原 `read_snapshot` 导出。失败保留原作业检查点，不自动重试。
- `replay.py`：核验每条实际快照事实及源格，按原案例角色重放三时点平均余额／年度分母／实际天数；相邻年度共用相同 fact_id。独立 Fraction 与 Decimal28 顺序舍入差额保留，不当作阈值。
- `dispatch.ps1` / `bootstrap-engineering.ps1` / `deploy.ps1` / `launch-engineering.ps1` / `collect.ps1`：固定当前工程会话 PID/SID/创建时间，守卫检查空闲提示符；工程账户创建目录，负责人验包后释放，独立采集真实进程与退出收据。
- `test_preflight.py` / `test_snapshots.py` / `record_result.py`：真实候选、ORM 源格→文档关联、期间、来源篡改、共享事实身份及实际回查验收；JUnit 和最终结果另存。`write_report.py` 仅从已验汇总生成实施记录。
- `recovery-receipt.json`：重启中断后从钩子补丁及隔离目录恢复全部 13 个并行文件的实际校验收据。旧中断门禁不能作为成功结果。

原件与凭证仅在 private；维护凭证不进入工程包。原来源意见原样复制为 `review-cases.json`、`review-notices.json`、`review-response.json`，`input-identity-map.json` 只映射后继事实与快照，不迁移旧签收。Gold 保持前批 74；T2/T4 的下降提醒仍不投射为单侧正例或负例。

完成后的只读复查（仓库根，使用本批 private reader）：

```powershell
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-turnover-admission-evidence/run.py --check-db
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-turnover-admission-evidence/replay.py --check
```

工程目录为 `D:/fintrace-engineering/p5-turnover-admission-20261025/execution`，私有准备目录为 `backend/var/p5-turnover-admission-20261025`。批次完成后不得再次调用 `--run`、准备或启动入口。产品变化后在保留的工程执行目录复查，不能覆盖旧清单以保持通过。B1、语料、同业政策、阈值、原 M4 来源缺口和正式阶段边界保持。
