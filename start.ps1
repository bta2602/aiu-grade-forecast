# Run from PowerShell in a git checkout. The current desktop setup uses a local virtual environment.
param([ValidateRange(1024,65535)][int]$Port = 8501, [switch]$Headless)
$ErrorActionPreference = 'Stop'
$forecastPython = $null
$candidates = @(
    (Join-Path $PSScriptRoot '.venv/Scripts/python.exe'),
    (Join-Path $env:LOCALAPPDATA 'aiu-grade-forecast/venv/Scripts/python.exe')
)
foreach ($candidate in $candidates) {
    if (Test-Path -LiteralPath $candidate -PathType Leaf) {
        $forecastPython = $candidate
        break
    }
}
if (-not $forecastPython) {
    throw 'Create .venv and install requirements.txt as described in README.md.'
}
Push-Location $PSScriptRoot
try {
    & $forecastPython -m streamlit run app.py --server.address 127.0.0.1 --server.port $Port --server.headless $Headless.IsPresent.ToString().ToLowerInvariant() --browser.gatherUsageStats false
    $result = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $result
