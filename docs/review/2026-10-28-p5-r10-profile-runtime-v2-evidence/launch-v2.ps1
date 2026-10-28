$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if ($identity.User.Value -ne 'S-1-5-21-209110835-2573414607-402027490-1011') { throw 'EngineeringTokenRequired' }
$root = 'D:\fintrace-engineering\p5-r10-profile-runtime-20261028\execution'
$private = Join-Path $root 'backend\var\p5-r10-profile-runtime-20261028'
$runner = Join-Path $root 'docs\review\2026-10-28-p5-r10-profile-runtime-v2-evidence\runtime_v2.py'
$receipt = Join-Path $private 'execution-v2.json'
if (Test-Path -LiteralPath $receipt) { throw 'V2ExecutionAlreadyRecordedInspectBeforeRetry' }
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TEMP = Join-Path $private 'tmp'
$env:TMP = $env:TEMP
Set-Location -LiteralPath $root
$attempt = [guid]::NewGuid().ToString('N')
$stdout = Join-Path $private ('v2-' + $attempt + '.stdout.log')
$stderr = Join-Path $private ('v2-' + $attempt + '.stderr.log')
$python = 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe'
$process = Start-Process -FilePath $python -ArgumentList @('-B', $runner) -WorkingDirectory $root -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$state = if ($process.ExitCode -eq 0) { 'Completed' } else { 'Failed' }
@{status=$state;exit_code=$process.ExitCode;actor=$identity.Name;sid=$identity.User.Value;attempt=$attempt;stdout=$stdout;stderr=$stderr} | ConvertTo-Json | Set-Content -LiteralPath $receipt -Encoding UTF8
Write-Output ('Profile source registration v2: ' + $state)
if ($process.ExitCode -ne 0) { throw 'ExecutionFailedPreserveCheckpointsAndReceipts' }
