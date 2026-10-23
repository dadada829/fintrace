param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference='Stop'
$taskAbsolute=[IO.Path]::GetFullPath($Root)
if ($taskAbsolute -notmatch '^D:\\fintrace-p6-isolation-[0-9a-f]{32}$' -or (Test-Path -LiteralPath $taskAbsolute)) { throw 'OnlyNewRandomIsolationRootAllowed' }
$taskAllowed=@($taskAbsolute)
foreach ($taskName in @('private','public','tooling','inbox','exports')) { $taskAllowed+=Join-Path $taskAbsolute $taskName }
# Elevated Windows defaults may choose Administrators as owner. Adjust only directories
# created by this invocation, then let the unchanged preparation script verify owner/ACL.
function New-Item {
    param([string]$ItemType,[string]$Path)
    $resolved=[IO.Path]::GetFullPath($Path)
    if ($ItemType -ne 'Directory' -or $resolved -notin $taskAllowed -or (Test-Path -LiteralPath $resolved)) { throw 'UnexpectedPreparationTarget' }
    $created=Microsoft.PowerShell.Management\New-Item -ItemType Directory -Path $resolved
    $taskAcl=Get-Acl -LiteralPath $resolved
    $taskAcl.SetOwner([Security.Principal.WindowsIdentity]::GetCurrent().User)
    Set-Acl -LiteralPath $resolved -AclObject $taskAcl
    Write-Output $created
}
& 'C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p6_prepare_windows_isolation.ps1' -Root $taskAbsolute
