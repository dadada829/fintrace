$ErrorActionPreference = 'Stop'
$root = 'C:\Users\wyh30\.zcode\workspace\default\fintrace'
$private = Join-Path $root 'backend\var\p5-r09-chevron-admission-20261025'
$expectedSid = 'S-1-5-21-209110835-2573414607-402027490-1011'
$expectedStarted = '2026-10-25T10:35:54.9411090Z'
$shellPid = 35688
$receiptPath = Join-Path $private 'bootstrap-console.json'
if (Test-Path -LiteralPath $receiptPath) { throw 'DispatchAlreadyAttempted; inspect before retry' }
$process = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $shellPid)
if (-not $process) { throw 'EngineeringSessionEnded' }
$owner = Invoke-CimMethod -InputObject $process -MethodName GetOwnerSid
if ($owner.ReturnValue -ne 0 -or $owner.Sid -ne $expectedSid -or $process.CreationDate.ToUniversalTime().ToString('o') -ne $expectedStarted) { throw 'PinnedEngineeringProcessMismatch' }
$original = Join-Path $root 'docs\review\2026-10-25-p5-r09-chevron-admission-evidence\bootstrap-engineering.ps1'
$bootstrap = 'D:\fintrace-engineering\p5-r09-chevron-admission-bootstrap-20261025.ps1'
if (Test-Path -LiteralPath $bootstrap) {
    if ((Get-FileHash -LiteralPath $bootstrap).Hash -ne (Get-FileHash -LiteralPath $original).Hash) { throw 'ExistingBootstrapDiffers' }
} else { Copy-Item -LiteralPath $original -Destination $bootstrap }
$command = "& 'D:\fintrace-engineering\p5-r09-chevron-admission-bootstrap-20261025.ps1'"
& (Join-Path $root 'scripts\p3_engineering_console_command.ps1') -ShellProcessId $shellPid -Command $command -ReceiptPath $receiptPath *> (Join-Path $private 'bootstrap-console.log')
$receipt = Get-Content -LiteralPath $receiptPath -Raw | ConvertFrom-Json
if ($receipt.result.Status -ne 'Submitted') { throw ('GuardedDispatchRefused: ' + $receipt.result.Status) }
Write-Output ('Verified engineering command submitted; events=' + $receipt.result.EventsWritten)
