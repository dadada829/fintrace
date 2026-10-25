# R10 三案实际输入后继证据

本批承接产品版本 `e4439f3`，固定 SentinelOne、Okta、CrowdStrike 三份已曝光完整年报。Rubrik 使用既有独立批次，不重复摄取。事实输入齐全不代表业务可比性或同业画像已获批准，ADR-0063 仍为提议。

当前状态：[三案真实输入验收完成](../../implementation/2026-10-25-p5-r10-peer-input-admission.md)。真实工程身份下 3 个原生作业成功、621 表、9 条主表事实、3 份独立快照；负责人只读回查及算式通过，新增 34 项检查通过，复用 35 项准备预检。`preparation-summary.json` 和 `database-ready.json` 保留准备时的历史空库状态，最终结果见 `summary.json`。

- `source-spec.json`：三份原件的路径、字节、摘要、页码和当前年度原生主表候选；候选数为 4/3/3，其中 SentinelOne 有 1 个同值重复，预期独立事实为 3/3/3。
- `environment-plan.json`：本批专用库、writer/reader、工程 SID、独立目录和解释器绑定。凭证仅在 private 文件，维护连接不进入传输包。
- `prepare.py`：负责人准备唯一新库、迁移、受限角色及传输包；不是摄取入口。`database-ready.json` 是独立只读连接得到的空库验收，不代表真实摄取完成。
- `runtime-manifest.json`：258 个代码、配置及原件文件的摘要和实际工程解释器依赖。对产品解析代码的验证复用前继全文证据；实际摄取仍会重新原生解析并逐字段比较候选。
- `bootstrap-engineering.ps1`：必须由已登录的真实工程账户执行，建立本批目录和受限 DACL，等待验包完成；不改其他工程目录或机器策略。
- `deploy.ps1`：负责人验证工程创建收据、目录所有者和权限白名单后，用 Windows 原生复制部署，逐文件校验摘要及两份受限凭证，再释放启动标记。
- `launch-engineering.ps1` / `run.py`：真实工程 SID 和独立路径双重约束，原生持久摄取、P2 Committer、独立 reader 快照及回查；关闭 OCR、嵌入和模型客户端，业务网络仅允许登记数据库。失败保留作业检查点，不自动重试或换库。
- `check_ready.py`：只读核验本批空库及角色；摄取开始后不再重复空库检查。
- `replay.py`：真实快照产生后核对金额、币种、倍率、完整期间、来源和毛利算式，用 Decimal28 与 Fraction 独立复算。没有真实快照时不能运行成验收结果。
- `test_preflight.py`：35 项已执行预检，覆盖前继真实原生候选、字段/原件篡改拒绝、身份/旧库/网络限制、Windows 事件循环初始化顺序及真实 ORM `value_num` 列；不是三案实际摄取验收。
- `collect.ps1` / `engineering-start.json`：记录真实工程进程归属，完成后只收集同批成功执行收据及 12 个冻结运行文件；`engineering-bootstrap.json`、`deployment-receipt.json`、`execution-receipt.json` 保留实际身份、验包与退出状态。
- `test_snapshots.py` / `snapshot-tests.xml`：真实三案快照的 34 项独立算式、重新计算摘要后的来源篡改拒绝、重复指标及批次身份检查，全部通过。
- `artifacts/` / `owner-readback.json` / `summary.json`：实际写入、快照、环境指纹、3 条独立算式及负责人只读回查；最终分母和证据摘要由 `record_result.py` 生成。
- `observe.py`：用本批独立 reader 只读观察作业状态和行数，不写库。

负责人私有准备材料：`backend/var/p5-r10-peer-admission-20261025`。工程目录：`D:/fintrace-engineering/p5-r10-peer-admission-20261025/execution`。保留原件、私有日志和失败材料，不清理旧批次。

已完成。本机只读复查入口：

```powershell
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r10-peer-admission-evidence/run.py --check-db
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B docs/review/2026-10-25-p5-r10-peer-admission-evidence/replay.py --check
```

不重复启动本批摄取或准备流程，不覆盖已有事实或快照。需要后继时另行绑定新批次；失败须先复核原作业、原库和收据，不盲重试。
