# Security Verification Runbook

Document ID: MED-RUNBOOK-SEC-001

Version: 1.0

Date: 2026-12-05

## Preconditions

Use the repository root and pinned dependencies. Do not synchronize dependencies or use network access during verification. Do not synchronize dependencies or use network access during verification. Do not synchronize dependencies or use network access during verification.
Stop manually started development servers.
Use synthetic data only.

## Verification Commands

    uv pip check
    uv run --locked ruff check src/ tests/ scripts/
    uv run --locked mypy --no-incremental
    uv run --locked pytest --cov=medinexus --cov-branch -p no:cacheprovider
    uv run --locked python scripts/generate-test-evidence.py --help
    uv run --locked python scripts/generate-test-evidence.py
    uv run --locked python scripts/sync-security-documentation.py `
        --run-id <explicit-run-id>

## Current Acceptance Criteria

- Test count at or above the reviewed minimum in docs/security/regression-baseline.json.
- No failed, errored or skipped tests.
- Exact 100 percent statement and branch coverage.
- Zero Ruff findings.
- Successful evidence manifest.

These criteria are specific to the current milestone.
Historical evidence counts remain historical and do not define current acceptance.
Application coverage includes medinexus only. Scanner tests are reported separately.
The configured local hooks can be bypassed by repository writers.
Stored AI permission configuration does not prove runtime enforcement.

## Evidence Handling

Keep generated evidence local and access-controlled.
Verify source and report fingerprints.
Select the evidence run explicitly when synchronizing documentation.
Complete independent evidence integrity verification
before documentation synchronization.
Fingerprints are not digital signatures.

## Git Exclusion and Scanner Policy

The .gitignore is working-tree hygiene: it excludes secret names and a
wider set of local artifacts such as virtual environments, caches, model
weights, uploads, runtime storage and databases. Repository scanners are
commit barriers over indexed entries and apply sensitive path, regular-file
mode, size and content rules. They intentionally do not duplicate every
workspace exclusion. For protected directories, a .gitkeep is accepted only
when it is an empty regular indexed file. Ignore rules and scanners are not
filesystem access controls, and content patterns are not exhaustive secret
detection.

Historical regression counts remain historical. Current acceptance uses
the reviewed minimum in docs/security/regression-baseline.json. Application
coverage measures medinexus only; scanner tests and tooling are reported
separately. Local Git hooks can be bypassed by repository writers. Stored
AI permission configuration does not prove runtime enforcement.

## Failure Handling

Stop milestone promotion when verification fails.
Investigate the underlying cause and re-run verification.
Do not suppress failures to satisfy coverage gates.

## Known Technical Debt

MED-DEBT-001: Resolved by FastAPI 0.165.2.
OpenTelemetry API 1.46.1 remains compatible in tested scope.
Continue monitoring upstream dependency changes.
