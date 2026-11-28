[CmdletBinding()]
param([string] $PythonHome)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/support/toolchain.ps1"

Invoke-CertoraToolchain -LocalOnly -PythonHome $PythonHome -Action {
    param($runner, [string[]] $options)

    $version = & $runner --version
    if ($LASTEXITCODE -ne 0) {
        throw 'certoraRun --version failed. If its Python is missing, pass -PythonHome.'
    }
    Write-Host $version
    $configs = @(Get-ChildItem -LiteralPath 'verification/certora' -Filter '*.conf' -File |
        Sort-Object Name)
    $configs += @(Get-ChildItem -LiteralPath 'verification/certora/mutantes' -Filter '*.conf' -Recurse -File |
        Sort-Object FullName)
    if ($configs.Count -eq 0) { throw 'No Certora configurations found.' }

    $failed = @()
    foreach ($config in $configs) {
        $relative = (Resolve-Path -LiteralPath $config.FullName -Relative).Replace('\', '/')
        Write-Host "PS> certoraRun $relative $($options -join ' ') --compilation_steps_only"
        & $runner $relative @options --compilation_steps_only
        $code = $LASTEXITCODE
        Write-Host "exit=$code"
        if ($code -ne 0) { $failed += $relative }
    }

    Write-Host "Certora local: $($configs.Count - $failed.Count)/$($configs.Count) configurations passed."
    if ($failed.Count -gt 0) { throw "Local compilation failed for: $($failed -join ', ')" }
}
