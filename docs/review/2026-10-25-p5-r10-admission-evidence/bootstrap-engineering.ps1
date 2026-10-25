$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$expectedSid = 'S-1-5-21-209110835-2573414607-402027490-1011'
if ($identity.User.Value -ne $expectedSid) { throw 'ActualEngineeringTokenRequired' }
$root = 'D:\fintrace-engineering\p5-r10-admission-20261025\execution'
$private = Join-Path $root 'backend\var\p5-r10-admission-20261025'
$artifacts = Join-Path $root 'docs\review\2026-10-25-p5-r10-admission-evidence\artifacts'
if (Test-Path -LiteralPath $root) {
    $owner = (Get-Acl -LiteralPath $root).GetOwner([Security.Principal.SecurityIdentifier]).Value
    if ($owner -ne $expectedSid) { throw 'ExistingExecutionRootHasDifferentOwner' }
}
foreach ($directory in @($root, $private, $artifacts)) {
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
}
foreach ($directory in @($root, $private, $artifacts)) {
    $acl = Get-Acl -LiteralPath $directory
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($rule in @($acl.Access)) { $acl.RemoveAccessRuleSpecific($rule) }
    $engineeringRights = if ($directory -eq $root) { 'ReadAndExecute' } else { 'Modify' }
    $entries = @(
        @($expectedSid, $engineeringRights),
        @('S-1-5-21-209110835-2573414607-402027490-1003', 'FullControl'),
        @('S-1-5-18', 'FullControl'),
        @('S-1-5-32-544', 'FullControl'),
        @('S-1-15-3-1024-1238444810-1356253261-2257478630-1143196962-1563090664-2414759320-1282101916-4218287853', 'ReadAndExecute')
    )
    foreach ($entry in $entries) {
        $sid = New-Object Security.Principal.SecurityIdentifier($entry[0])
        $rule = New-Object Security.AccessControl.FileSystemAccessRule($sid, $entry[1], 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        $acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $directory -AclObject $acl
}
$receipt = @{ sid = $identity.User.Value; actor = $identity.Name; root = $root; restricted_directory_created = $true }
# Root is read-only for normal execution; write the handshake through the owned directory ACL.
$handshake = Join-Path $private 'bootstrap-receipt.json'
[IO.File]::WriteAllText($handshake, ($receipt | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
Write-Output 'Secure execution directories ready; waiting for the verified package.'
$ready = Join-Path $private 'package-ready.json'
$deadline = [DateTime]::UtcNow.AddMinutes(15)
while (-not (Test-Path -LiteralPath $ready)) {
    if ([DateTime]::UtcNow -gt $deadline) { throw 'PackageWaitExpired; terminal remains available' }
    Start-Sleep -Seconds 2
}
$marker = Get-Content -LiteralPath $ready -Raw | ConvertFrom-Json
$launcher = Join-Path $root 'docs\review\2026-10-25-p5-r10-admission-evidence\launch-engineering.ps1'
if ((Get-FileHash -LiteralPath $launcher -Algorithm SHA256).Hash.ToLowerInvariant() -ne $marker.launcher_sha256) { throw 'LauncherHashMismatch' }
& $launcher
