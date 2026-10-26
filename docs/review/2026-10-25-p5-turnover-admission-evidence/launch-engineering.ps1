$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if ($identity.User.Value -ne 'S-1-5-21-209110835-2573414607-402027490-1011') { throw 'EngineeringTokenRequired' }
$root = 'D:\fintrace-engineering\p5-turnover-admission-20261025\execution'
$private = Join-Path $root 'backend\var\p5-turnover-admission-20261025'
$runner = Join-Path $root 'docs\review\2026-10-25-p5-turnover-admission-evidence\run.py'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TEMP = Join-Path $private 'tmp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
Set-Location -LiteralPath $root
$attempt = [guid]::NewGuid().ToString('N')
$stdout = Join-Path $private ('execution-' + $attempt + '.stdout.log')
$stderr = Join-Path $private ('execution-' + $attempt + '.stderr.log')
$python = 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe'
$process = Start-Process -FilePath $python -ArgumentList @('-B', $runner, '--run') -WorkingDirectory $root -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$state = if ($process.ExitCode -eq 0) { 'Completed' } else { 'Failed' }
$receipt = @{ status=$state; exit_code=$process.ExitCode; actor=$identity.Name; sid=$identity.User.Value; attempt=$attempt; stdout=$stdout; stderr=$stderr }
[IO.File]::WriteAllText((Join-Path $private 'execution.json'), ($receipt | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
Write-Output ('Turnover ten-source ingestion: ' + $state)
if ($process.ExitCode -ne 0) { throw 'ExecutionFailed; preserve receipts and inspect before any retry' }
