$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$expectedSid = 'S-1-5-21-209110835-2573414607-402027490-1011'
if ($identity.User.Value -ne $expectedSid) { throw 'ActualEngineeringTokenRequired' }
$root = 'D:\fintrace-engineering\p5-r10-admission-20261025\execution'
$private = Join-Path $root 'backend\var\p5-r10-admission-20261025'
$artifacts = Join-Path $root 'docs\review\2026-10-25-p5-r10-admission-evidence\artifacts'
$capability = '*S-1-15-3-1024-1238444810-1356253261-2257478630-1143196962-1563090664-2414759320-1282101916-4218287853:(OI)(CI)(M)'
foreach ($directory in @($root, $private, $artifacts)) {
    $owner = (Get-Acl -LiteralPath $directory).GetOwner([Security.Principal.SecurityIdentifier]).Value
    if ($owner -ne $expectedSid) { throw 'UnexpectedDirectoryOwner' }
    & 'C:\Windows\System32\icacls.exe' $directory '/grant:r' $capability | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'DirectoryDaclGrantFailed' }
}
$receipt = @{ sid = $identity.User.Value; actor = $identity.Name; root = $root; restricted_directory_created = $true; capability_write_enabled = $true }
[IO.File]::WriteAllText((Join-Path $private 'bootstrap-receipt.json'), ($receipt | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
Write-Output 'Batch DACL ready; waiting for verified package.'
$ready = Join-Path $private 'package-ready.json'
$deadline = [DateTime]::UtcNow.AddMinutes(15)
while (-not (Test-Path -LiteralPath $ready)) {
    if ([DateTime]::UtcNow -gt $deadline) { throw 'PackageWaitExpired' }
    Start-Sleep -Seconds 2
}
$marker = Get-Content -LiteralPath $ready -Raw | ConvertFrom-Json
$launcher = Join-Path $root 'docs\review\2026-10-25-p5-r10-admission-evidence\launch-engineering.ps1'
if ((Get-FileHash -LiteralPath $launcher -Algorithm SHA256).Hash.ToLowerInvariant() -ne $marker.launcher_sha256) { throw 'LauncherHashMismatch' }
& $launcher
