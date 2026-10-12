# 负责人在管理员 PowerShell 执行；不启动 VM、不修改 guest/root SSH、不移动或删除文件。
param(
    [string]$EngineeringUser = 'fintrace-engineering',
    [string]$CentOSDirectory = 'D:\VMimages\CentOS7-1',
    [string]$OwnerRootKey = 'C:\Users\wyh30\.ssh\fintrace_vm',
    [string]$EngineeringWorkspace = 'D:\fintrace-engineering'
)
$ErrorActionPreference = 'Stop'
$operatorIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
$operatorPrincipal = [Security.Principal.WindowsPrincipal]::new($operatorIdentity)
if (-not $operatorPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw '需要负责人在管理员 PowerShell 执行；当前工程令牌不能创建独立用户。'
}
if ($EngineeringUser -notmatch '^[a-z][a-z0-9-]{0,19}$') { throw '工程账户名不合法' }
$centosRoot = (Resolve-Path -LiteralPath $CentOSDirectory).ProviderPath
$vmx = Join-Path $centosRoot 'CentOS 7 64 位.vmx'
if (-not (Test-Path -LiteralPath $vmx -PathType Leaf)) { throw '未找到已核验的 CentOS VMX' }
$keyPath = (Resolve-Path -LiteralPath $OwnerRootKey).ProviderPath
if (-not (Test-Path -LiteralPath $keyPath -PathType Leaf)) { throw '负责人密钥文件不存在' }
$newWorkspace = [IO.Path]::GetFullPath($EngineeringWorkspace)
if (Test-Path -LiteralPath $newWorkspace) { throw '工程目录必须为新目录，禁止覆盖既有工作区' }
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$gitExecutable = (Get-Command git -ErrorAction Stop).Source
$targets = @((Get-Item -LiteralPath $centosRoot)) + @(Get-ChildItem -LiteralPath $centosRoot -Force -Recurse)
$rootPrefix = $centosRoot.TrimEnd('\') + '\'
foreach ($target in $targets) {
    $absolute = [IO.Path]::GetFullPath($target.FullName)
    if ($absolute -ne $centosRoot -and -not $absolute.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'VM 权限目标越出已核验目录'
    }
    if ($target.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'VM 目录包含重解析点，拒绝越界权限修改' }
}
$engineeringAccount = Get-LocalUser -Name $EngineeringUser -ErrorAction SilentlyContinue
if (-not $engineeringAccount) {
    $accountPassword = Read-Host '仅在本机输入新 Windows 工程用户密码，不发送到聊天' -AsSecureString
    $engineeringAccount = New-LocalUser -Name $EngineeringUser -Password $accountPassword -Description 'FinTrace 独立普通工程用户'
    $ordinaryUsers = Get-LocalGroup | Where-Object { $_.SID.Value -eq 'S-1-5-32-545' }
    Add-LocalGroupMember -Group $ordinaryUsers -Member $engineeringAccount
}
$engineeringSid = $engineeringAccount.SID
if ($engineeringSid.Value -eq $operatorIdentity.User.Value) { throw '工程身份不得与负责人执行身份相同' }
foreach ($group in Get-LocalGroup) {
    $member = Get-LocalGroupMember -Group $group -ErrorAction Stop | Where-Object { $_.SID -eq $engineeringSid }
    if ($member -and $group.SID.Value -ne 'S-1-5-32-545') {
        throw '工程身份须仅属于普通 Users 组；先由负责人审查并解除其他组权限'
    }
}
foreach ($target in @($targets.FullName) + @($keyPath)) {
    $acl = Get-Acl -LiteralPath $target
    $targetInfo = Get-Item -LiteralPath $target
    if ($targetInfo.PSIsContainer) {
        $denial = [Security.AccessControl.FileSystemAccessRule]::new(
            $engineeringSid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Deny'
        )
    } else {
        $denial = [Security.AccessControl.FileSystemAccessRule]::new(
            $engineeringSid, 'FullControl', 'Deny'
        )
    }
    $acl.AddAccessRule($denial)
    Set-Acl -LiteralPath $target -AclObject $acl
}
# 仅 clone 已提交内容；忽略目录内的 root 密钥/私有数据/管理员凭证不会复制。
& $gitExecutable clone --no-hardlinks -- $repository $newWorkspace
if ($LASTEXITCODE -ne 0) { throw '工程副本创建失败；已应用的拒绝 ACL 保留，禁止声明隔离成功' }
$workspaceAcl = Get-Acl -LiteralPath $newWorkspace
$workspaceRule = [Security.AccessControl.FileSystemAccessRule]::new(
    $engineeringSid, 'Modify', 'ContainerInherit,ObjectInherit', 'None', 'Allow'
)
$workspaceAcl.AddAccessRule($workspaceRule)
Set-Acl -LiteralPath $newWorkspace -AclObject $workspaceAcl
@{
    schema_version = 'p3-owner-host-setup-receipt-v1'
    operator_sid = $operatorIdentity.User.Value
    engineering_sid = $engineeringSid.Value
    engineering_workspace = $newWorkspace
    centos_directory = $centosRoot
    denied_vm_items = $targets.Count
    owner_root_ssh_modified = $false
    isolation_verified = $false
    requires_engineering_identity_relaunch_and_actual_denial_audit = $true
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $newWorkspace 'host-setup-receipt.json') -Encoding UTF8
Write-Output '独立工程账户和拒绝 ACL 已准备；请从该普通用户登录并启动工程工具，再核验真实拒绝。此时尚未证明隔离。'
