$ErrorActionPreference = 'Stop'
$executionRoot = 'D:\fintrace-engineering\p5-r10-admission-20261025\execution'
$python = 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe'
$runner = Join-Path $executionRoot 'docs\review\2026-10-25-p5-r10-admission-evidence\run.py'
$private = Join-Path $executionRoot 'backend\var\p5-r10-admission-20261025'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TEMP = Join-Path $private 'tmp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
Set-Location -LiteralPath $executionRoot
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if ($identity.User.Value -ne 'S-1-5-21-209110835-2573414607-402027490-1011') { throw 'EngineeringTokenRequired' }
for ($iteration = 0; $iteration -lt 3; $iteration++) {
    $attempt = [guid]::NewGuid().ToString('N')
    $stdout = Join-Path $private ('execution-' + $attempt + '.stdout.log')
    $stderr = Join-Path $private ('execution-' + $attempt + '.stderr.log')
    Write-Output 'Starting isolated Rubrik ingestion; no model calls.'
    $process = Start-Process -FilePath $python -ArgumentList @('-B', $runner, '--run') -WorkingDirectory $executionRoot -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    $state = if ($process.ExitCode -eq 0) { 'Completed' } else { 'Failed' }
    $receipt = @{ status=$state; exit_code=$process.ExitCode; actor=$identity.Name; sid=$identity.User.Value; attempt=$attempt; stdout=$stdout; stderr=$stderr }
    [IO.File]::WriteAllText((Join-Path $private 'execution.json'), ($receipt | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
    Write-Output ('Rubrik ingestion: ' + $state)
    if ($process.ExitCode -eq 0) { break }
    if ($iteration -eq 2) { throw 'BoundedAttemptsExhausted' }
    Write-Output 'Waiting for a separately verified repair package; no automatic retry.'
    $retry = Join-Path $private ('retry-ready-' + $attempt + '.json')
    $deadline = [DateTime]::UtcNow.AddMinutes(15)
    while (-not (Test-Path -LiteralPath $retry)) {
        if ([DateTime]::UtcNow -gt $deadline) { throw 'RepairWaitExpired' }
        Start-Sleep -Seconds 2
    }
    $approved = Get-Content -LiteralPath $retry -Raw | ConvertFrom-Json
    $manifest = Join-Path $executionRoot 'docs\review\2026-10-25-p5-r10-admission-evidence\runtime-manifest.json'
    if ((Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash.ToLowerInvariant() -ne $approved.runtime_manifest_sha256) { throw 'RepairManifestMismatch' }
}
