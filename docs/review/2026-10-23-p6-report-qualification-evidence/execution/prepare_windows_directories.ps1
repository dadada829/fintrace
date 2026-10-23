$ErrorActionPreference='Stop'
$taskWork=[IO.Path]::GetDirectoryName($PSCommandPath)
$taskRoot=[IO.Path]::GetFullPath((Get-Content -LiteralPath (Join-Path $taskWork 'windows-root.txt') -Raw).Trim())
if ($taskRoot -notmatch '^D:\\fintrace-p6-isolation-[0-9a-f]{32}$') { throw 'UnexpectedIsolationRoot' }
$taskActor=[Security.Principal.WindowsIdentity]::GetCurrent()
$taskEngineering=Get-LocalUser -Name 'fintrace-engineering'
if ($taskActor.User.Value -eq $taskEngineering.SID.Value) { throw 'PreparationRequiresAnchorAccount' }
& (Join-Path $taskWork 'prepare_windows_owned.ps1') -Root $taskRoot *> (Join-Path $taskWork 'windows-user-directories.log')
if (-not (Test-Path -LiteralPath (Join-Path $taskRoot 'preparation.json'))) { throw 'DirectoryPreparationIncomplete' }
$taskVendor='D:\fintrace-p6-isolation-bab1026c7dae4edf9f9e43b6fb1c14d5\tooling\vendor'
$taskRuntime='D:\fintrace-engineering\backend\.venv'
Copy-Item -LiteralPath $taskVendor -Destination (Join-Path $taskRoot 'tooling\vendor') -Recurse
Copy-Item -LiteralPath $taskRuntime -Destination (Join-Path $taskRoot 'tooling\python-env') -Recurse
[IO.File]::WriteAllText((Join-Path $taskRoot 'tooling\python-env\Lib\site-packages\fintrace_qualification_vendor.pth'),(Join-Path $taskRoot 'tooling\vendor')+"`n",[Text.UTF8Encoding]::new($false))
$taskEnvironment=[ordered]@{schema='p6-isolated-deployment-environment-v1';root=$taskRoot;python=(Join-Path $taskRoot 'tooling\python-env\Scripts\python.exe');vendor_source=$taskVendor;prepared_by=$taskActor.User.Value;prepared_at=[DateTimeOffset]::UtcNow.ToString('o')}
$taskEnvironment | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $taskWork 'windows-environment.json') -Encoding UTF8
Write-Output 'DirectoryAndRuntimePrepared; engineering login is already available; continue in chat.'
