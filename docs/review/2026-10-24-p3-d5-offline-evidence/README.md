# D5 离线证据

`readiness.json` 由 `audit.py --build` 从已曝光的校准、候选和失效诊断原件一次生成；
`audit.py --check` 核对原件与当前评分代码摘要、Train/Dev 分母、双臂不足原因、
正常付费发送状态及冻结结果。结果见[实施记录](../../implementation/2026-10-24-p3-d5-offline-readiness.md)。

复跑（仓库根 PowerShell）：

```powershell
$env:PYTHONUTF8='1'
$env:PYTHONPATH="$PWD;$PWD/backend"
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p3-d5-offline-evidence/audit.py --check
```

输出是离线资格盘点，不是新的在线质量或付费模型成绩。
