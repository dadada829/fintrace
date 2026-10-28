$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$expectedSid = 'S-1-5-21-209110835-2573414607-402027490-1011'
if ($identity.User.Value -ne $expectedSid) { throw 'ActualEngineeringTokenRequired' }
$root = 'D:\fintrace-engineering\p5-r10-profile-runtime-20261028\execution'
$private = Join-Path $root 'backend\var\p5-r10-profile-runtime-20261028'
$artifacts = Join-Path $root 'docs\review\2026-10-28-p5-r10-profile-runtime-evidence\artifacts'
if (Test-Path -LiteralPath $root) {
    $owner = (Get-Acl -LiteralPath $root).GetOwner([Security.Principal.SecurityIdentifier]).Value
    if ($owner -ne $expectedSid) { throw 'ExistingExecutionRootHasDifferentOwner' }
}
foreach ($directory in @($root, $private, $artifacts)) {
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
}
foreach ($directory in @($root, $private, $artifacts)) {
    $rights = if ($directory -eq $root) { 'RX' } else { 'M' }
    $entries = @(
        ('*' + $expectedSid + ':(OI)(CI)(' + $rights + ')'),
        '*S-1-5-21-209110835-2573414607-402027490-1003:(OI)(CI)(F)',
        '*S-1-5-18:(OI)(CI)(F)',
        '*S-1-5-32-544:(OI)(CI)(F)',
        '*S-1-15-3-1024-1238444810-1356253261-2257478630-1143196962-1563090664-2414759320-1282101916-4218287853:(OI)(CI)(M)'
    )
    & 'C:\Windows\System32\icacls.exe' $directory '/inheritance:r' '/grant:r' $entries | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'BatchDirectoryDaclFailed' }
}
$receipt = @{ pid=$PID; sid=$identity.User.Value; actor=$identity.Name; root=$root; restricted_directory_created=$true }
[IO.File]::WriteAllText((Join-Path $private 'bootstrap-receipt.json'), ($receipt | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
Write-Output 'Batch directories ready. Waiting for the verified package; no model calls.'
$ready = Join-Path $private 'package-ready.json'
$deadline = [DateTime]::UtcNow.AddMinutes(20)
while (-not (Test-Path -LiteralPath $ready)) {
    if ([DateTime]::UtcNow -gt $deadline) { throw 'PackageWaitExpired' }
    Start-Sleep -Seconds 2
}
$marker = Get-Content -LiteralPath $ready -Raw | ConvertFrom-Json
$launcher = Join-Path $root 'docs\review\2026-10-28-p5-r10-profile-runtime-evidence\launch-engineering.ps1'
if ((Get-FileHash -LiteralPath $launcher -Algorithm SHA256).Hash.ToLowerInvariant() -ne $marker.launcher_sha256) { throw 'LauncherHashMismatch' }
& $launcher
