$ErrorActionPreference='Stop'
$env:PYTHONUTF8='0'
& 'D:\fintrace-p6-isolation-4b7d56f875dd424cb439f1b4ec8899a0\tooling\python-env\Scripts\python.exe' 'D:\fintrace-p6-isolation-4b7d56f875dd424cb439f1b4ec8899a0\tooling\scripts\p6_windows_isolation_probe.py' application --root 'D:\fintrace-p6-isolation-4b7d56f875dd424cb439f1b4ec8899a0' --timeout 600 *> 'D:\fintrace-p6-isolation-4b7d56f875dd424cb439f1b4ec8899a0\inbox\application-console.log'
$taskExit=$LASTEXITCODE
[IO.File]::WriteAllText('D:\fintrace-p6-isolation-4b7d56f875dd424cb439f1b4ec8899a0\inbox\application-exit.txt',[string]$taskExit)
Write-Output ('ApplicationExit='+$taskExit)
