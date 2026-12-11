# MediNexus AI - Security Baseline

## Status

Mandatory engineering policy for MVP development.

## Security References

- OWASP Top 10:2025
- OWASP API Security Top 10
- OWASP GenAI Security
- OWASP Application Security Verification Standard
- STRIDE Threat Modeling

## Engineering Principles

- Secure by default
- Defense in depth
- Least privilege
- Explicit authorization
- Fail securely
- Privacy by design
- Minimum attack surface

## Mandatory Security Controls

- Strict input and configuration validation
- Secure authentication and authorization
- Hospital tenant isolation
- Parameterized database queries
- Dependency vulnerability scanning
- Automated secret scanning
- Secure file upload processing
- Privacy-conscious logging
- Rate limits and resource consumption limits
- Generic public error responses
- Controlled cross-origin access
- Prompt injection defenses
- AI tool permission enforcement
- Knowledge source integrity verification

## Healthcare Data Policy

- No real patient records during MVP development.
- No patient data in Git repositories.
- No patient records in Google Colab.
- No sensitive information in application logs.

## Cost Policy

Prefer free and open-source security tools.
Paid services require explicit approval.

## Release Policy

Security controls must be implemented and tested
before applicable features are released.

No claim of complete security or OWASP compliance
may be made without supporting verification.

## References

- https://top10.owasp.org/
- https://api-security.owasp.org/
- https://genai.owasp.org/
- https://owasp.org/www-project-application-security-verification-standard/

## Cryptographic Security and Crypto-Agility

### Mandatory Engineering Requirements

- Use standardized and maintained cryptographic implementations.
- Never implement custom encryption algorithms.
- Maintain an inventory of cryptographic dependencies.
- Support controlled algorithm and protocol migration.
- Protect encryption keys and authentication credentials.
- Require authenticated TLS for production network connections.
- Disable obsolete and insecure cryptographic protocols.
- Validate cryptographic configurations before release.
- Prevent silent downgrade of required security policies.

### Post-Quantum Migration Strategy

- Evaluate NIST FIPS 203 for key establishment.
- Evaluate NIST FIPS 204 for digital signatures.
- Evaluate NIST FIPS 205 for hash-based signatures.
- Prefer standardized hybrid post-quantum TLS where supported.
- Evaluate X25519MLKEM768 for secure transport.
- Verify browser-to-edge and edge-to-origin connections separately.
- Benchmark latency, compatibility and resource consumption.
- Assess harvest-now-decrypt-later threats.

### Cryptographic Inventory

Maintain a Cryptographic Bill of Materials covering:

- Cryptographic algorithms and protocols.
- Cryptographic libraries and versions.
- Certificates and key management mechanisms.
- Authentication and signing dependencies.
- External service cryptographic capabilities.
- Migration readiness and known limitations.

Never include secret key material in the inventory.

### Production Release Requirements

- Verify actual negotiated cryptographic parameters.
- Document unsupported clients and fallback behavior.
- Test certificate validation and key rotation.
- Review data retention and long-term confidentiality risks.
- Record cryptographic test evidence.
- Obtain institutional approval before processing patient data.

Post-quantum readiness does not replace authentication,
authorization, tenant isolation, secure coding or data privacy.

### Current Implementation Status

Crypto-agility requirements are adopted as engineering policy.
Post-quantum transport and signature implementations remain planned.

### Additional References

- https://csrc.nist.gov/pubs/fips/203/final
- https://csrc.nist.gov/pubs/fips/204/final
- https://csrc.nist.gov/pubs/fips/205/final
- https://cheatsheetseries.owasp.org/

## Implemented HTTP Security Baseline

Milestone: MED-TASK-003.08F.5E
Review date: 2026-12-05
Environment: Local development

### Middleware Execution Order

Incoming HTTP requests pass through the following layers:

1. Uvicorn server
2. Request context middleware
3. Request logging middleware
4. Security headers middleware
5. Trusted host middleware
6. CORS middleware
7. Rate-limit middleware
8. Concurrency limit middleware
9. Request timeout middleware
10. Request body limit middleware
11. FastAPI application and exception handlers

