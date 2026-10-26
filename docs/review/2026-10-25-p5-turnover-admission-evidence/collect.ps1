param([switch]$CaptureStarted)
$ErrorActionPreference = 'Stop'
$repo = 'C:\Users\wyh30\.zcode\workspace\default\fintrace'
$root = 'D:\fintrace-engineering\p5-turnover-admission-20261025\execution'
$relativeEvidence = 'docs\review\2026-10-25-p5-turnover-admission-evidence'
$evidence = Join-Path $repo $relativeEvidence
$private = Join-Path $root 'backend\var\p5-turnover-admission-20261025'
$expectedSid = 'S-1-5-21-209110835-2573414607-402027490-1011'
function Copy-Frozen([string]$source, [string]$destination) {
    if (Test-Path -LiteralPath $destination) {
        if ((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $destination).Hash) { throw 'ExistingEvidenceDiffers' }
    } else {
        New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
        Copy-Item -LiteralPath $source -Destination $destination
    }
}
if ($CaptureStarted) {
    $deadline = [DateTime]::UtcNow.AddSeconds(10)
    do {
        $processes = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*p5-turnover-admission-20261025*' })
        if ($processes.Count -gt 0) { break }
        Start-Sleep -Milliseconds 500
    } while ([DateTime]::UtcNow -lt $deadline)
    if ($processes.Count -eq 0) { throw 'NoRunningEngineeringProcess' }
    $observed = @($processes | ForEach-Object {
        $owner = Invoke-CimMethod -InputObject $_ -MethodName GetOwnerSid
        if ($owner.ReturnValue -ne 0 -or $owner.Sid -ne $expectedSid) { throw 'ActualProcessOwnerMismatch' }
        @{ pid=$_.ProcessId; parent_pid=$_.ParentProcessId; executable=$_.ExecutablePath; started_utc=$_.CreationDate.ToUniversalTime().ToString('o'); sid=$owner.Sid }
    })
    $target = Join-Path $evidence 'engineering-start.json'
    if (Test-Path -LiteralPath $target) { throw 'StartObservationAlreadyCaptured' }
    [IO.File]::WriteAllText($target, ($observed | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
    Write-Output ('Actual engineering processes verified: ' + $processes.Count)
    return
}
$state = Get-Content -LiteralPath (Join-Path $private 'execution.json') -Raw | ConvertFrom-Json
if ($state.status -ne 'Completed' -or $state.exit_code -ne 0 -or $state.sid -ne $expectedSid) { throw 'ActualExecutionNotCompleted' }
Copy-Frozen (Join-Path $private 'execution.json') (Join-Path $evidence 'execution-receipt.json')
Copy-Frozen (Join-Path $private 'bootstrap-receipt.json') (Join-Path $evidence 'engineering-bootstrap.json')
Copy-Frozen (Join-Path $private 'package-ready.json') (Join-Path $evidence 'deployment-receipt.json')
$artifactRoot = Join-Path (Join-Path $root $relativeEvidence) 'artifacts'
$files = @(Get-ChildItem -LiteralPath $artifactRoot -Filter '*.json' -File -Recurse)
foreach ($file in $files) {
    $relative = $file.FullName.Substring($artifactRoot.Length + 1)
    Copy-Frozen $file.FullName (Join-Path $evidence ('artifacts\' + $relative))
}
Write-Output ('Actual engineering artifacts collected: ' + $files.Count)
