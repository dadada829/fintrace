$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$taskSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
if ($taskSid -ne 'S-1-5-21-209110835-2573414607-402027490-1011') { throw 'EngineeringIdentityRequired' }
$taskRoot = 'D:\fintrace-engineering\p5-r12-runtime-20261026\execution'
$taskBase = Join-Path $taskRoot 'docs\review\2026-10-26-p5-r12-cvx-runtime-evidence'
$taskPrivate = Join-Path $taskRoot 'backend\var\p5-r12-cvx-runtime-20261026'
Set-Location -LiteralPath $taskRoot
foreach ($taskMode in @('execute', 'check')) {
    & 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B (Join-Path $taskBase 'run.py') ('--' + $taskMode) *> (Join-Path $taskPrivate ($taskMode + '.log'))
    if ($LASTEXITCODE -ne 0) {
        @{status='failed'; mode=$taskMode; exit_code=$LASTEXITCODE; sid=$taskSid} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskPrivate 'execution-status.json') -Encoding utf8
        throw 'R12ExecutionFailedInspectPrivateLog'
    }
}
@{status='completed'; sid=$taskSid; completed_utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskPrivate 'execution-status.json') -Encoding utf8
Write-Output 'R12 registration, deterministic execution and independent reader completed.'
