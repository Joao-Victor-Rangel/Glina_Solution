function Invoke-CertoraToolchain {
    param(
        [switch] $LocalOnly,
        [string] $PythonHome,
        [Parameter(Mandatory)] [scriptblock] $Action
    )

    $root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
    $variables = @('JAVA_HOME', 'Path', 'PYTHONPATH', 'PYTHONUTF8', 'GLINA_CERTORA_WINDOWS_CLI')
    if ($LocalOnly) { $variables += 'CERTORAKEY' }
    $saved = @{}
    foreach ($name in $variables) {
        $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    }

    $originalVenv = $null
    Push-Location $root
    try {
        $runner = (Resolve-Path 'verification/.venv/Scripts/certoraRun.exe').Path
        $tools = (Resolve-Path 'verification/.tools').Path
        $env:JAVA_HOME = (Resolve-Path (Join-Path $tools 'jdk-21.0.13.1+2')).Path
        $env:Path = "${env:JAVA_HOME}\bin;$tools;${env:Path}"
        $env:PYTHONUTF8 = '1'
        $env:PYTHONPATH = (Resolve-Path 'verification/certora/support/windows').Path
        $env:GLINA_CERTORA_WINDOWS_CLI = '1'
        if ($LocalOnly) { Remove-Item Env:CERTORAKEY -ErrorAction SilentlyContinue }

        if ($PythonHome) {
            $python = Get-Item -LiteralPath (Join-Path $PythonHome 'python.exe')
            $venvConfig = (Resolve-Path 'verification/.venv/pyvenv.cfg').Path
            $originalVenv = [IO.File]::ReadAllBytes($venvConfig)
            $settings = [Text.Encoding]::UTF8.GetString($originalVenv)
            $settings = [regex]::Replace($settings, '(?m)^home = [^\r\n]+', {
                param($match)
                "home = $($python.DirectoryName)"
            })
            [IO.File]::WriteAllText($venvConfig, $settings)
        }

        $openzeppelin = Get-Content 'contracts/node_modules/@openzeppelin/contracts/package.json' -Raw |
            ConvertFrom-Json
        if ($openzeppelin.version -ne '5.6.1') {
            throw "OpenZeppelin Contracts 5.6.1 expected, found $($openzeppelin.version)."
        }

        $options = @()
        $modules = Get-Item -LiteralPath 'contracts/node_modules'
        if ($modules.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            # solc rejects package paths whose real target is outside the workspace.
            $staging = 'verification/.tools/certora-deps'
            New-Item -ItemType Directory -Path $staging -Force | Out-Null
            Copy-Item -LiteralPath 'contracts/node_modules/@openzeppelin' -Destination $staging -Recurse -Force
            $options += @('--packages', "@openzeppelin=$staging/@openzeppelin")
        }
        & $Action $runner $options
    } finally {
        if ($null -ne $originalVenv) {
            [IO.File]::WriteAllBytes($venvConfig, $originalVenv)
        }
        foreach ($name in $variables) {
            [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process')
        }
        Pop-Location
    }
}
