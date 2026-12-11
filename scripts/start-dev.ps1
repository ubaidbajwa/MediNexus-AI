$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot

Push-Location $projectRoot

try {
    Write-Host "Starting MediNexus AI secure development server..." -ForegroundColor Cyan

    uv run --locked uvicorn medinexus.api.main:app `
        --host 127.0.0.1 `
        --port 8000 `
        --workers 1 `
        --no-proxy-headers `
        --no-access-log `
        --no-server-header `
        --timeout-keep-alive 5 `
        --timeout-graceful-shutdown 30 `
        --limit-concurrency 50 `
        --backlog 128

    if ($LASTEXITCODE -ne 0) {
        throw "Uvicorn exited with code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}
