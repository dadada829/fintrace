$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$taskRoot = 'D:/fintrace-engineering/p5-r09-chevron-admission-20261025/execution'
$taskBase = Join-Path $taskRoot 'docs/review/2026-10-26-p5-r12-cvx-binding-evidence'
$taskSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
if ($taskSid -ne 'S-1-5-21-209110835-2573414607-402027490-1011') { throw 'EngineeringIdentityMismatch' }
$taskManifest = Get-Content -LiteralPath (Join-Path $taskBase 'probe-manifest.json') -Raw | ConvertFrom-Json
foreach ($taskEntry in $taskManifest.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath (Join-Path $taskBase $taskEntry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $taskEntry.Value) { throw 'ProbePackageMismatch' }
}
& 'D:/fintrace-engineering/backend/.venv/Scripts/python.exe' -B (Join-Path $taskBase 'read_source.py') --output (Join-Path $taskBase 'engineering-readback.json') *> (Join-Path $taskBase 'engineering-readback.log')
$taskExit = $LASTEXITCODE
@{exit_code=$taskExit; sid=$taskSid; completed_utc=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskBase 'engineering-status.json') -Encoding utf8
if ($taskExit -ne 0) { throw 'ReadOnlySourceCheckFailedSeePrivateLog' }
Write-Output 'Chevron R12 read-only source verification completed.'
