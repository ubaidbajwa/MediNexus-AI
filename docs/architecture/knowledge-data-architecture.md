# MediNexus AI - Knowledge Data Architecture

## Document control

- Task: MED-TASK-004.01
- Version: 1.0
- Status: Accepted architecture baseline
- Implementation status: Typed knowledge foundation implemented and regression-verified. Runtime enforcement remains pending.
- Initial demonstration hospital: Ittefaq Hospital, Lahore
- Decision authority: Project owner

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

These are architecture targets. The subset implemented in MED-TASK-004.03
is recorded below.

## Implemented knowledge foundation

- Shared string enums and frozen tenant and facility identity contracts
  represent exact organization and facility scope.
- Frozen source registry and authorization contracts represent source
  identity, status, exact permissions, evidence references, and grant,
  expiry, revocation and review timestamps.
- Document and version contracts represent document and source identifiers,
  tenant scope, classification, declared format, acquisition timestamp,
  and raw and optional normalized fingerprint metadata. A fingerprint
  validates the shape of a SHA-256 digest and byte count.
- The classification gate permits public and synthetic classifications to
  proceed to other gates. The lifecycle gate enforces structural transitions
  independently of authorization or publication approval.
- Governance validation requires a review owner ID and a source-specific
  freshness policy for completeness. The review interval and maximum content
  age are separate policy values. An incomplete registry record can be
  represented but cannot pass the authorization evaluator.
