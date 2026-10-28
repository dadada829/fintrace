$ErrorActionPreference = 'Stop'
$sourceRoot = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.Parent.FullName
$relativeBase = 'docs/review/2026-10-28-p5-r10-profile-runtime-evidence'
$privateRelative = 'backend/var/p5-r10-profile-runtime-20261028'
$plan = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'source-plan.json') -Raw | ConvertFrom-Json
$executionRoot = [IO.Path]::GetFullPath($plan.execution_root)
$executionPrivate = Join-Path $executionRoot $privateRelative
$receipt = Get-Content -LiteralPath (Join-Path $executionPrivate 'bootstrap-receipt.json') -Raw | ConvertFrom-Json
if ($receipt.sid -ne $plan.engineering_sid -or [IO.Path]::GetFullPath($receipt.root) -ne $executionRoot) { throw 'BootstrapIdentityMismatch' }
$owner = (Get-Acl -LiteralPath $executionRoot).GetOwner([Security.Principal.SecurityIdentifier]).Value
if ($owner -ne $plan.engineering_sid) { throw 'ExecutionOwnerMismatch' }
$process = Get-CimInstance Win32_Process -Filter ('ProcessId=' + [int]$receipt.pid)
if (!$process) { throw 'EngineeringBootstrapProcessNotRunning' }
$processOwner = Invoke-CimMethod -InputObject $process -MethodName GetOwnerSid
if ($processOwner.Sid -ne $plan.engineering_sid) { throw 'EngineeringProcessIdentityMismatch' }
$manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'package-manifest.json') -Raw | ConvertFrom-Json
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead((Join-Path $sourceRoot ($privateRelative + '/runtime-package.zip')))
try {
    foreach ($entry in $archive.Entries) {
        $expected = $manifest.PSObject.Properties[$entry.FullName].Value
        if (!$expected) { throw 'UnregisteredArchiveEntry' }
        $target = [IO.Path]::GetFullPath((Join-Path $executionRoot $entry.FullName))
        if (!$target.StartsWith($executionRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'ArchivePathOutsideBatch' }
        if (!(Test-Path -LiteralPath $target)) {
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
            $inputStream = $entry.Open()
            try {
                $outputStream = [IO.File]::Open($target, [IO.FileMode]::CreateNew)
                try { $inputStream.CopyTo($outputStream) } finally { $outputStream.Dispose() }
            } finally { $inputStream.Dispose() }
        }
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) { throw 'DeployedFileHashMismatch' }
    }
} finally { $archive.Dispose() }
$resources = Join-Path $sourceRoot ($privateRelative + '/runtime-resources.json')
$targetResources = Join-Path $executionPrivate 'runtime-resources.json'
if (!(Test-Path -LiteralPath $targetResources)) { Copy-Item -LiteralPath $resources -Destination $targetResources }
if ((Get-FileHash -LiteralPath $resources).Hash -ne (Get-FileHash -LiteralPath $targetResources).Hash) { throw 'LimitedResourceHashMismatch' }
$launcher = Join-Path $executionRoot ($relativeBase + '/launch-engineering.ps1')
$marker = @{launcher_sha256=(Get-FileHash -LiteralPath $launcher -Algorithm SHA256).Hash.ToLowerInvariant()}
[IO.File]::WriteAllText((Join-Path $executionPrivate 'package-ready.json'), ($marker | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
Write-Output 'Verified package released to the live engineering process; no maintenance credentials copied.'
