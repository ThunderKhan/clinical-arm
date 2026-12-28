param(
    [switch]$Compare,
    [string]$Candidate = "$HOME\Downloads\clinical-arm-v4.zip",
    [string]$References = "data\expanded\evaluation\references.json"
)
$ErrorActionPreference = "Stop"
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    if (-not $Compare) {
        python -m pytest -q
        if ($LASTEXITCODE) { throw "Tests failed. Resolve errors before training." }
        python scripts/step29_v4.py
        if ($LASTEXITCODE) { throw "Training export could not be verified. See docs/V4.md." }
    }
    python scripts/step24_benchmark.py --references $References --check
    if ($LASTEXITCODE) { throw "Benchmark preflight failed. Check the v3 ZIP, reference path and evaluation PDFs. See docs/V4.md." }
    if ($Compare) {
        $zip = (Resolve-Path -LiteralPath $Candidate).Path
        $key = (Resolve-Path -LiteralPath $References).Path
        docker compose run --rm -v "${PWD}:/bench" -v "${zip}:/candidate.zip:ro" -v "${key}:/key.json:ro" -w /bench studio python scripts/step30_compare_v4.py /candidate.zip --references /key.json
        if ($LASTEXITCODE) { throw "Comparison stopped. Rerun with the same inputs to resume." }
    } else {
        Start-Process explorer.exe -ArgumentList 'data\expanded\fold-0\v4'
        Write-Host "Use a private Colab GPU runtime. Upload Clinical_ARM_v4_PRIVATE.ipynb and run all cells."
    }
}
finally {
    Pop-Location
}
