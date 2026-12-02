[CmdletBinding()]
param(
    [ValidateSet('Native', 'Docker')] [string]$Mode = 'Native',
    [string]$PythonImage = 'python:3.11-slim'
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($Mode -eq 'Docker') {
        if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker CLI is unavailable. Use -Mode Native.' }
        & docker image inspect $PythonImage --format '{{.Id}}'
        if ($LASTEXITCODE -ne 0) { throw 'Supply an existing local Python 3.11 image with -PythonImage or use native mode.' }
        & docker build --pull=false --network=none --build-arg "PYTHON_IMAGE=$PythonImage" -t nexus-observe:phase3 .
        if ($LASTEXITCODE -ne 0) { throw 'Offline image build failed.' }
        & docker compose up -d --no-build --no-recreate --pull never
        if ($LASTEXITCODE -ne 0) { throw 'NEXUS compose startup failed.' }
    } else {
        $interpreter = $null
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $installed = (& py -0p) -join [Environment]::NewLine
            foreach ($version in '3.11','3.12') {
                if ($installed.Contains($version)) {
                    $interpreter = & py "-$version" -c 'import sys; print(sys.executable)'
                    break
                }
            }
        }
        if (-not $interpreter) {
            $python = Get-Command python -ErrorAction SilentlyContinue
            if (-not $python) { throw 'A local Python 3.11+ interpreter is required.' }
            $interpreter = $python.Source
        }
        & $interpreter -B -m src.console
        if ($LASTEXITCODE -ne 0) { throw 'Native NEXUS startup failed. Check port 8093.' }
    }
} finally {
    Pop-Location
}
