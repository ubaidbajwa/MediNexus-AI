# MediNexus AI - Knowledge Data Architecture

## Document control

- Task: MED-TASK-004.01
- Version: 1.0
- Status: Accepted architecture baseline
- Implementation status: Planned
- Initial demonstration hospital: Ittefaq Hospital, Lahore
- Decision authority: Human project owner

## Purpose

Establish a secure, maintainable and commercially reusable
hospital knowledge architecture.

The product is an administrative intelligence platform,
not a clinical diagnosis or treatment system.

## Product alignment

Preserve all mandatory MVP capabilities defined in
docs/02-product-requirements.md.

Document-to-Action Intelligence remains the flagship feature.

## Architectural principles

- Modular monolith before distributed services.
- Multi-tenant foundation from the first data contracts.
- Public or explicitly authorized information only.
- Synthetic data for development and security testing.
- Provider-independent AI interfaces.
- Evidence-gated responses.
- Free-first development with commercial cost evaluation.
- Thin end-to-end implementation before feature expansion.

## Knowledge lifecycle

1. Discover potential sources.
2. Verify source identity and authorization.
3. Approve acquisition scope.
4. Acquire bounded source content.
5. Screen content before durable storage.
6. Record provenance and raw content integrity.
7. Extract HTML, PDF or OCR content.
8. Normalize and deduplicate.
9. Validate privacy, quality and source consistency.
10. Quarantine failed or suspicious content.
11. Create versioned documents and structured facts.
12. Prepare chunks and retrieval representations.
13. Build a staging knowledge release.
14. Perform human review and automated evaluation.
15. Promote an approved release atomically.
16. Monitor freshness and source changes.
17. Revalidate, supersede, retire or roll back releases.
18. Perform authorized retention and deletion operations.

Unreviewed content must not become published knowledge.

## Logical data entities

- tenants
- facilities
- sources
- source_permissions
- documents
- document_versions
- document_chunks
- operational_facts
- ingestion_runs
- knowledge_releases
- evaluation_cases

These entities are logical design targets, not implemented
database tables.

## Identity and tenant isolation

Use tenant_id for the customer organization and facility_id
where individual hospital branches require identification.

Every tenant-owned record must have enforceable ownership.

Tenant context must be resolved through trusted server-side
authorization, not arbitrary client-supplied identifiers.

Enforce tenant isolation in retrieval, database policies,
storage, caches, logs and evaluation artifacts.

Use a second synthetic tenant for isolation testing.

Database roles used for ordinary retrieval must not bypass
tenant access policies.

## Metadata contracts

Source metadata:

- Stable source identifier
- Tenant and applicable facility identity
- Canonical source URL or document reference
- Source type and authority
- Authorization scope and evidence reference
- Permission expiry and revocation status
- Freshness policy and review owner

Document metadata:

- Stable document identifier
- Source identifier
- Title and category
- Language and script
- Sensitivity classification
- Lifecycle status

Version metadata:

- Document version identifier
- Raw content SHA-256
- Normalized content SHA-256
- Acquisition timestamp
- Last verified timestamp
- Last changed timestamp
- Effective date and review deadline
- HTTP response metadata where applicable
- Extraction method and version
- Processing lineage
- Privacy validation result
- Review status
- Superseded version reference

Chunk metadata:

- Chunk identifier and document version
- Section or page citation anchor
- Chunking strategy version
- Embedding model and version
- Language and script

Exact fields and validation rules will be established
during MED-TASK-004.03.

## Data classification

- Public: permitted only within approved source scope.
- Synthetic: permitted for development and evaluation.
- Internal: excluded from initial MVP unless separately approved.
- Confidential: prohibited in current development.
- Restricted patient information: prohibited.

Public availability does not establish commercial reuse rights.

## Snapshot and integrity policy

Preserve source snapshots without in-place modification.

Use content hashes to establish integrity and detect changes.

Retention, permission revocation and authorized deletion
requirements take precedence over snapshot preservation.

Maintain traceability between published answers, source
versions and knowledge releases without retaining unnecessary
personal information.

## Freshness and publication

Assign source-specific freshness policies.

Track verification time separately from change time.

High-risk operational facts require explicit review.

Expired, withdrawn, conflicting or unauthorized information
must be excluded from applicable published answers.

Failed acquisition or empty extraction must not silently
overwrite an accepted knowledge release.

Rollback must never reactivate revoked, expired or prohibited
information.

## Acquisition security

- Approved source and domain allowlists.
- SSRF and unsafe redirect protection.
- Network timeout and response size limits.
- Crawl rate limits and bounded retries.
- File type and content validation.
- Low-privilege document processing.
- Privacy screening and quarantine.
- Untrusted-content handling.
- No access to private portals or patient databases.

Detailed controls will be defined in MED-TASK-004.02.

## Storage boundaries

Reuse the existing repository data layout.

Raw, intermediate and processed datasets must not be committed
to Git contrary to existing repository security policies.

Production schemas, approved configuration, documentation
and safe synthetic fixtures may be version controlled.

No confidential data or credentials may be uploaded to
external AI services or Google Colab.

## Implementation strategy

First implement a small end-to-end knowledge pipeline using
synthetic or explicitly authorized sources.

Use local typed Python modules before introducing production
database integrations or additional infrastructure.

Defer orchestration platforms and distributed processing
until measurable requirements justify them.

## Outstanding requirements

- Hospital source authorization
- Data governance policy
- AI-specific threat model
- Formal metadata contracts
- Retention and deletion rules
- Knowledge release implementation
- Tenant isolation verification
- Commercial and legal review

This document records design intent. It does not establish
implementation, regulatory compliance or production readiness.

## References

- docs/01-product-discovery.md
- docs/02-product-requirements.md
- docs/03-engineering-standards.md
- docs/adr/ADR-002-technology-and-cost-strategy.md
- docs/architecture/security-architecture.md
- docs/security/ai-development-guardrails.md
