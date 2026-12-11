# Security Testing Foundation Closure

Document ID: MED-SEC-CLOSURE-001

Version: 1.0

Date: 2026-12-05

## Closure Scope

Local backend regression testing milestone: COMPLETE.

Overall application security program: IN PROGRESS.

Production deployment authorization: NOT GRANTED.


## Verified Backend Security Testing Baseline

Task: MED-TASK-003.08F.6F.3

Evidence run: 20261208T221523Z-26d6d7c8

Completed UTC: 2026-12-08T22:15:47.482068+00:00

| Metric | Result |
|---|---:|
| Regression tests | 319 |
| Passed tests | 319 |
| Failed tests | 0 |
| Errors | 0 |
| Skipped tests | 0 |
| Test modules | 15 |
| Covered statements | 514 / 514 |
| Statement coverage | 100% |
| Covered branches | 130 / 130 |
| Branch coverage | 100% |
| Missing statements | 0 |
| Missing branches | 0 |
| Partial branches | 0 |
| Ruff findings | 0 |

### Security Control Classifications

| Classification | Controls |
|---|---:|
| ASGI-VERIFIED | 5 |
| CONFIGURED | 8 |
| DOCUMENTED | 1 |
| LIVE-VERIFIED | 16 |
| PLANNED | 26 |
| Total | 56 |

Verification-mapped controls: 21 of 56.

### Evidence Registry

- MED-EVD-017: JUnit XML.
- MED-EVD-018: Coverage JSON.
- MED-EVD-019: Coverage XML.
- MED-EVD-020: HTML coverage report.
- MED-EVD-021: Ruff JSON.
- MED-EVD-022: Evidence manifest and fingerprints.

Evidence command:

    uv run --locked python scripts/generate-test-evidence.py

Generated evidence is stored in reports/security-evidence/
and excluded from Git.

See docs/security/security-test-traceability.md and
docs/runbooks/security-verification.md.

These results apply only to the current local backend foundation.
They do not establish complete security, regulatory compliance,
clinical safety or production readiness.


## Outstanding Risks

- Authentication and role-based authorization.
- Hospital tenant isolation and database security.
- Distributed rate limiting and tenant resource quotas.
- Production TLS and reverse proxy validation.
- Secure secrets and cryptographic key management.
- Uvicorn unexpected-exception log privacy.
- CORS preflight resource-control bypass.
- CPU-bound and cancellation-resistant workloads.
- Secure OCR, PDF and image ingestion.
- Prompt injection and RAG authorization.
- Production monitoring and incident response.
- Backup, recovery and retention.
- Import-time configuration isolation.
- Process-wide logging isolation.
- Monitor future dependency compatibility changes.
- CI/CD gates and independent security assessment.

Readiness is currently an application placeholder.

## Release Restrictions

Do not process real patient information.
Do not expose the development server publicly.
Do not claim production readiness or certification.

## Next Milestones

- MED-TASK-003.09: Software quality gates.
- MED-TASK-003.10: CI/CD and first Git commit.



<!-- MED-SEC-CURRENT:BEGIN -->
## Verified Backend Security Testing Baseline

Task: MED-TASK-003.09F.6

Evidence run: 20261211T140756Z-3c2a9793

Completed UTC: 2026-12-11T14:19:27.325807+00:00

| Metric | Result |
|---|---:|
| Regression tests | 404 |
| Passed tests | 404 |
| Failed tests | 0 |
| Errors | 0 |
| Skipped tests | 0 |
| Stmts | 514/514 |
| App statement coverage | 100.0% |
| App branches | 130/130 |
| App branch coverage | 100.0% |
| Missing statements | 0 |
| Missing branches | 0 |
| Partial branches | 0 |
| Ruff findings | 0 |
| MyPy errors | 0 |
| Repository scanner tests | 78 |
| Configured pre-commit hooks | 5 |

## Current Verification - MED-TASK-003.09F.6

Evidence run: 20261211T140756Z-3c2a9793

Regression tests: 404 passed.

Application statement coverage: 100.0%.

Application branch coverage: 100.0%.

Ruff findings: 0.

MyPy errors: 0.

Repository scanner tests: 78.

Indexed paths: 0.

Indexed blobs: 0.

Full configured pre-commit integration: 5 hooks.

Application coverage excludes scanner and tooling results.

Local hooks can be bypassed by repository writers.

AI permission evidence validates stored configuration only.

Runtime sandbox enforcement remains unverified.
<!-- MED-SEC-CURRENT:END -->
