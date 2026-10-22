$taskPreviousUtf8=$env:PYTHONUTF8
$env:PYTHONUTF8='0'
try {
  & 'D:\fintrace-engineering\backend\.venv\Scripts\python.exe' 'D:\fintrace-p6-isolation-bab1026c7dae4edf9f9e43b6fb1c14d5\tooling\scripts\p6_windows_isolation_probe.py' application --root 'D:\fintrace-p6-isolation-bab1026c7dae4edf9f9e43b6fb1c14d5' --timeout 300 *> 'D:\fintrace-p6-isolation-bab1026c7dae4edf9f9e43b6fb1c14d5\inbox\application-console.log'
  [IO.File]::WriteAllText('D:\fintrace-p6-isolation-bab1026c7dae4edf9f9e43b6fb1c14d5\inbox\application-exit.txt',[string]$LASTEXITCODE)
} finally { $env:PYTHONUTF8=$taskPreviousUtf8 }
