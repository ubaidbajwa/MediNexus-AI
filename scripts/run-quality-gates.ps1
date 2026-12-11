param(
    [ValidateSet("Static", "Evidence")]
    [string]$Mode = "Static"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot

function Invoke-QualityCheck {
    param(
        [string]$Name,
        [string[]]$Arguments
    )

    Write-Host "[RUN] $Name" -ForegroundColor Cyan

    & uv run --locked --offline --no-sync @Arguments

    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed with exit code $LASTEXITCODE"
    }

    Write-Host "[PASS] $Name" -ForegroundColor Green
}

$PreviousOffline = $env:UV_OFFLINE
$PreviousNoSync = $env:UV_NO_SYNC

Push-Location $Root

try {
    $env:UV_OFFLINE = "true"
    $env:UV_NO_SYNC = "true"

    Write-Host "MediNexus AI - Quality Gates"
    Write-Host "Mode: $Mode"

    switch ($Mode) {
        "Static" {
            Invoke-QualityCheck -Name "Ruff lint" -Arguments @(
                "ruff", "check", "src/medinexus", "tests", "scripts"
            )

            Invoke-QualityCheck -Name "Ruff formatting" -Arguments @(
                "ruff", "format", "--check",
                "src/medinexus", "tests", "scripts"
            )

            Invoke-QualityCheck -Name "MyPy" -Arguments @(
                "mypy"
            )
        }

        "Evidence" {
            Invoke-QualityCheck -Name "Full evidence generation" -Arguments @(
                "python", "scripts/generate-test-evidence.py"
            )

            Write-Host "Review new evidence before synchronization."
        }
    }

    Write-Host "[SUCCESS] Selected quality gates passed" -ForegroundColor Green
}
finally {
    $env:UV_OFFLINE = $PreviousOffline
    $env:UV_NO_SYNC = $PreviousNoSync
    Pop-Location
}
