$ErrorActionPreference='Stop'
$env:PYTHONUTF8='0'
$taskRoot='D:\fintrace-p6-isolation-8919c5f578594676aaad4159e727e9f0'
Set-Location -LiteralPath (Join-Path $taskRoot 'tooling\backend')
& (Join-Path $taskRoot 'tooling\python-env\Scripts\python.exe') (Join-Path $taskRoot 'tooling\serve_export.py') *> (Join-Path $taskRoot 'inbox\server-002.log')
$taskExit=$LASTEXITCODE
[IO.File]::WriteAllText((Join-Path $taskRoot 'inbox\server-exit.txt'),[string]$taskExit)
Write-Output ('ServerExit='+$taskExit)