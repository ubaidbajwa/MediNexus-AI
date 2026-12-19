# MediNexus AI - Automated Quality Gates

## Purpose

Centralized engineering verification using existing locked tooling.

## Static verification

    .\scripts\run-quality-gates.ps1 -Mode Static

Checks:
- Ruff lint
- Ruff formatting
- MyPy static type safety

Use during routine development.

## Complete evidence verification

    .\scripts\run-quality-gates.ps1 -Mode Evidence

Use only at approved engineering checkpoints.
Review evidence before documentation synchronization.
Do not automatically retry failed runs.

## Execution controls

- Locked dependencies
- Offline UV execution
- No dependency synchronization
- Sequential fail-fast checks
- Explicit execution mode validation
- Environment restoration

## Optional isolated pytest directory on Windows

If pytest setup fails with access denied in its default temporary directory,
review the error before using this workaround. In a regular PowerShell session
at the repository root, use a new per-run path outside the checkout under the
current user's local application data directory.

```powershell
$MediNexusTestRunRoot = Join-Path $env:LOCALAPPDATA 'MediNexus-AI-TestRuns'
New-Item -ItemType Directory -Force -Path $MediNexusTestRunRoot | Out-Null
$PytestTemp = Join-Path $MediNexusTestRunRoot ([guid]::NewGuid().ToString('N'))
if (Test-Path -LiteralPath $PytestTemp) {
    throw 'The pytest temporary directory must be unique and unused.'
}
uv run --locked --offline --no-sync pytest -q -p no:cacheprovider --basetemp "$PytestTemp" --tb=short
```

Use the full suite without excluding security tests. This workaround avoids
administrator privileges, permission changes and cleanup of unrelated
temporary files. It works around the failing default location for the current
execution. Any required checkpoint evidence remains a separate verification
step under the existing runbook.

## Verified static baseline

- Ruff lint: Passed
- Ruff formatting: 47 files verified
- MyPy: 47 source files, zero errors
- Static runner execution: Passed

## Historical evidence baseline

Run ID: 20261211T140756Z-3c2a9793

- Regression tests: 404 passed
- Application statements: 514/514
- Application branches: 130/130
- Failures, errors and skips: Zero

## Limitations

- Static checks do not replace full security verification.
- Evidence mode execution through the runner remains unverified.
- Subprocess failure-path testing remains outstanding.
- Offline UV settings do not enforce complete network isolation.
- Historical evidence predates the quality gate runner.
- Include the runner in the next applicable evidence fingerprint scope.

## Usage efficiency

Use targeted checks during implementation.
Avoid redundant full regression executions.
Reserve advanced development tooling for complex implementation and debugging.

## References

- AGENTS.md
- docs/STATUS.md
- docs/runbooks/security-verification.md
- docs/runbooks/ai-engineering-playbook.md
