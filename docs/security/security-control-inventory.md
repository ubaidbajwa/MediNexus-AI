# MediNexus AI - Security Control Inventory

Version: 1.0
Review date: 2026-12-05
Owner: Project engineering
Milestone: MED-TASK-003.08F.5E

## 1. Purpose

Maintain a traceable inventory of security controls,
implementation status, verification evidence and
remaining security requirements.

## 2. Status Definitions

- LIVE-VERIFIED: Implemented and tested on localhost Uvicorn.
- ASGI-VERIFIED: Implemented and tested through ASGI simulation.
- CONFIGURED: Configuration exists but enforcement is pending.
- DOCUMENTED: Policy or architecture decision exists.
- PLANNED: Implementation is pending.

Verification evidence is based on developer-reported
test results and available terminal output.

Independent security certification is not claimed.

## 3. Implemented Security Controls

| ID | Control | Component | Status |
| --- | --- | --- | --- |
| MED-SEC-001 | Validated configuration | core/config.py | ASGI-VERIFIED |
| MED-SEC-002 | Resource configuration | core/resource_config.py | ASGI-VERIFIED |
| MED-SEC-003 | Security response headers | api/middleware/security_headers.py | LIVE-VERIFIED |
| MED-SEC-004 | Request identification | api/middleware/request_context.py | LIVE-VERIFIED |
| MED-SEC-005 | Restricted JSON logging | core/logging.py | LIVE-VERIFIED |
| MED-SEC-006 | Request monitoring | api/middleware/request_logging.py | LIVE-VERIFIED |
| MED-SEC-007 | Secure exception handling | api/error_handlers.py | ASGI-VERIFIED |
| MED-SEC-008 | Standard error schemas | api/schemas/errors.py | LIVE-VERIFIED |
| MED-SEC-009 | Trusted hostname validation | api/main.py | LIVE-VERIFIED |
| MED-SEC-010 | Strict CORS policy | api/main.py | LIVE-VERIFIED |
| MED-SEC-011 | Request body size limit | api/middleware/body_limit.py | LIVE-VERIFIED |
| MED-SEC-012 | Request concurrency limit | api/middleware/concurrency_limit.py | LIVE-VERIFIED |
| MED-SEC-013 | Cooperative request deadline | api/middleware/request_timeout.py | LIVE-VERIFIED |
| MED-SEC-014 | Sliding-window quota engine | core/rate_limiter.py | LIVE-VERIFIED |
| MED-SEC-015 | Client identity pseudonymization | core/client_identity.py | ASGI-VERIFIED |
| MED-SEC-016 | HTTP rate-limit enforcement | api/middleware/rate_limit.py | LIVE-VERIFIED |
| MED-SEC-017 | Disabled proxy-header processing | scripts/start-dev.ps1 | LIVE-VERIFIED |
| MED-SEC-018 | Disabled default access logging | scripts/start-dev.ps1 | LIVE-VERIFIED |
| MED-SEC-019 | Localhost-only binding | scripts/start-dev.ps1 | LIVE-VERIFIED |
| MED-SEC-020 | Application lifecycle management | api/main.py | LIVE-VERIFIED |

LIVE-VERIFIED applies only to the tested behavior.
It does not imply exhaustive verification of a component.

Component paths are relative to src/medinexus unless
the path begins with scripts/.

## 4. Configured but Unenforced Controls

| ID | Control | Configured value | Status |
| --- | --- | --- | --- |
| MED-SEC-021 | Individual document size | 10 MiB | CONFIGURED |
| MED-SEC-022 | PDF page limit | 20 pages | CONFIGURED |
| MED-SEC-023 | Image pixel limit | 16000000 | CONFIGURED |
| MED-SEC-024 | OCR timeout | 120 seconds | CONFIGURED |
| MED-SEC-025 | LLM timeout | 60 seconds | CONFIGURED |
| MED-SEC-026 | OCR concurrency | 1 per worker | CONFIGURED |
| MED-SEC-027 | LLM concurrency | 2 per worker | CONFIGURED |

