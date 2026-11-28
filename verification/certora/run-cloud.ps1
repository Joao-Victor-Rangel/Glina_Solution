[CmdletBinding()]
param(
    [switch] $Confirm,
    [string] $Config,
    [string] $PythonHome
)

$ErrorActionPreference = 'Stop'
if (!$Confirm) {
    throw 'Cloud verification uploads sources and may incur a charge. Pass -Confirm to authorize one submission.'
}
if ([string]::IsNullOrWhiteSpace($env:CERTORAKEY)) {
    throw 'Set CERTORAKEY in the current process before requesting cloud verification.'
}
if ([string]::IsNullOrWhiteSpace($Config)) {
    throw 'Pass -Config with a configuration path relative to verification/certora.'
}

$normalized = $Config.Replace('\', '/')
$allowed = Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.conf' -Recurse -File |
    Where-Object { $_.FullName.Substring($PSScriptRoot.Length + 1).Replace('\', '/') -eq $normalized } |
    Select-Object -First 1
if (!$allowed) { throw "Unknown Certora configuration: $Config" }

. "$PSScriptRoot/support/toolchain.ps1"
Write-Warning "Uploading $normalized to the Certora Prover. This run may incur a charge."
Invoke-CertoraToolchain -PythonHome $PythonHome -Action {
    param($runner, [string[]] $options)
    & $runner "verification/certora/$normalized" @options
    if ($LASTEXITCODE -ne 0) { throw "Certora cloud submission failed (exit $LASTEXITCODE)." }
}
