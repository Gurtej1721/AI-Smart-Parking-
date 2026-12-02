# Run the complete SmartPark AI automated test suite
param(
    [string]$TestDatabaseUrl = ""
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Py = Join-Path $Root ".venv\Scripts\python.exe"

if ($TestDatabaseUrl) {
    $env:TEST_DATABASE_URL = $TestDatabaseUrl
}

Write-Host "`n=== 1/4: Running Backend Tests ===" -ForegroundColor Cyan
& $Py -m pytest (Join-Path $Root "backend\tests") -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n=== 2/4: Running AI Computer Vision Tests & Benchmarks ===" -ForegroundColor Cyan
& $Py -m pytest (Join-Path $Root "ai-service\tests") -v -s
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n=== 3/4: Building Frontend & Running Vitest ===" -ForegroundColor Cyan
Push-Location (Join-Path $Root "frontend")
npm run build
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
npm test
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Write-Host "`n=== 4/4: Running Full-Stack End-to-End Integration Test ===" -ForegroundColor Cyan
& $Py -m pytest (Join-Path $Root "tests\integration\test_end_to_end.py") -v -s
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nALL TEST SUITES PASSED SUCCESSFULLY." -ForegroundColor Green
