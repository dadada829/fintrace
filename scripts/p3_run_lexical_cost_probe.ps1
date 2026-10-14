# 从普通工程用户运行；子进程输出写文件，避免控制台选择暂停测量。
param(
    [string]$OutputDirectory = '',
    [ValidateSet('cost', 'late_text', 'score_unique', 'score_production', 'scope', 'filter', 'session', 'transaction', 'restore', 'native_once', 'native_scope', 'server', 'table_filter', 'fullchain')][string]$Stage = 'cost',
    [ValidateSet('http', 'public_files')][string]$OriginalProvider = 'http',
    [switch]$KeepSession
)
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
    $OutputDirectory = Join-Path $repository ('backend\var\p3-lexical-cost-probe-' + $Stage + '-' + $timestamp)
}
$OutputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
foreach ($target in @($OutputDirectory, ($OutputDirectory + '.stdout.log'), ($OutputDirectory + '.stderr.log'))) {
    if (Test-Path -LiteralPath $target) { throw ('结果或日志已存在：' + $target) }
}
$env:PYTHONUTF8 = '1'
$env:FINTRACE_P3_PUBLIC_RUNTIME = 'public-v4-complete-source-20261011'
$env:FINTRACE_P3_PUBLIC_METADATA_SSH_KEY = $engineeringKey
$env:UV_CACHE_DIR = Join-Path $repository 'backend\var\uv-cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $repository 'backend\var\python-runtime'
$probeScript = 'scripts/p3_lexical_cost_probe.py'
if ($Stage -eq 'score_unique' -or $Stage -eq 'score_production' -or $Stage -eq 'scope' -or $Stage -eq 'filter') { $probeScript = 'scripts/p3_lexical_score_probe.py' }
if ($Stage -eq 'fullchain') { $probeScript = 'scripts/p3_public_fullchain_perf.py' }
if ($Stage -eq 'session' -or $Stage -eq 'transaction' -or $Stage -eq 'restore' -or $Stage -eq 'native_once' -or $Stage -eq 'native_scope' -or $Stage -eq 'server' -or $Stage -eq 'table_filter') { $probeScript = 'scripts/p3_lexical_session_probe.py' }
$arguments = @(
    '-u', $probeScript,
    '--manifest', 'backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json',
    '--binding', 'backend/var/p3-public-rebuild-v4/binding',
    '--historical-queries', 'backend/var/p3-lexical-plan-historical/queries',
    '--output', ('"{0}"' -f $OutputDirectory), '--stage', $Stage
)
if ($Stage -eq 'fullchain') {
    $arguments = @(
        '-u', $probeScript,
        '--manifest', 'backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json',
        '--binding', 'backend/var/p3-public-rebuild-v4/binding',
        '--output', ('"{0}"' -f $OutputDirectory), '--original-provider', $OriginalProvider
    )
}
Write-Output ('开始工程身份测量，结果目录：' + $OutputDirectory)
$worker = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $repository `
    -WindowStyle Hidden -Wait -PassThru `
    -RedirectStandardOutput ($OutputDirectory + '.stdout.log') `
    -RedirectStandardError ($OutputDirectory + '.stderr.log')
Write-Output ('测量退出码：' + $worker.ExitCode + '；结果目录：' + $OutputDirectory)
if ($KeepSession) {
    $global:LASTEXITCODE = $worker.ExitCode
    return
}
exit $worker.ExitCode