## 5. Planned and Documented Security Controls

| ID | Control | Status |
| --- | --- | --- |
| MED-SEC-028 | User authentication | PLANNED |
| MED-SEC-029 | Role-based access control | PLANNED |
| MED-SEC-030 | Hospital tenant isolation | PLANNED |
| MED-SEC-031 | Database row-level security | PLANNED |
| MED-SEC-032 | Secure session and token management | PLANNED |
| MED-SEC-033 | Production secrets management | PLANNED |
| MED-SEC-034 | Production HTTPS | PLANNED |
| MED-SEC-035 | Hybrid post-quantum TLS | PLANNED |
| MED-SEC-036 | Crypto-agility policy | DOCUMENTED |
| MED-SEC-037 | Cryptographic Bill of Materials | PLANNED |
| MED-SEC-038 | Production encryption at rest | PLANNED |
| MED-SEC-039 | Key rotation and recovery | PLANNED |
| MED-SEC-040 | Distributed rate limiting | PLANNED |
| MED-SEC-041 | Tenant-specific resource quotas | PLANNED |
| MED-SEC-042 | Secure document ingestion | PLANNED |
| MED-SEC-043 | Document decompression protection | PLANNED |
| MED-SEC-044 | Prompt injection defenses | PLANNED |
| MED-SEC-045 | RAG retrieval authorization | PLANNED |
| MED-SEC-046 | Knowledge source integrity | PLANNED |
| MED-SEC-047 | AI token and cost budgets | PLANNED |
| MED-SEC-048 | Security alerting | PLANNED |
| MED-SEC-049 | Incident response procedures | PLANNED |
| MED-SEC-050 | Backup and disaster recovery | PLANNED |
| MED-SEC-051 | Permanent security regression tests | ASGI-VERIFIED |
| MED-SEC-052 | Automated CI security quality gates | CONFIGURED |
| MED-SEC-053 | Server exception log privacy | PLANNED |
| MED-SEC-054 | Trusted production proxy policy | PLANNED |
| MED-SEC-055 | Data retention and deletion | PLANNED |
| MED-SEC-056 | Software Bill of Materials | PLANNED |

## 6. Risk and Remediation Register

Risk priorities below are preliminary engineering
priorities, not formal audited risk ratings.

| Risk ID | Description | Priority | Status |
| --- | --- | --- | --- |
| MED-RISK-001 | Missing authentication and authorization | Critical | Open |
| MED-RISK-002 | Missing hospital tenant isolation | Critical | Open |
| MED-RISK-003 | Production TLS not configured | High | Open |
| MED-RISK-004 | Server exception log privacy gaps | High | Open |
| MED-RISK-005 | Distributed rate limiting unavailable | High | Open |
| MED-RISK-006 | CPU-bound work may exceed HTTP deadline | High | Open |
| MED-RISK-007 | Document safety controls not enforced | High | Open |
| MED-RISK-008 | AI security controls not implemented | High | Open |
| MED-RISK-009 | Live timeout and concurrency behavior requires ongoing runtime validation | Medium | Open |
| MED-RISK-010 | Framework rejection response inconsistency | Medium | Open |
| MED-RISK-011 | Repository regression suite and scanners require ongoing maintenance | High | Open |
| MED-RISK-012 | Production cryptographic migration pending | Strategic | Open |
| MED-RISK-013 | Rate limiter client capacity exhaustion | Medium | Open |
| MED-RISK-014 | Preflight bypasses inner resource controls | Medium | Open |
| MED-RISK-015 | Local Git hooks can be bypassed by repository writers | Medium | Open |
| MED-RISK-016 | Runtime enforcement of AI permissions remains unverified | High | Open |

All production-blocking risks must be resolved or
formally evaluated before commercial deployment.

## 7. Verification Evidence Register

