# MediNexus AI

> Hospital Patient Access and Administrative Intelligence Platform

## Project Overview

MediNexus AI is a privacy-conscious, cost-efficient,
and scalable AI platform designed to improve patient
access to hospital administrative information.

## Development Status

- Version: 0.1.0
- Stage: Early MVP Development
- Initial demonstration: Ittefaq Hospital, Lahore
- Business model: Multi-tenant B2B SaaS

## Planned Core Capabilities

- Retrieval-Augmented Generation (RAG)
- Optical Character Recognition (OCR)
- Document-to-Action Intelligence
- Hybrid Knowledge Retrieval
- Intelligent Query Routing
- Evidence-Gated Generation
- Deterministic Pricing Calculations
- Multilingual Patient Assistance
- Hospital Knowledge Gap Detection

## Engineering Architecture

- Cookiecutter Data Science V2-inspired structure
- Modular monolith architecture
- Python src package layout
- API-first development
- Provider-independent AI components
- Privacy and security by design

## Development Stack

- Python 3.12.16
- uv dependency management
- FastAPI backend
- Pydantic data validation
- Pydantic Settings configuration
- Next.js frontend
- TypeScript
- Tailwind CSS
- Supabase PostgreSQL and pgvector
- Google Colab Free for compute-intensive experiments
- Open-source AI and OCR models
- Ruff
- Pytest
- Git and GitHub

## Development Cost Policy

- Zero additional monetary cost during MVP development.
- Prefer open-source technologies and free-tier services.
- Do not enable paid APIs or infrastructure without approval.
- Use Google Colab for approved compute-intensive experiments.
- Google Colab must not serve as the production backend.
- Never upload real patient records to experimental environments.
- Measure resource consumption and future deployment costs.

## Repository Structure

| Directory | Responsibility |
|-----------|----------------|
| src/ | Production application code |
| data/ | Development data lifecycle |
| notebooks/ | Research and experimentation |
| models/ | Model artifacts |
| evaluations/ | AI quality and benchmarking |
| tests/ | Automated software testing |
| configs/ | Application configurations |
| docs/ | Engineering documentation |
| scripts/ | Development automation |
| reports/ | Analysis and experiment reports |
| .github/ | CI/CD automation |

## Security and Privacy

- Real patient records are prohibited during MVP development.
- Secrets and credentials must never be committed.
- Only permitted public and synthetic data may be used.
- Tenant isolation is a mandatory production requirement.
- Clinical diagnosis and treatment advice are out of scope.

## Disclaimer

MediNexus AI is an independent development project.
It is not affiliated with or endorsed by Ittefaq Hospital.

The current MVP is not approved for clinical use or
processing real patient information.

## License

Commercial licensing policy is pending.
No open-source license has been granted.


## Advanced Security Architecture

MediNexus AI adopts a defense-in-depth security strategy.

### Application and AI Security

- OWASP Top 10:2025
- OWASP API Security Top 10
- OWASP GenAI Security
- OWASP ASVS
- STRIDE threat modeling
- Secure-by-default architecture
- Privacy-by-design engineering
- Least-privilege access
- Automated security verification

### Post-Quantum Security Strategy

- Crypto-agile architecture
- NIST-standardized post-quantum cryptography
- Planned hybrid post-quantum TLS 1.3
- Cryptographic Bill of Materials (CBOM)
- Controlled cryptographic migration
- No custom cryptographic algorithms
- Protection against harvest-now-decrypt-later risks

### Implementation Status

Post-quantum cryptography is a planned deployment capability.
It is not yet implemented or verified.

All cryptographic controls must be tested before production use.
No claim of complete quantum resistance or OWASP compliance
is made without supporting evidence.

### Cost Governance

Prefer maintained open-source security technologies and
free-tier infrastructure. Paid services require explicit approval.

## Backend Security Implementation Status

The MediNexus AI backend implements a layered HTTP security
and resource protection architecture.

### Implemented Security Controls

- Immutable and validated application configuration.
- Server-generated request identifiers.
- Privacy-conscious structured JSON logging.
- Centralized exception handling.
- Standardized application error responses.
- HTTP security response headers.
- Explicit trusted hostname validation.
- Restricted cross-origin resource sharing.
- Bounded HTTP request body buffering.
- Cooperative request deadline enforcement.
- Per-worker concurrency protection.
- Bounded sliding-window rate limiting.
- HMAC-SHA256 client identity pseudonymization.
- Secure localhost Uvicorn startup configuration.

### Active Resource Protection Defaults

| Control | Default |
| --- | --- |
| Maximum HTTP request body | 12 MiB |
| Request deadline | 30 seconds |
| Concurrent requests per worker | 20 |
| Per-client request quota | 60 requests |
| Rolling rate limit window | 60 seconds |
| Maximum tracked clients per worker | 10000 |
| Development workers | 1 |

### Verification Status

The implemented HTTP security foundation has passed
isolated ASGI and integration verification.

Localhost Uvicorn verification has also confirmed:

- HTTP security headers and request identification.
- Trusted hostname and CORS enforcement.
- HTTP 413 oversized request rejection.
- HTTP 429 rate-limit enforcement.
- Forwarded identity header spoofing protection.
- Structured operational logging on tested request paths.
- Application startup and graceful shutdown.

Live network timeout and concurrency tests remain pending.

### Secure Development Startup

From the project root in Windows PowerShell:

    .\scripts\start-dev.ps1

The development server listens on:

    http://127.0.0.1:8000

Use permitted public or synthetic information only.

### Known Limitations

- Rate limits are in-memory and per-worker.
- IP-based quotas are not authenticated user or tenant quotas.
- Cooperative timeouts cannot guarantee termination of CPU-bound work.
- Some framework-level rejections return plain-text responses.
- Server-level errors may bypass application security middleware.
- Uvicorn internal exception logging requires further privacy hardening.
- Permanent automated regression tests remain pending.

### Planned Production Security Controls

- Authentication and role-based authorization.
- Hospital tenant isolation and database access policies.
- Secure document ingestion and OCR resource budgets.
- RAG and LLM security controls.
- Distributed rate limiting and tenant-specific quotas.
- Production TLS and hybrid post-quantum readiness.
- Cryptographic inventory and production key management.
- Security monitoring, incident response and recovery.

The current implementation is a local development security
foundation, not a production-certified healthcare system.

Real patient information must not be processed until the
required privacy, security and institutional approvals exist.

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
