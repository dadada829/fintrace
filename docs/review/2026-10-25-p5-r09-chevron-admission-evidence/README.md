# R09 Chevron 真实工程输入准入证据

[最终实施记录](../../implementation/2026-10-25-p5-r09-chevron-admission.md)。固定已曝光的 Chevron FY2025 原件及 `aece19d` 产品代码，1 个原生作业成功、2 条主表事实、1 份快照，独立比例和负责人只读回查通过。19 项预检及最终 15 项快照检查通过；新增 Gold、来源家族和模型发送为 0，阈值未选。

- `source-spec.json`：既有 N2 原件、保护主体排除结果及两项完整原生候选；逐字段承接前继 `final/N2.json`，不补字段或换原件。
- `environment-plan.json` / `runtime-manifest.json`：新库、受限角色、实际工程 SID、独立目录、依赖及文件摘要。共 256 个运行传输文件，清单登记其中 255 个并独立校验自身。凭证仅在 private，不进入 Git。
- `source.py` / `prepare.py` / `run.py`：从已验 R10 三案工程执行器派生单案准确时点流程；只接受 CVX/93410、主表 156、商誉与合并权益。维护准备与真实工程写入分开，显式受限 reader 导出与回查。
- `dispatch.ps1` / `bootstrap-engineering.ps1` / `deploy.ps1` / `launch-engineering.ps1`：固定工程 PID、SID 及创建时间，既有守卫检查空闲提示符后提交；工程建立目录，负责人校验 DACL、摘要及受限凭证后启动。失败保留原作业及检查点，不盲重试、不换旧库。
- `engineering-start.json` / `engineering-bootstrap.json` / `deployment-receipt.json` / `execution-receipt.json`：实际 Windows 进程归属、工程目录创建、验包和成功退出。`database-ready.json` 是开始前的空库历史验收。
- `artifacts/` / `owner-readback.json`：真实候选裁决、两项源格、快照、环境指纹和负责人只读回查；`replay.py` 用 Decimal28/Fraction 独立复算，不判断阈值或补标签。
- `test_preflight.py` / `preflight-tests.xml`：19 项原件、候选、身份、旧库、网络和 ORM 检查；`test_snapshots.py` / `snapshot-tests.xml`：15 项真实快照来源、时点、比例、篡改及批次检查，均通过。
- `record_result.py` / `summary.json`：由实际收据、只读回查及最终 JUnit 生成精确结果，绑定逐项证据摘要。
- `prepare_b1.py` / `b1-readiness.json`：新版方案 B1.0 的只读准备；三份既有公开页摘要核验、代码插入点及兼容清单。所审阅记录没有明确解冻凭据，B1 代码／语料未修改，未执行 B1 验收测试。

工程根：`D:/fintrace-engineering/p5-r09-chevron-admission-20261025/execution`；负责人准备材料：`backend/var/p5-r09-chevron-admission-20261025`。原件复用 `backend/var/p5-r09-research-20261024/cvx.htm`，旧 R09/R10 库和封存保持原样。

```powershell
# 在仓库根，用已登记 private reader 只读复查；禁止回落到其他数据库
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r09-chevron-admission-evidence/run.py --check-db
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r09-chevron-admission-evidence/replay.py --check
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B -m pytest docs/review/2026-10-25-p5-r09-chevron-admission-evidence/test_snapshots.py -q --override-ini addopts=''
```

已完成，不再次调用 `--run`、`prepare.py` 或启动脚本。工程文件和原件按清单绑定；产品代码变化后，旧批次应使用保留的工程执行目录复查，不能覆盖旧清单来保持通过。B1 窗口变化时建立新的准备记录，不覆盖本次快照。
