# 从 fintrace-engineering 的 PowerShell 启动；密码/私钥不进入命令或结果。
param([string]$OutputDirectory = '')
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
if ($identity.Split('\')[-1] -ne 'fintrace-engineering') {
    throw '请从 Windows 用户 fintrace-engineering 的 PowerShell 执行。'
}
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$python = Join-Path $repository 'backend\.venv\Scripts\python.exe'
$engineeringProfile = [Environment]::GetFolderPath('UserProfile')
$engineeringKey = Join-Path $engineeringProfile '.ssh\fintrace_engineer_win'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw '工程锁定环境未就绪。' }
if (-not (Test-Path -LiteralPath $engineeringKey -PathType Leaf)) { throw '工程自身 SSH 密钥未就绪。' }
if (-not $OutputDirectory) {
    $timestamp = [DateTimeOffset]::UtcNow.ToOffset([TimeSpan]::FromHours(8)).ToString('yyyyMMdd-HHmmss')
    $OutputDirectory = Join-Path $repository ('backend\var\p3-lexical-plan-probe-' + $timestamp)
}
$env:PYTHONUTF8 = '1'
$env:FINTRACE_P3_PUBLIC_RUNTIME = 'public-v4-complete-source-20261011'
$env:FINTRACE_P3_PUBLIC_METADATA_SSH_KEY = $engineeringKey
$env:UV_CACHE_DIR = Join-Path $repository 'backend\var\uv-cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $repository 'backend\var\python-runtime'
Set-Location -LiteralPath $repository
& $python scripts/p3_lexical_plan_probe.py `
    --manifest backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json `
    --binding backend/var/p3-public-rebuild-v4/binding `
    --historical-queries backend/var/p3-lexical-plan-historical/queries `
    --output $OutputDirectory
$probeExit = $LASTEXITCODE
Write-Output ('结果目录：' + $OutputDirectory)
exit $probeExit
