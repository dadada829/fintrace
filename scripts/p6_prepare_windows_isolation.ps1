# 在当前锚定身份创建全新自有目录；不建账户、不改共享 ACL、不要求管理员令牌。
param(
    [Parameter(Mandatory=$true)][string]$Root,
    [string]$ApplicationUser='fintrace-engineering',
    [ValidateSet('Medium','Low')][string]$IntegrityLevel='Medium'
)
$ErrorActionPreference='Stop'
$operator=[Security.Principal.WindowsIdentity]::GetCurrent()
$application=Get-LocalUser -Name $ApplicationUser -ErrorAction Stop
if (-not $application.Enabled -or $application.SID.Value -eq $operator.User.Value) {
    throw '应用账户须已启用且与锚定身份不同'
}
$absolute=[IO.Path]::GetFullPath($Root)
if ($absolute -notmatch '^D:\\fintrace-p6-isolation-[0-9a-f]{32}$') {
    throw '仅接受 D 盘下随机命名的全新 P6 隔离目录'
}
if (Test-Path -LiteralPath $absolute) { throw '拒绝复用既有目录' }
$parent=Get-Item -LiteralPath ([IO.Path]::GetDirectoryName($absolute))
if ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '父目录不能是重解析点' }
$system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18')
function Set-PrivateDirectoryAcl([string]$Path,[string]$ApplicationRights) {
    $acl=Get-Acl -LiteralPath $Path
    if ($acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $operator.User.Value) {
        throw '新目录所有者不是当前锚定身份，停止配置'
    }
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($sid in @($operator.User,$system)) {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
            $sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow'))
    }
    if ($ApplicationRights) {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
            $application.SID,$ApplicationRights,'ContainerInherit,ObjectInherit','None','Allow'))
    }
    Set-Acl -LiteralPath $Path -AclObject $acl
}
New-Item -ItemType Directory -Path $absolute | Out-Null
Set-PrivateDirectoryAcl $absolute 'ReadAndExecute'
$integrity=if ($IntegrityLevel -eq 'Low') { '(OI)(CI)L' } else { '(OI)(CI)M' }
& "$env:SYSTEMROOT\System32\icacls.exe" $absolute /setintegritylevel $integrity
if ($LASTEXITCODE -ne 0) { throw '设置自有目录完整性标签失败' }
foreach ($name in @('private','public','tooling','inbox','exports')) {
    $path=Join-Path $absolute $name
    New-Item -ItemType Directory -Path $path | Out-Null
    $rights=if ($name -eq 'private') { '' } elseif ($name -in @('inbox','exports')) { 'Modify' } else { 'ReadAndExecute' }
    Set-PrivateDirectoryAcl $path $rights
    & "$env:SYSTEMROOT\System32\icacls.exe" $path /setintegritylevel $integrity
    if ($LASTEXITCODE -ne 0) { throw '设置自有子目录完整性标签失败' }
}
$receipt=[ordered]@{
    schema='p6-windows-acl-preparation-v1';root=$absolute
    anchor_sid=$operator.User.Value;anchor_identity=$operator.Name
    application_sid=$application.SID.Value;application_user=$application.Name
    integrity_level=$IntegrityLevel
    actual_application_probe_passed=$false
    prepared_at=[DateTimeOffset]::UtcNow.ToString('o')
    directories=@{}
}
foreach ($name in @('private','public','tooling','inbox','exports')) {
    $acl=Get-Acl -LiteralPath (Join-Path $absolute $name)
    $receipt.directories[$name]=@{owner=$acl.Owner;protected=$acl.AreAccessRulesProtected;sddl=$acl.Sddl}
}
$receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $absolute 'preparation.json') -Encoding UTF8
Write-Output '自有目录 ACL 已准备；必须从实际应用账户验证拒绝，不把此收据当成隔离通过。'
