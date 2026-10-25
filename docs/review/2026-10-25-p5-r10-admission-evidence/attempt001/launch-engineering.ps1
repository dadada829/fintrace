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
$attempt = [guid]::NewGuid().ToString('N')
$stdout = Join-Path $private ('execution-' + $attempt + '.stdout.log')
$stderr = Join-Path $private ('execution-' + $attempt + '.stderr.log')
Write-Output 'Starting isolated Rubrik ingestion; no model calls.'
$process = Start-Process -FilePath $python -ArgumentList @('-B', $runner, '--run') -WorkingDirectory $executionRoot -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$state = if ($process.ExitCode -eq 0) { 'Completed' } else { 'Failed' }
$receipt = @{
    status = $state
    exit_code = $process.ExitCode
    actor = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    attempt = $attempt
    stdout = $stdout
    stderr = $stderr
}
[IO.File]::WriteAllText((Join-Path $private 'execution.json'), ($receipt | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
Write-Output ('Rubrik ingestion: ' + $state + '; inspect private execution logs.')
