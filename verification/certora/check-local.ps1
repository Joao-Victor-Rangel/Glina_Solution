[CmdletBinding()]
param([string] $PythonHome)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/support/toolchain.ps1"

Invoke-CertoraToolchain -LocalOnly -PythonHome $PythonHome -Action {
    param($runner, [string[]] $options)

    $version = (& $runner --version | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) {
        throw 'certoraRun --version failed. If its Python is missing, pass -PythonHome.'
    }
    if ($version -ne 'certora-cli 8.20.3') { throw "Unexpected Certora CLI: $version" }
    Write-Host $version
    # java -version reports success on stderr. Start it without PowerShell's
    # native stderr error conversion and print the real version string.
    $javaSettings = New-Object System.Diagnostics.ProcessStartInfo
    $javaSettings.FileName = Join-Path $env:JAVA_HOME 'bin/java.exe'
    $javaSettings.Arguments = '-version'
    $javaSettings.UseShellExecute = $false
    $javaSettings.RedirectStandardError = $true
    $java = [Diagnostics.Process]::Start($javaSettings)
    try {
        $javaVersion = $java.StandardError.ReadToEnd().Trim()
        $java.WaitForExit()
        if ($java.ExitCode -ne 0 -or $javaVersion -notmatch '(?m)^openjdk version "21[."]') {
            throw "Unexpected Java version: $javaVersion"
        }
        Write-Host $javaVersion
    } finally {
        $java.Dispose()
    }
    $solcVersion = (& solc --version | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $solcVersion -notmatch '(?m)^Version: 0\.8\.28\+') {
        throw "Unexpected solc version: $solcVersion"
    }
    Write-Host $solcVersion
    Write-Host 'OpenZeppelin Contracts 5.6.1'

    $configs = @(Get-ChildItem -LiteralPath 'verification/certora' -Filter '*.conf' -File |
        Sort-Object Name)
    $configs += @(Get-ChildItem -LiteralPath 'verification/certora/mutantes' -Filter '*.conf' -Recurse -File |
        Sort-Object FullName)
    $expectedConfigs = @(
        'currency.conf', 'identity.conf', 'market.conf', 'oracle.conf', 'settlement.conf', 'share.conf',
        'mutantes/motivo-trocado/mutant.conf', 'mutantes/replay-oraculo/mutant.conf',
        'mutantes/sem-carencia/mutant.conf', 'mutantes/sem-cobertura/mutant.conf',
        'mutantes/sem-debito-allowance/mutant.conf', 'mutantes/sem-perna-tarifa/mutant.conf',
        'mutantes/sem-teto/mutant.conf', 'mutantes/sem-validade-maxima/mutant.conf'
    )
    foreach ($config in $expectedConfigs) {
        if (-not (Test-Path -LiteralPath "verification/certora/$config" -PathType Leaf)) {
            throw "Missing Certora configuration: $config"
        }
    }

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