Response processing follows the applicable reverse path.

### Resource Consumption Protection

Related risk: OWASP API4 - Unrestricted Resource Consumption.

Implemented controls:

- Maximum HTTP request body: 12582912 bytes.
- Maximum concurrent requests: 20 per worker.
- Cooperative request deadline: 30 seconds.
- Sliding-window rate limit: 60 requests per 60 seconds.
- Maximum tracked clients: 10000 per worker.
- Bounded request timestamp and client storage.
- Expired rate-limit record cleanup.
- Immediate rejection when configured capacity is exhausted.

### Resource Rejection Responses

- HTTP 413: Request body exceeds configured limit.
- HTTP 429: Client request quota exceeded.
- HTTP 503: Concurrency or client tracking capacity exhausted.
- HTTP 504: Cooperative processing deadline exceeded before response start.

Retry-After is provided for applicable HTTP 429 and 503
responses.

### Client Identification and Privacy

- Use the server-supplied ASGI client address.
- Normalize supported IPv4 and IPv6 representations.
- Derive pseudonymous identifiers using HMAC-SHA256.
- Generate the HMAC secret using secure random bytes.
- Do not persist raw client IPs in the rate-limit store.
- Do not trust client-controlled identity headers directly.
- Disable Uvicorn proxy-header processing in local development.

Pseudonymous identifiers must not be treated as anonymous
information or authentication credentials.

### Secure Logging Requirements

Approved operational log fields include:

- UTC timestamp
- Logging severity
- Controlled event identifier
- Server-generated request identifier
- HTTP status code
- Processing duration

Raw patient information, request bodies, query parameters,
document contents, credentials and secret keys must not
be included in application operational logs.

Third-party and server exception logging require separate
configuration and verification.

### Development Server Controls

- Loopback binding: 127.0.0.1.
- Development port: 8000.
- Single Uvicorn worker.
- Proxy-header processing disabled.
- Default access logging disabled.
- Server identification header disabled.
- Keep-alive timeout: 5 seconds.
- Graceful shutdown timeout: 30 seconds.
- Server concurrency limit: 50.
- Connection backlog: 128.

### Verification Evidence

Developer-executed verification reported successful:

- Isolated middleware tests.
- Configuration validation tests.
- ASGI security integration tests.
- Resource protection integration tests.
- Fifteen localhost HTTP security checks.
- Operational logging review.
- Graceful application shutdown.

Permanent regression tests and retained test reports
remain pending.

### Known Security Gaps and Residual Risks

- Authentication and authorization are not implemented.
- Hospital tenant isolation is not implemented.
- Distributed rate limiting is not implemented.
- Shared IP addresses may share client quotas.
- IPv6 address rotation may reduce IP-based rate-limit effectiveness.
- Rate-limit records reset on application restart.
- Client tracking exhaustion may reject legitimate new clients.
- CORS preflight requests bypass inner resource controls.
- Invalid host requests bypass inner resource controls.
- Bounded body buffering introduces memory overhead.
- HTTP deadlines depend on cooperative cancellation.
- CPU-bound processing requires separate execution isolation.
- Server-generated errors may bypass application middleware.
- Live network timeout and concurrency verification remains pending.
- Internal Uvicorn exception logging requires privacy hardening.
- Production proxy trust and HTTP parsing controls require review.
- Production HTTPS and post-quantum TLS are not implemented.

### Planned AI and Document Resource Controls

Configured but not yet enforced by document or AI engines:

- Individual upload limit: 10 MiB.
- PDF page limit: 20 pages.
- Image pixel limit: 16000000.
- OCR processing timeout: 120 seconds.
- LLM processing timeout: 60 seconds.
- Concurrent OCR jobs: 1 per worker.
- Concurrent LLM jobs: 2 per worker.

Additional controls must address decompression bombs,
document validation, AI token budgets and tenant quotas.

### Release Restrictions

The current security baseline is suitable for continued
isolated MVP development using permitted public and
synthetic information.

Production deployment and real patient data processing
require additional security implementation, testing,
privacy assessment and institutional approval.

Successful development tests do not establish complete
OWASP compliance or production security certification.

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
