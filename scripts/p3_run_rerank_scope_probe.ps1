param([string]$OutputDirectory = '')
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
if ($identity.Split('\')[-1] -ne 'fintrace-engineering') { throw 'EngineeringIdentityRequired' }
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$python = Join-Path $repository 'backend\.venv\Scripts\python.exe'
$engineeringProfile = [Environment]::GetFolderPath('UserProfile')
$engineeringKey = Join-Path $engineeringProfile '.ssh\fintrace_engineer_win'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'EngineeringEnvironmentRequired' }
if (-not (Test-Path -LiteralPath $engineeringKey -PathType Leaf)) { throw 'EngineeringOwnKeyRequired' }
$env:PYTHONUTF8 = '1'
$env:FINTRACE_P3_PUBLIC_RUNTIME = 'public-v4-complete-source-20261011'
$env:FINTRACE_P3_PUBLIC_METADATA_SSH_KEY = $engineeringKey
if (-not $OutputDirectory) {
    $stamp = [DateTimeOffset]::UtcNow.ToOffset([TimeSpan]::FromHours(8)).ToString('yyyyMMdd-HHmmss')
    $OutputDirectory = Join-Path $repository ('backend\var\p3-rerank-scope-probe-' + $stamp)
}
foreach ($target in @($OutputDirectory, ($OutputDirectory + '.stdout.log'), ($OutputDirectory + '.stderr.log'))) {
    if (Test-Path -LiteralPath $target) { throw 'OutputAlreadyExists' }
}
$arguments = @('-u', 'scripts/p3_rerank_scope_probe.py', '--source-run', 'backend/var/p3-public-calibration-measurement-v2', '--manifest', 'backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json', '--binding', 'backend/var/p3-public-rebuild-v4/binding', '--output', ('"{0}"' -f $OutputDirectory))
Write-Output ('Start Train scope probe: ' + $OutputDirectory)
$worker = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $repository `
    -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput ($OutputDirectory + '.stdout.log') `
    -RedirectStandardError ($OutputDirectory + '.stderr.log')
Write-Output ('Exit=' + $worker.ExitCode + '; output=' + $OutputDirectory)
$global:LASTEXITCODE = $worker.ExitCode
