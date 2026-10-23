$ErrorActionPreference='Stop'
$taskWork=[IO.Path]::GetDirectoryName($PSCommandPath)
$taskRepo='C:\Users\wyh30\.zcode\workspace\default\fintrace'
$taskActor=[Security.Principal.WindowsIdentity]::GetCurrent()
if ($taskActor.Name -ne 'WYH\wyh30') { throw 'PreparationRequiresOriginalAnchorIdentity' }
$taskLaunchFile=Join-Path $taskWork 'controller-launched.json'
if (Test-Path -LiteralPath $taskLaunchFile) {
    $taskPrevious=Get-Content -LiteralPath $taskLaunchFile -Raw | ConvertFrom-Json
    $taskExisting=Get-CimInstance Win32_Process -Filter ('ProcessId='+$taskPrevious.pid) -ErrorAction SilentlyContinue
    if ($taskExisting -and $taskExisting.CommandLine -like '*p6-report-qualification-20261022*windows_controller.py*') { throw 'ControllerAlreadyRunning;CheckChat' }
    Move-Item -LiteralPath $taskLaunchFile -Destination (Join-Path $taskWork ('controller-launched-'+[Guid]::NewGuid().ToString('N')+'.json'))
}
$taskTag=[Guid]::NewGuid().ToString('N')
$taskProcess=Start-Process -FilePath (Join-Path $taskRepo 'backend\.venv\Scripts\python.exe') -ArgumentList @('"'+(Join-Path $taskWork 'windows_controller.py')+'"') -WorkingDirectory $taskRepo -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskWork ('windows-controller-'+$taskTag+'.stdout.log')) -RedirectStandardError (Join-Path $taskWork ('windows-controller-'+$taskTag+'.stderr.log')) -PassThru
[ordered]@{pid=$taskProcess.Id;identity=$taskActor.Name;at=[DateTimeOffset]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath $taskLaunchFile -Encoding UTF8
Write-Output 'ControllerStarted; continue in chat.'
