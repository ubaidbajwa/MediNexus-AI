# MediNexus AI - Security Architecture

Version: 1.0
Review date: 2026-12-05
Status: Local development security foundation
Milestone: MED-TASK-003.08F.5E

## 1. Purpose

Define the security architecture, trust boundaries,
resource protection controls and production security
requirements of MediNexus AI.

## 2. Security Design Principles

- Defense in depth.
- Secure by default.
- Least privilege.
- Privacy by design.
- Data minimization.
- Explicit trust boundaries.
- Fail securely.
- Crypto-agility.
- Bounded resource consumption.
- Evidence-based security verification.
- No custom cryptographic algorithms.

## 3. Security Framework Alignment

The engineering security strategy references:

- OWASP Top 10:2025.
- OWASP API Security Top 10:2023.
- OWASP GenAI Security.
- OWASP ASVS.
- STRIDE threat modeling.
- NIST post-quantum cryptography standards.

Framework alignment does not establish certification
or complete compliance.

## 4. Current Development Architecture

The backend runs locally using FastAPI and Uvicorn.

Development environment:

- Python 3.12.
- Loopback-only HTTP server.
- Single Uvicorn worker.
- Validated Pydantic configuration.
- No real patient information.
- No publicly exposed development service.

## 5. Implemented HTTP Security Boundary

Incoming HTTP middleware execution order:

1. Uvicorn server.
2. Request context middleware.
3. Request logging middleware.
4. Security headers middleware.
5. Trusted host middleware.
6. CORS middleware.
7. Rate-limit middleware.
8. Concurrency limit middleware.
9. Request timeout middleware.
10. Request body limit middleware.
11. FastAPI application and exception handlers.

Each request passes through the applicable security
layers before reaching application business logic.

Some middleware layers may terminate a request early.
Server-generated responses may bypass application controls.

## 6. Trust Boundaries

### TB-01: Client to Application

Implemented:

- Trusted hostname validation.
- Explicit CORS allowlists.
- Server-generated request identifiers.
- HTTP request size restrictions.
- Request quotas and concurrency restrictions.

Planned:

- Production HTTPS.
- Authentication and authorization.
- Session and token security.
- CSRF protection where applicable.

Client input and client-supplied identity headers
must not be trusted by default.

### TB-02: Production Edge to Application Origin

Status: Planned.

Requirements:

- Authenticated encrypted transport.
- Explicit trusted proxy configuration.
- Prevention of unauthorized direct origin access.
- Validation of forwarded client identity.
- Production traffic and connection limits.

### TB-03: Application to Database

Status: Planned.

Requirements:

- Encrypted database connections.
- Least-privilege database identities.
- Hospital tenant isolation.
- Row-level access policies.
- Parameterized database queries.
- Auditable data access.

### TB-04: Application to AI Providers

Status: Planned.

Requirements:

- Approved provider allowlists.
- Protected API credentials.
- Explicit processing and token budgets.
- Provider-specific timeouts.
- Data minimization and redaction.
- No unauthorized sensitive information transfer.

### TB-05: Document Processing Boundary

Status: Planned.

Requirements:

- File type and signature validation.
- File size and PDF page restrictions.
- Image pixel and decompression limits.
- Isolated OCR processing.
- Temporary storage protection.
- Controlled document retention and deletion.

### TB-06: RAG Knowledge Boundary

Status: Planned.

Requirements:

- Source provenance verification.
- Hospital-specific retrieval authorization.
- Knowledge base integrity.
- Prompt injection resistance.
- Untrusted retrieved content isolation.
- Controlled AI tool permissions.

## 7. Resource Protection

Implemented HTTP defaults:

- Maximum request body: 12 MiB.
- Cooperative request deadline: 30 seconds.
- Concurrent requests: 20 per worker.
- Rate limit: 60 requests per rolling 60 seconds.
- Maximum tracked clients: 10000 per worker.

Resource limit rejections:

- HTTP 413: Payload too large.
- HTTP 429: Request quota exhausted.
- HTTP 503: Capacity unavailable.
- HTTP 504: Processing deadline exceeded.

Document, OCR and LLM resource limits are configured
but not yet enforced by their respective engines.

## 8. Operational Security

Implemented:

- Structured JSON operational logs.
- Controlled event identifiers.
- Request correlation identifiers.
- HTTP status and duration tracking.
- Application lifecycle events.

Operational logs must not contain raw patient data,
request bodies, credentials or document contents.

Server exception logging and third-party logging
require additional privacy verification.

## 9. Cryptographic Security

The architecture adopts crypto-agility requirements.

Planned production controls:

- Authenticated TLS.
- Hybrid post-quantum TLS where supported.
- Cryptographic Bill of Materials.
- Secure production key management.
- Controlled key rotation and migration.
- Encryption at rest.

Post-quantum cryptography is not currently deployed.

## 10. Target Production Architecture

Logical components:

- Approved edge security gateway.
- Next.js frontend.
- Secure FastAPI backend.
- Authentication and authorization layer.
- Hospital tenant isolation layer.
- RAG knowledge retrieval engine.
- Isolated OCR and document processing.
- Controlled LLM provider integration.
- Protected PostgreSQL database.
- Security monitoring and incident response.

Cloudflare and Supabase remain proposed infrastructure
options subject to deployment security and cost review.

## 11. Known Architectural Limitations

- In-memory rate limiting is not distributed.
- Shared IP addresses may share request quotas.
- IP-based identity is not user authentication.
- Request deadlines rely on cooperative cancellation.
- Request buffering introduces memory overhead.
- CORS is not an authorization mechanism.
- Some preflight and host rejections bypass inner controls.
- Framework and server errors may use different responses.
- Live timeout and concurrency verification remains pending.
- Authentication and tenant isolation are not implemented.
- Production TLS and PQC are not implemented.

## 12. Verification and Release Policy

Implemented controls require automated regression tests.

Production release requires:

- Security threat assessment.
- Authentication and authorization verification.
- Tenant isolation verification.
- Infrastructure security review.
- Privacy and institutional approval.
- Incident response and recovery procedures.
- Recorded security verification evidence.

The current local MVP must not process real patient data.

## Related Documentation

- ../security/security-baseline.md
- ../security/cryptography-policy.md
- ../security/security-control-inventory.md
- ../adr/ADR-002-technology-and-cost-strategy.md
- ../adr/ADR-003-post-quantum-strategy.md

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
