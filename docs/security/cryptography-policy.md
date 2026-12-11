# MediNexus AI - Cryptography and Crypto-Agility Policy

Version: 1.0
Status: Accepted engineering policy
Implementation: Phased
Classification: Internal engineering documentation

## 1. Purpose

Protect hospital information against current and emerging
cryptographic threats while supporting controlled migration
to post-quantum cryptography.

## 2. Scope

This policy applies to:

- Frontend and backend communication
- API transport security
- Database connections
- Document processing and storage
- Authentication and digital signatures
- Backups and recovery systems
- External AI providers
- Software deployment and artifact verification

## 3. Mandatory Cryptographic Principles

- Never design custom cryptographic algorithms.
- Use standardized and maintained implementations.
- Use cryptographically secure random number generation.
- Never hardcode encryption keys or credentials.
- Never disable certificate verification.
- Prevent unauthorized cryptographic downgrade.
- Apply least-privilege access to key material.
- Separate cryptographic configuration from business logic.

## 4. Data in Transit

- Require HTTPS for production traffic.
- Prefer TLS 1.3.
- Validate server certificates and hostnames.
- Protect database and external service connections.
- Verify each network connection independently.
- Configure HSTS when HTTPS deployment is validated.
- Restrict direct access to production application origins.

Localhost HTTP is permitted for isolated development
using synthetic or permitted public information only.

## 5. Data at Rest

- Use maintained authenticated encryption implementations.
- Prefer AES-256-GCM where application encryption is required.
- Never reuse nonces with the same encryption key.
- Separate encryption keys from encrypted information.
- Protect backups and temporary document storage.
- Minimize sensitive information retention.

## 6. Authentication and Key Management

- Use established authentication libraries and providers.
- Use Argon2id if password hashing is managed internally.
- Maintain secure key generation and rotation procedures.
- Support credential revocation and replacement.
- Never log passwords, private keys or authentication tokens.
- Maintain documented recovery and incident procedures.

## 7. Post-Quantum Cryptography Strategy

Evaluate standardized algorithms:

- ML-KEM: NIST FIPS 203
- ML-DSA: NIST FIPS 204
- SLH-DSA: NIST FIPS 205

Prefer supported hybrid classical and post-quantum
TLS key establishment during deployment.

Evaluate X25519MLKEM768 where supported.

Post-quantum signatures require separate compatibility
and security evaluation.

Experimental implementations must not process
real patient information.

## 8. Crypto-Agility

- Maintain replaceable cryptographic components.
- Track algorithm and library dependencies.
- Support controlled migration and key rotation.
- Maintain versioned security configurations.
- Require security review before algorithm changes.
- Define explicit compatibility and fallback policies.

## 9. Cryptographic Bill of Materials

Maintain an inventory containing:

- Component identifier
- Algorithm and protocol
- Library and version
- Cryptographic purpose
- Key management mechanism
- Data sensitivity classification
- Post-quantum migration status
- Verification evidence
- Known limitations

Never include private keys or secret values in the inventory.

## 10. Verification Requirements

- Verify negotiated TLS parameters.
- Test certificate validation.
- Test cryptographic downgrade resistance.
- Benchmark latency and resource consumption.
- Test key rotation and recovery.
- Audit cryptographic dependencies.
- Record evidence before production release.

## 11. Cost Governance

- Prefer maintained open-source implementations.
- Prefer free development and testing resources.
- Paid infrastructure requires explicit approval.
- Cost restrictions must not justify insecure production design.

## 12. Current Status

Crypto-agility is an adopted architecture requirement.

Post-quantum transport, encryption at rest, production
key management and digital signature migration are not
yet implemented or verified.

No claim of complete quantum resistance is permitted.

## References

- https://csrc.nist.gov/pubs/fips/203/final
- https://csrc.nist.gov/pubs/fips/204/final
- https://csrc.nist.gov/pubs/fips/205/final
- https://cheatsheetseries.owasp.org/
