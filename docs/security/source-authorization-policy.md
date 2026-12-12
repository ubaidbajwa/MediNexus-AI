# MediNexus AI - Source Authorization and Secure Acquisition Policy

## Document control

- Task: MED-TASK-004.02C
- Version: 1.0
- Status: Accepted development policy
- Technical enforcement: Pending implementation
- Policy owner: Project engineering

## Purpose

Establish authorization, security and accountability
requirements for hospital knowledge acquisition.

No source may enter the knowledge pipeline solely because
its content is publicly accessible.

## Source categories

- Official hospital websites.
- Authorized public hospital documents.
- Approved institutional announcements.
- Explicitly authorized institutional information.
- Synthetic development fixtures.

Non-public institutional information and real patient
records remain excluded from current development.

## Source registry

Maintain an approved source registry with:

- Stable source identifier.
- Tenant and applicable facility identity.
- Canonical URL or document reference.
- Source type and authority.
- Authorization status.
- Permitted acquisition and processing scope.
- Authorization evidence reference.
- Authorization grant and expiry information.
- Revocation status.
- Review owner and freshness requirements.

Exact metadata contracts will be established in
MED-TASK-004.03.

## Authorization states

PENDING:
Source identified but acquisition not approved.

APPROVED:
Acquisition permitted within documented scope.

REJECTED:
Source must not be acquired or published.

EXPIRED:
Previous authorization is no longer valid.

REVOKED:
Authorization withdrawn.

Unknown authorization states must fail closed.

Approval must be checked before acquisition, processing
and publication, including repeated acquisition jobs.

## Permission scope

Source authorization must distinguish applicable rights:

- Access.
- Automated acquisition.
- Local storage.
- Text extraction and transformation.
- Indexing and embedding.
- Display and citation.
- External provider processing.
- Commercial use.

Authorization for one operation does not automatically
authorize other operations.

## Initial demonstration hospital

Ittefaq Hospital, Lahore, is the selected demonstration
hospital.

Hospital partnership, endorsement, acquisition permission
and commercial reuse rights have not been established.

Use synthetic sources until the applicable real-source
authorization requirements are satisfied.

Public source discovery must respect access restrictions.

## Website acquisition requirements

Before automated acquisition:

- Establish the approved source scope.
- Review applicable website terms.
- Evaluate robots.txt restrictions.
- Verify permitted access and reuse conditions.
- Establish bounded crawl rates.
- Document acquisition responsibilities.

Crawler directives do not establish copyright licenses
or commercial reuse authorization.

Never bypass authentication, access restrictions,
CAPTCHA challenges or prohibited crawling boundaries.

## Network security

The acquisition engine must implement:

- Approved destination allowlists.
- HTTP and HTTPS scheme restrictions.
- Production HTTPS and certificate validation.
- Canonical URL validation.
- SSRF protection.
- DNS resolution and destination validation.
- Unsafe redirect rejection.
- Private and reserved network address restrictions.
- Connection and response deadlines.
- Bounded response sizes.
- Bounded retries and crawl depth.

Validate every redirect and actual connection destination.

Protect against DNS rebinding and URL parsing ambiguities.

User-supplied URLs must not automatically authorize
outbound network requests.

Synthetic network fixtures must be isolated from
production acquisition permissions.

## Document acquisition security

Apply appropriate controls for:

- File extension and signature validation.
- Supported content types.
- Maximum file and document sizes.
- PDF page limits.
- Image pixel limits.
- Decompression protection.
- Low-privilege processing.
- Temporary file protection.
- Processing deadlines.
- Malicious content rejection.

Reuse existing document resource policies.

Configured resource limits must not be represented as
enforced until the processing engines implement and
verify those controls.

## Acquisition provenance

Record applicable acquisition metadata:

- Source identifier.
- Acquisition timestamp.
- Canonical source reference.
- HTTP response status.
- Approved response metadata.
- Raw content SHA-256.
- Acquisition implementation version.
- Authorization evidence reference.
- Acquisition result and sanitized failure reason.

Never retain authentication headers, cookies,
credentials or unnecessary sensitive response metadata.

## Content trust

Treat all acquired content as untrusted input.

Website text, embedded instructions, documents,
OCR output and metadata must not grant execution
or administrative permissions.

Acquired content must pass applicable privacy,
integrity and quality validation before publication.

## Freshness and change detection

Track source verification separately from content changes.

Use applicable conditional HTTP requests and normalized
content hashes to identify changes.

Material changes to hospital contacts, pricing,
schedules and emergency information require review.

Acquisition failures must not silently replace an
accepted knowledge release with incomplete content.

Expired or unverified critical information must not
be presented as current verified information.

## Permission revocation

When source authorization expires or is revoked:

- Block subsequent acquisition.
- Prevent new publication.
- Exclude affected knowledge from retrieval.
- Invalidate applicable caches and indexes.
- Apply authorized retention and deletion procedures.
- Prevent rollback from restoring revoked information.

Record the disposition without exposing sensitive data.

## Failure handling

Acquisition must fail securely when:

- Authorization is missing or invalid.
- Destination validation fails.
- Content exceeds approved resource limits.
- Unexpected file types are detected.
- Privacy validation fails.
- Source integrity cannot be established.

Record sanitized failure information.

Do not retry indefinitely or bypass security controls
to complete an acquisition job.

## Verification requirements

Applicable implementations require synthetic tests for:

- Missing and expired authorization.
- Revoked source access.
- Unauthorized operation scope.
- Invalid URLs and prohibited schemes.
- SSRF and unsafe redirects.
- DNS rebinding protection.
- Resource exhaustion.
- Unsupported and malicious file content.
- Privacy validation failures.
- Source integrity and provenance.
- Stale information handling.
- Publication and rollback restrictions.

## Commercial release requirements

Before commercial deployment establish:

- Appropriate hospital authorization.
- Source acquisition and reuse rights.
- Applicable legal and contractual requirements.
- Approved external processing arrangements.
- Source maintenance responsibilities.
- Permission withdrawal and takedown procedures.

This policy does not establish legal clearance,
technical enforcement or production readiness.

## References

- docs/security/data-governance-policy.md
- docs/security/security-baseline.md
- docs/security/security-control-inventory.md
- docs/architecture/knowledge-data-architecture.md
- docs/architecture/rag-architecture-strategy.md
- docs/product/commercial-product-strategy.md
- docs/adr/ADR-004-knowledge-architecture-strategy.md
