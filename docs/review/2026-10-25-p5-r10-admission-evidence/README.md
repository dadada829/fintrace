# R10 Rubrik 真实输入准入证据

[最终记录](../../implementation/2026-10-25-p5-r10-development-admission.md)。只关闭本批三指标输入准入，不批准同业画像或阈值。

- `source-spec.json`：已排除保护主体的 Rubrik 完整年报、三个主表与三个同值 MD&A 原生候选；承接产品代码 `6197615` 的来源/源码核验。
- `environment-plan.json` / `runtime-manifest.json`：专用库、受限角色、真实工程 SID、独立工程目录、实际依赖与所有运行文件摘要。凭证只在 private `.env`，不进 Git。
- `prepare.py`：负责人创建唯一专用开发库及迁移、受限角色，准备 private 传输包；不向工程目录复制维护连接。使用 Windows 原生复制传输后由工程解释器逐字核对清单。
- `bootstrap-engineering.ps1` / `finalize-directory.ps1`：实际工程令牌建立本批受限目录。重复修正使用仅处理 DACL 的 finalize；不需要审计特权，不变更机器策略或其他工程目录。
- `launch-engineering.ps1` / `run.py`：实际工程 SID 才能写入；原生持久摄取、P2 Committer 及独立只读快照。三个 MD&A 候选故意先传入，最终仍须由 Committer 选择主表；同值重复不计新事实。失败只等待带新清单摘要的人工准备修补信号，不盲重试。
- `artifacts/ingestion.json` / `reader-binding.json` / `snapshot.json` / `readback.json`：真实身份、成功作业、3 条主表事实、源格/行片及负责人只读回查。
- `replay.py` / `artifacts/calculation.json`：毛利算式和 Decimal28/Fraction 独立复算；篡改币种、倍率、权威度、源页/源格即拒绝。
- `test_admission.py` / `summary.json`：20 项定向检查的精确结果；早期失败的代码和零写入/回滚事实分别保存在 `attempt001/`、`attempt002/`。

本机原工程解释器下复查（需要已登记 private reader，不能回落到业务或 P3 库）：

```powershell
D:/fintrace-engineering/backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p5-r10-admission-evidence/run.py --check-db
D:/fintrace-engineering/backend/.venv/Scripts/python.exe -B docs/review/2026-10-25-p5-r10-admission-evidence/replay.py --check
D:/fintrace-engineering/backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-25-p5-r10-admission-evidence/test_admission.py -q --override-ini addopts=''
```

`--run` 只在独立工程目录和真实 Windows 工程令牌下使用；已有目标、事实或收据不允许换库覆盖。工程目录及 private 日志留存于本机 `D:/fintrace-engineering/p5-r10-admission-20261025/execution`，负责人 private 准备材料在 `backend/var/p5-r10-admission-20261025`。旧工程环境和旧报告不改写。
