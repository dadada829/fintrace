$ErrorActionPreference = 'Stop'
$taskSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
if ($taskSid -ne 'S-1-5-21-209110835-2573414607-402027490-1011') { throw 'EngineeringIdentityRequired' }
$taskRoot = 'D:\fintrace-engineering\p5-r12-runtime-20261026\execution'
if (Test-Path -LiteralPath $taskRoot) {
    if ((Get-Acl -LiteralPath $taskRoot).GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $taskSid) { throw 'ExistingRootOwnerMismatch' }
}
$taskPrivate = Join-Path $taskRoot 'backend\var\p5-r12-cvx-runtime-20261026'
$taskArtifacts = Join-Path $taskRoot 'docs\review\2026-10-26-p5-r12-cvx-runtime-evidence\artifacts'
if (Test-Path -LiteralPath $taskRoot) {
    & 'C:\Windows\System32\icacls.exe' $taskRoot '/grant' ('*' + $taskSid + ':(OI)(CI)(M)') | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'OwnedRootInitializationAclFailed' }
}
foreach ($taskDirectory in @($taskRoot, $taskPrivate, $taskArtifacts)) {
    New-Item -ItemType Directory -Path $taskDirectory -Force | Out-Null
}
foreach ($taskDirectory in @($taskRoot, $taskPrivate, $taskArtifacts)) {
    $taskRights = if ($taskDirectory -eq $taskRoot) { 'RX' } else { 'M' }
    $taskEntries = @(
        ('*' + $taskSid + ':(OI)(CI)(' + $taskRights + ')'),
        '*S-1-5-21-209110835-2573414607-402027490-1003:(OI)(CI)(F)',
        '*S-1-5-18:(OI)(CI)(F)', '*S-1-5-32-544:(OI)(CI)(F)'
    )
    & 'C:\Windows\System32\icacls.exe' $taskDirectory '/inheritance:r' '/grant:r' $taskEntries | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'DirectoryAclFailed' }
}
@{sid=$taskSid; root=$taskRoot; ready=$true} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskPrivate 'bootstrap-ready.json') -Encoding utf8
Write-Output 'R12 isolated engineering directories ready.'
