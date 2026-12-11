# ADR-003: Post-Quantum Security and Crypto-Agility

## Status

Accepted architecture decision.
Implementation pending.

## Context

MediNexus AI is a healthcare administrative intelligence
platform intended for future commercial hospital deployment.

Healthcare information may remain sensitive for extended
periods. Emerging quantum computing capabilities introduce
long-term risks to conventional public-key cryptography.

Harvest-now-decrypt-later threats must be considered
within the platform security architecture.

## Decision

- Adopt crypto-agility as an architecture requirement.
- Follow standardized NIST cryptographic algorithms.
- Prefer hybrid post-quantum TLS where supported.
- Evaluate X25519MLKEM768 during deployment.
- Maintain a Cryptographic Bill of Materials.
- Use maintained cryptographic libraries.
- Separate transport security from application business logic.
- Evaluate Cloudflare and supported TLS gateways.
- Verify browser, edge, origin and database connections separately.
- Preserve zero-cost MVP development.

## Implementation Plan

### Phase 1 - Architecture Foundation

- Define cryptography policy.
- Establish crypto-agility requirements.
- Document security boundaries.
- Maintain cryptographic inventory.

### Phase 2 - Deployment Engineering

- Configure authenticated HTTPS.
- Evaluate supported hybrid post-quantum TLS.
- Configure secure origin connectivity.
- Validate certificate and key management.

### Phase 3 - Verification

- Verify negotiated cryptographic parameters.
- Benchmark latency and resource usage.
- Test compatibility and downgrade behavior.
- Record security verification evidence.

### Phase 4 - Commercial Readiness

- Review institutional security requirements.
- Establish production key rotation procedures.
- Complete cryptographic migration risk assessment.
- Obtain authorization before processing patient data.

## Alternatives Considered

### Custom Cryptographic Implementation

Rejected due to unnecessary security and maintenance risks.

### Immediate Full Post-Quantum Migration

Deferred because production infrastructure, client
compatibility and cryptographic dependencies require
evaluation.

### No Post-Quantum Planning

Rejected because long-term healthcare confidentiality
and future migration requirements should be considered
during architecture design.

## Consequences

Positive:

- Improved cryptographic migration readiness.
- Better visibility of security dependencies.
- Reduced architectural migration complexity.
- Stronger long-term security planning.

Trade-offs:

- Additional verification requirements.
- Potential handshake and bandwidth overhead.
- Client and infrastructure compatibility constraints.
- Possible future infrastructure expenses.

## Constraints

- No paid services without explicit approval.
- No experimental cryptography with real patient data.
- No custom encryption algorithms.
- No unverified production security claims.

## Current Implementation Status

Architecture policy accepted.

Actual post-quantum TLS, cryptographic inventory automation,
production key management and performance benchmarks
remain pending.

## Related Documentation

- ../security/security-baseline.md
- ../security/cryptography-policy.md
- ADR-002-technology-and-cost-strategy.md
