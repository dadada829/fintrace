$ErrorActionPreference='Stop'
$taskRoot='C:\Users\wyh30\.zcode\workspace\default\fintrace'
$taskWork=Join-Path $taskRoot 'backend\var\p6-formal-latency-20261022'
$taskPython=Join-Path $taskRoot 'backend\.venv\Scripts\python.exe'
$env:PYTHONUTF8='1'
Set-Location -LiteralPath $taskRoot
& $taskPython (Join-Path $taskWork 'prepare_windows.py')
if ($LASTEXITCODE -ne 0) { throw 'PreparationFailed; inspect windows-preparation.log and windows-prepare.log' }
$taskLaunch=Get-Content -LiteralPath (Join-Path $taskWork 'windows-launch.json') -Raw | ConvertFrom-Json
Start-Process -FilePath $taskPython -ArgumentList @((Join-Path $taskWork 'windows_controller.py')) -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskWork 'windows-controller-stdout.log') -RedirectStandardError (Join-Path $taskWork 'windows-controller-stderr.log')
$taskCommand='/user:WYH\fintrace-engineering "powershell.exe -NoProfile -ExecutionPolicy Bypass -NoExit -File '+$taskLaunch.script+'"'
Start-Process -FilePath "$env:SYSTEMROOT\System32\runas.exe" -ArgumentList $taskCommand
Write-Output 'Enter the engineering account password only in the runas terminal. Do not send it to chat.'