| Evidence ID | Verification | Result |
| --- | --- | --- |
| MED-EVD-001 | Initial dependency compatibility check | Reported pass |
| MED-EVD-002 | Initial dependency vulnerability audit | Reported pass |
| MED-EVD-003 | Configuration validation checks | Reported pass |
| MED-EVD-004 | HTTP security header verification | Reported pass |
| MED-EVD-005 | Privacy-safe logging verification | Reported pass |
| MED-EVD-006 | Secure exception integration verification | Reported pass |
| MED-EVD-007 | Network security negative-path testing | Reported pass |
| MED-EVD-008 | Resource configuration verification | Reported pass |
| MED-EVD-009 | Request body limit verification | Reported pass |
| MED-EVD-010 | Concurrency protection verification | Reported pass |
| MED-EVD-011 | Request deadline verification | Reported pass |
| MED-EVD-012 | Rate-limit engine verification | Reported pass |
| MED-EVD-013 | Client identity verification | Reported pass |
| MED-EVD-014 | Rate-limit integration verification | Reported pass |
| MED-EVD-015 | Localhost network security verification | Reported pass |
| MED-EVD-016 | Operational logs and graceful shutdown | Reported pass |

Permanent test paths, execution dates, tool versions,
commit identifiers and retained reports must be added
as the automated verification framework is implemented.

## 8. Inventory Maintenance Policy

- Assign a unique ID to each new security control.
- Update implementation status when source code changes.
- Update verification status only after relevant tests pass.
- Record verification evidence and known limitations.
- Reassess risks before production releases.
- Review dependency vulnerabilities regularly.
- Never include credentials or private cryptographic keys.
- Do not treat planned controls as implemented features.

## 9. Release Restrictions

The current inventory describes a local MVP foundation.

It does not establish OWASP certification, legal
compliance or complete production security.

Real patient information remains prohibited until
required controls and approvals are established.

<!-- MED-SEC-FOUNDATION:BEGIN -->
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
<!-- MED-SEC-FOUNDATION:END -->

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

## AI Security Requirements Extension

Milestone: MED-TASK-004.02

The existing 56 security control identifiers remain applicable.

The AI security extension establishes:

- 22 AI-specific threat identifiers.
- 22 corresponding security acceptance requirements.
- Complete one-to-one threat-to-acceptance mapping.
- Data governance and privacy requirements.
- Source authorization and acquisition requirements.
- Security verification and release-blocking criteria.

All AI-specific acceptance requirements remain `PLANNED` at their full
operational scope. Structural traceability validation passed.

### MED-TASK-004.03 implementation progress

The typed knowledge foundation adds a regression-verified source authorization
evaluator, classification and structural lifecycle gates, and source
governance completeness checks. This is domain evidence for
`MED-AI-AC-001` and supports portions of `MED-SEC-030`, `MED-SEC-045` and
`MED-SEC-046`. Their inventory status still reflects broader operational
requirements. Source and document metadata, fingerprints, and review owner and
freshness policy representation are structural. Cross-record integrity and
trusted review evidence remain outstanding.

The evaluator does not establish authentication (`MED-SEC-028`), database RLS
(`MED-SEC-031`), safe ingestion (`MED-SEC-042`) or retention and deletion
(`MED-SEC-055`). For the applicable acceptance criteria and deferred runtime
enforcement, see the [AI security reconciliation](ai-security-acceptance-criteria.md#knowledge-foundation-reconciliation).
The [owner-reported regression checkpoint](../STATUS.md#knowledge-foundation-verification)
is recorded separately from the managed backend evidence sections above.

### Related engineering evidence

Automated targeted CI was established through PR #1.
Required status-check configuration is owner-confirmed.
Negative enforcement testing remains outstanding.

An SBOM document and verification runbook exist.
Ongoing SBOM maintenance and commercial license clearance
remain applicable requirements.

These records do not independently establish complete
verification of MED-SEC-052 or MED-SEC-056.

### References

- docs/security/data-governance-policy.md
- docs/security/source-authorization-policy.md
- docs/security/ai-threat-model.md
- docs/security/ai-security-acceptance-criteria.md
- docs/security/software-bill-of-materials.md
- docs/runbooks/sbom-verification.md
- docs/engineering/version-control-and-ci.md
