$ErrorActionPreference = 'Stop'
$repo = 'C:\Users\wyh30\.zcode\workspace\default\fintrace'
$root = 'D:\fintrace-engineering\p5-r09-chevron-admission-20261025\execution'
$relativePrivate = 'backend\var\p5-r09-chevron-admission-20261025'
$private = Join-Path $root $relativePrivate
$transfer = Join-Path (Join-Path $repo $relativePrivate) 'transfer'
$relativeEvidence = 'docs\review\2026-10-25-p5-r09-chevron-admission-evidence'
$expectedSid = 'S-1-5-21-209110835-2573414607-402027490-1011'
$allowed = @($expectedSid, 'S-1-5-21-209110835-2573414607-402027490-1003', 'S-1-5-18', 'S-1-5-32-544', 'S-1-15-3-1024-1238444810-1356253261-2257478630-1143196962-1563090664-2414759320-1282101916-4218287853')
$receipt = Get-Content -LiteralPath (Join-Path $private 'bootstrap-receipt.json') -Raw | ConvertFrom-Json
if ($receipt.sid -ne $expectedSid -or $receipt.root -ne $root -or -not $receipt.restricted_directory_created) { throw 'BootstrapReceiptMismatch' }
foreach ($directory in @($root, $private, (Join-Path $root ($relativeEvidence + '\artifacts')))) {
    $acl = Get-Acl -LiteralPath $directory
    if ($acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $expectedSid -or -not $acl.AreAccessRulesProtected) { throw 'DirectoryOwnerOrInheritanceMismatch' }
    foreach ($entry in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
        if ($entry.IdentityReference.Value -notin $allowed -or $entry.AccessControlType -ne 'Allow') { throw 'UnexpectedDirectoryAccessRule' }
    }
}
if (Test-Path -LiteralPath (Join-Path $private 'package-ready.json')) { throw 'PackageAlreadyReleased; inspect existing state' }
foreach ($item in Get-ChildItem -LiteralPath $transfer -Force) {
    Copy-Item -LiteralPath $item.FullName -Destination $root -Recurse -Force
}
$manifestPath = Join-Path $root ($relativeEvidence + '\runtime-manifest.json')
$localManifest = Join-Path $repo ($relativeEvidence + '\runtime-manifest.json')
if ((Get-FileHash -LiteralPath $manifestPath).Hash -ne (Get-FileHash -LiteralPath $localManifest).Hash) { throw 'ManifestMismatch' }
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
foreach ($property in $manifest.files.PSObject.Properties) {
    $target = [IO.Path]::GetFullPath((Join-Path $root $property.Name))
    if (-not $target.StartsWith($root + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'RuntimePathOutsideBatch' }
    if ((Get-FileHash -LiteralPath $target).Hash.ToLowerInvariant() -ne $property.Value) { throw 'RuntimeHashMismatch' }
}
foreach ($name in @('writer.env', 'reader.env')) {
    if ((Get-FileHash -LiteralPath (Join-Path $private $name)).Hash -ne (Get-FileHash -LiteralPath (Join-Path (Join-Path $repo $relativePrivate) $name)).Hash) { throw 'LimitedCredentialTransferMismatch' }
}
$env:PYTHONUTF8 = '1'
& 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' -B (Join-Path $root ($relativeEvidence + '\run.py')) --preflight
if ($LASTEXITCODE -ne 0) { throw 'DeployedRuntimePreflightFailed' }
$launcher = Join-Path $root ($relativeEvidence + '\launch-engineering.ps1')
$marker = @{ launcher_sha256=(Get-FileHash -LiteralPath $launcher).Hash.ToLowerInvariant(); runtime_manifest_sha256=(Get-FileHash -LiteralPath $manifestPath).Hash.ToLowerInvariant(); files_verified=@($manifest.files.PSObject.Properties).Count; limited_credentials_verified=$true }
$payload = ($marker | ConvertTo-Json)
$markerPath = Join-Path $private 'package-ready.json'
$stream = [IO.File]::Open($markerPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
try { $bytes = (New-Object Text.UTF8Encoding($false)).GetBytes($payload); $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
Write-Output 'Verified package released to the waiting engineering process.'
