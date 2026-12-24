[CmdletBinding()]
param(
    [ValidateSet('Setup', 'Test', 'Run')]
    [string]$Mode = 'Test',
    [string]$Output = '',
    [ValidateSet('native', 'docker')]
    [string]$Runtime = 'native',
    [string]$Image = 'situated-build-b2:local'
)
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot '.venv\Scripts\python.exe'

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE" }
}

Push-Location $RepoRoot
try {
    if ($Mode -eq 'Setup') {
        Invoke-Checked 'py' @('-3.12', '-m', 'venv', '.venv')
        Invoke-Checked $Python @('-m', 'pip', 'install', '-r', 'studies/model_build/requirements.txt')
        if ($Runtime -eq 'docker') {
            Invoke-Checked 'docker' @('build', '-f', 'studies/workshop_b2/Dockerfile', '-t', $Image, '.')
        }
        Invoke-Checked $Python @('-m', 'studies.workshop_b2.preflight', '--runtime', $Runtime, '--image', $Image)
    }
    else {
        if (-not (Test-Path $Python)) { throw 'Run Setup first to create the Python environment.' }
        if ($Mode -eq 'Test') {
            $PreviousRuntime = $env:B2_TEST_RUNTIME
            try {
                $env:B2_TEST_RUNTIME = $Runtime
                Invoke-Checked $Python @('-m', 'unittest', 'discover', '-s', 'tests/workshop_b2', '-v')
            }
            finally {
                if ($null -eq $PreviousRuntime) { Remove-Item Env:B2_TEST_RUNTIME -ErrorAction SilentlyContinue }
                else { $env:B2_TEST_RUNTIME = $PreviousRuntime }
            }
            Invoke-Checked $Python @('-m', 'studies.workshop_b2.preflight', '--runtime', $Runtime, '--image', $Image)
        }
        else {
            if (-not $Output) { $Output = 'runs/b2/windows-' + (Get-Date -Format 'yyyyMMdd-HHmmss') }
            Invoke-Checked $Python @('-m', 'studies.workshop_b2.build', '--runtime', $Runtime, '--image', $Image,
                '--output', $Output, '--stream', '--stop-on-provider-error', '--prompt-key')
        }
    }
}
finally { Pop-Location }