- Deterministic synthetic unit and cross-contract integration checks cover
  the foundation. Results are recorded in the
  [verification checkpoint](../STATUS.md#knowledge-foundation-verification).

### Source authorization evaluator

`evaluate_source_authorization` fails closed on invalid inputs and missing
authorization. It revalidates security-sensitive model fields, including
nested scopes, and requires exact source ID, tenant and facility matches.
An organization-scoped record has no facility ID and grants no implicit
facility inheritance.

Classification eligibility and governance completeness are independent
gates. Authorization must be approved with valid approval metadata.
Revoked records or approved records containing revocation metadata are
denied. Timezone-aware timestamps are compared as UTC instants. The grant
boundary is inclusive, expiry when supplied is exclusive, and the current
governance review must be present, valid, and younger than the configured
review interval. The review deadline is exclusive. The evaluator uses the
supplied evaluation time and has no implicit system clock dependency.

The evaluator checks one exact permission and returns an immutable decision
with a deterministic internal reason code. Callers must independently check
every permission required by a multi-permission operation and keep internal
reasons away from untrusted callers. Callers must provide current
authoritative records, trusted scope, verified review evidence and a
trusted evaluation time. Authentication, facility ownership, reviewer
identity and authority, database authorization and immediate revocation
propagation require separate enforcement.

Content age does not extend authorization validity or substitute for a current
governance review. Stale content alone does not block authorized reacquisition
intended to refresh it. Publication and retrieval must separately enforce
content freshness and the applicable release requirements.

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

The [source authorization policy](../security/source-authorization-policy.md)
defines the acquisition requirements. Runtime destination validation and
transport and processing controls remain pending.

### Candidate administrative sources for the MVP

This planning map describes candidate source types. Ittefaq Hospital, Lahore
remains the proposed first hospital. Participation, access, acquisition and
reuse rights have not been confirmed. Initial fixtures use invented content
and identities. No real source was consulted to produce this map.

For every candidate, keep a source identifier, tenant and facility scope,
classification, official URL or document reference, authority and permission
evidence, review owner and freshness policy. Carry document and version IDs,
language, verification or effective dates, applicable fingerprints and page
or section anchors when available. Fields beyond the existing contracts are
planning requirements for later ingestion or publication layers.

Before any real use, verify the authoritative source and independently check
each applicable permission, including access, acquisition, storage,
extraction, indexing and display. External processing and commercial use
require separate applicable rights. The column below adds category-specific
checks. Shared authorization requirements still apply to every row.

| Administrative category | Candidate source and format | Additional metadata | Category-specific authorization | Freshness trigger | Extraction | Privacy risk and synthetic suitability |
|---|---|---|---|---|---|---|
| Hospital overview | Official about page, HTML or brochure PDF | Facility, public name, overview section | Confirm institutional publisher and brochure reuse rights | Rebrand, relocation or facility change | DOM text or native PDF text | Omit staff biographies and images. High suitability for fictional overview text. |
| Departments and specialties | Official directory, HTML or PDF | Department, specialty, facility, service status | Confirm directory owner and approved public scope | Opening, closure or renaming | DOM lists or PDF tables | Omit internal rosters. High suitability for a fictional directory. |
| Doctor information | Official public clinician directory, HTML or PDF | Public display name, specialty, facility, listing status | Confirm permission to index and display the specifically published attributes | Joining, departure or reassignment | Profile cards or native PDF tables | Exclude personal contacts, IDs and private roster details. High suitability with invented names. |
| OPD schedules | Official schedule page, announcement, PDF or poster image | Facility, clinic, day, time zone, exception and effective date | Confirm schedule authority and permission to display | Timetable, holiday or cancellation change | HTML table, native PDF or OCR with row checks | Exclude appointment lists and staff-only rosters. High suitability for printed fixture tables. |
| Hospital services | Official service page or brochure, HTML or PDF | Service, facility, availability and audience | Confirm approved service descriptions and reuse scope | Service availability or eligibility change | DOM sections or native PDF text | Omit case examples and patient images. High suitability for invented service descriptions. |
| Diagnostic facilities | Official laboratory or imaging directory, HTML or PDF | Modality, facility and published hours | Confirm service directory authority. Exclude report and results portals | Equipment, availability or hours change | DOM lists or PDF tables | Exclude orders and test results. High suitability for a fictional modality list. |
| Contact information | Official contact page or notice, HTML, PDF or image | Channel, department, facility, purpose and verified date | Confirm institutional contact ownership and approved display, especially emergency contacts | Number, routing or hours change | DOM fields, native PDF or OCR, followed by human verification | Use no private numbers. High suitability with clearly fictional non-routable placeholders. |
| Patient administrative FAQs | Official FAQ or patient guide, HTML or PDF | Question, answer, topic and audience | Confirm approved administrative wording and citation rights | Process or official answer change | Heading and answer pairs or native PDF text | Exclude submitted questions, patient details and clinical advice. High suitability for generated FAQs. |
| Appointment procedures | Official instructions page or leaflet, HTML or PDF | Department, channel, hours, steps and eligibility | Confirm public instructions. Portal access and booking are separate activities | Booking channel, steps or hours change | DOM or PDF reading order | Exclude booking records and account details. High suitability for fictional instructions. |
| Hospital policies and patient instructions | Approved public policy, guide or notice, HTML, PDF or scan | Policy version, audience, effective date and section or page | Confirm approved edition, public distribution and reuse rights | Revision, withdrawal or supersession | Native PDF or OCR with page anchors and review | Exclude internal policies and filled forms. High suitability for fabricated policy notices. |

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

The stage groups below follow the existing knowledge lifecycle. They identify
where each requirement applies. Milestone IDs and owners have not been
assigned here.

| Existing stage or boundary | Deferred enforcement |
|---|---|
| Source identity and authorization before acquisition | Authenticate callers, resolve authoritative tenant and facility ownership, load current authoritative source and authorization records, and verify reviewer identity, authority and evidence against trusted records. Hospital source authorization remains outstanding. |
| Acquisition and extraction | Validate source URLs and actual destinations, prevent SSRF and DNS rebinding, enforce secure acquisition and extraction, and screen for private data before persistent storage. |
| Provenance and versioned records | Enforce source-to-document and document-to-version relationships, cross-record tenant scope and classification consistency, and fingerprint verification against acquired bytes. |
| Persistence and tenant isolation | Enforce database-level isolation and row-level security, with tenant boundaries across storage, caches and indexes. |
| Staging, review, publication and retrieval | Enforce applicable content freshness, publication and release authorization, retrieval-time authorization, and tenant isolation through the serving path. |
| Revalidation, retirement and rollback | Propagate revocation, invalidate caches and indexes, prevent rollback from restoring ineligible information, and enforce retention and deletion. |

The current contracts lack a trusted review-event link between evidence,
the actual reviewer and the responsible review owner. Cross-record
integrity and reviewer ownership or authority must be established by
future trusted services or dedicated validators. Operational verification,
commercial and legal review, regulatory compliance and production readiness
remain outside the verified foundation scope.

## References

- docs/01-product-discovery.md
- docs/02-product-requirements.md
- docs/03-engineering-standards.md
- docs/adr/ADR-002-technology-and-cost-strategy.md
- docs/architecture/security-architecture.md
- docs/security/ai-development-guardrails.md
