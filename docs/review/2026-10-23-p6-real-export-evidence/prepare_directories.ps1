$ErrorActionPreference='Stop'
$taskWork=[IO.Path]::GetDirectoryName($PSCommandPath)
$taskRoot=[IO.Path]::GetFullPath((Get-Content -LiteralPath (Join-Path $taskWork 'windows-root.txt') -Raw).Trim())
$taskActor=[Security.Principal.WindowsIdentity]::GetCurrent()
if ($taskActor.Name -ne 'WYH\wyh30') { throw 'RequiresOriginalAnchorIdentity' }
if ($taskRoot -notmatch '^D:\\fintrace-p6-isolation-[0-9a-f]{32}$') { throw 'UnexpectedIsolationRoot' }
& 'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p6-report-qualification-20261022\prepare_windows_owned.ps1' -Root $taskRoot
$taskSource='D:\fintrace-p6-isolation-4b7d56f875dd424cb439f1b4ec8899a0\tooling'
foreach($taskName in @('vendor','python-env')) {
    Copy-Item -LiteralPath (Join-Path $taskSource $taskName) -Destination (Join-Path $taskRoot ('tooling\'+$taskName)) -Recurse
}
[IO.File]::WriteAllText((Join-Path $taskRoot 'tooling\python-env\Lib\site-packages\fintrace_qualification_vendor.pth'),(Join-Path $taskRoot 'tooling\vendor')+"`n",[Text.UTF8Encoding]::new($false))
Write-Output 'OwnedDirectoriesAndRuntimePrepared'
