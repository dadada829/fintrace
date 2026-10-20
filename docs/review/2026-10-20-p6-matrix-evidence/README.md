# P6 矩阵与进程终止原始证据

日期：2026-10-20。[最终记录](../../implementation/2026-10-20-p6-matrix-crash.md)只汇总有效数字；本目录保存真实日志、JUnit、逐案记录及历史失败。

最终选用 `matrix-final-v1.xml`（40 项）、`crash-guarded-a.xml` 与 `crash-guarded-b.xml`（各 15 项）、`probe-guard-final-v2.xml`（6 项）。`results.json` 与 `cases/` 对应这 76 个唯一用例；`before-probe-guard/` 和试跑不计入最终分母。三十次终止采用最终探针重新执行；矩阵不调用探针，其依赖与运行时摘要一致，可以复用。

在仓库的 `backend` 目录使用项目解释器，环境配置指向工程 PostgreSQL。夹具创建并清理随机自有 schema，不对共享源执行迁移。复跑命令如下，输出目录请使用新名字，避免覆盖历史证据：

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = (Get-Item ..).FullName
$env:P6_ACCEPTANCE_EVIDENCE_DIR = Join-Path (Get-Location).Path 'var/p6-rerun/cases'
.venv/Scripts/python.exe -m pytest tests/test_p6_call_matrix_integration.py -m integration --tb=short --junitxml=var/p6-rerun/matrix.xml
.venv/Scripts/python.exe -m pytest tests/test_p6_process_crash_integration.py -m integration --tb=short --junitxml=var/p6-rerun/crash.xml
.venv/Scripts/python.exe -m pytest tests/test_p6_workflow_probe.py --tb=short --junitxml=var/p6-rerun/guard.xml
```

本轮最终进程测试分为两个互斥并行组：`-k 'trial-01 or trial-02 or trial-03 or trial-04 or trial-05'` 和 `-k 'trial-06 or trial-07 or trial-08 or trial-09 or trial-10'`，其余参数同上；两个实际结果分别保存在 guarded-a/b。

`checks-final.json` 给出 Ruff/format/mypy 的实际命令及退出码，`candidate.json` 绑定最终改动文件与运行时/依赖摘要。早期 API 预算配置失败、public 回落复现、移除 public 后的加密函数依赖失败均原样保存；中间标记为 final 的旧文件不代表本轮最终选用，最终范围以 `results.json` 列出的四份 JUnit 为准。

`SHA256SUMS.json` 核对归档文件的原始字节；秘密、权限隔离、无回执/迟发 owner、完整决策竞态和性能门不由本专项代为关闭。

实现提交：`0fe27c8`。`code-commit-hook.log` 记录全部适用钩子通过；`unit-hook.xml` 记录仓库单元 4,626 项通过、失败/错误/跳过均零，包含六项边界检查，不重复相加。单元钩子只通过 `PYTEST_ADDOPTS=--junitxml=...` 增加报告输出，未改变选择范围；进程缓存与临时目录沿用前轮的可写工程目录，钩子配置未改动。
