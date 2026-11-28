[CmdletBinding()]
param(
    [switch] $Confirm,
    [string] $Config,
    [string] $ApprovalFile,
    [string] $PythonHome
)

$ErrorActionPreference = 'Stop'
if (!$Confirm) {
    throw 'Pass -Confirm to request one submission after verifying written approval and zero charge.'
}
if ([string]::IsNullOrWhiteSpace($Config)) {
    throw 'Pass -Config with a configuration path relative to verification/certora.'
}

$normalized = $Config.Replace('\', '/')
$certoraDir = $PSScriptRoot
$allowed = Get-ChildItem -LiteralPath $certoraDir -Filter '*.conf' -Recurse -File |
    Where-Object { $_.FullName.Substring($certoraDir.Length + 1).Replace('\', '/') -eq $normalized } |
    Select-Object -First 1
if (!$allowed) { throw "Unknown Certora configuration: $Config" }

if ([string]::IsNullOrWhiteSpace($ApprovalFile) -or !(Test-Path -LiteralPath $ApprovalFile -PathType Leaf)) {
    throw 'Pass -ApprovalFile with the written approval and zero-charge evidence for this configuration.'
}
$approval = Get-Content -LiteralPath $ApprovalFile -Encoding UTF8 -Raw | ConvertFrom-Json
if ($approval -isnot [PSCustomObject] -or $approval.configuration -isnot [string] -or
    $approval.configuration -cne $normalized -or $approval.product -isnot [string] -or
    $approval.product -cne 'Certora Prover classico' -or $approval.noCharge -isnot [bool] -or
    !$approval.noCharge -or $approval.billingEvidence -isnot [string] -or
    [string]::IsNullOrWhiteSpace($approval.billingEvidence) -or $approval.writtenApproval -isnot [string] -or
    [string]::IsNullOrWhiteSpace($approval.writtenApproval)) {
    throw 'Approval must identify this configuration, classic Prover, zero charge, billing evidence and written approval.'
}

$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$commit = & git -C $root rev-parse --verify HEAD
if ($LASTEXITCODE -ne 0 -or $approval.commit -isnot [string] -or $approval.commit -cne $commit) {
    throw 'Approval must identify the exact commit at HEAD.'
}
$changes = & git -C $root status --porcelain --untracked-files=all -- contracts/src verification/certora
if ($LASTEXITCODE -ne 0 -or $changes) {
    throw 'Submitted sources and Certora files must match the approved commit.'
}
if ([string]::IsNullOrWhiteSpace($env:CERTORAKEY)) {
    throw 'Set CERTORAKEY in the current process before requesting cloud verification.'
}

. "$PSScriptRoot/support/toolchain.ps1"
Write-Warning "Uploading $normalized to the classic Certora Prover under the supplied zero-charge approval."
Invoke-CertoraToolchain -PythonHome $PythonHome -Action {
    param($runner, [string[]] $options)
    & $runner "verification/certora/$normalized" @options
    if ($LASTEXITCODE -ne 0) { throw "Certora cloud submission failed (exit $LASTEXITCODE)." }
}
