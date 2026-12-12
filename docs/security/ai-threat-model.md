# MediNexus AI - AI Security Threat Model

## Document control

- Task: MED-TASK-004.02D
- Version: 1.0
- Status: Accepted development threat model
- Technical enforcement: Pending applicable implementation
- Owner: Project engineering

## Purpose

Identify security, privacy and answer-integrity risks
introduced by hospital knowledge acquisition, document
processing, retrieval and AI-assisted response generation.

Extend the existing security architecture without
duplicating or replacing established control identifiers.

## Scope

- Website and document acquisition.
- HTML, PDF and OCR processing.
- Source authorization and provenance.
- Knowledge storage and publication.
- Structured operational fact retrieval.
- Embeddings and vector retrieval.
- LLM integration and response generation.
- Document-to-Action Intelligence.
- Tenant authorization.
- Chatbot requests and operational logging.
- External model and processing providers.

Clinical diagnosis, treatment decisions and real patient
record processing remain outside the approved MVP scope.

## Threat modeling approach

Use STRIDE for security threat classification.

Extend the assessment with AI-specific risks involving
unsupported answers, stale knowledge, prompt injection,
privacy exposure and unsafe administrative responses.

Risk priorities are preliminary engineering assessments,
not formal audited risk ratings.

## Protected assets

- Tenant identities and authorization context.
- Source permission records.
- Approved hospital information.
- Structured operational facts.
- Document versions and source provenance.
- Published knowledge releases.
- Embeddings and retrieval indexes.
- Application credentials and configuration.
- User-submitted information.
- Evaluation datasets and verification evidence.
- Compute resources and operational budgets.

## Trust boundaries

TB-AI-01: External sources to acquisition engine.

TB-AI-02: Acquired content to document processing.

TB-AI-03: Processed content to staging knowledge storage.

TB-AI-04: Staging knowledge to published knowledge.

TB-AI-05: Application to tenant-specific retrieval.

TB-AI-06: Retrieved evidence to generation engine.

TB-AI-07: Application to external processing providers.

TB-AI-08: Generated response to chatbot interface.

TB-AI-09: User input to document and query processing.

These boundaries extend the existing security architecture.

All external content and user inputs remain untrusted.

## Threat register

| ID | Threat | Category | Priority |
|---|---|---|---|
| MED-AI-THR-001 | Unauthorized source acquisition | E | High |
| MED-AI-THR-002 | Source impersonation | S | High |
| MED-AI-THR-003 | SSRF and unsafe redirects | E/I | High |
| MED-AI-THR-004 | Malicious document processing | T/D/E | High |
| MED-AI-THR-005 | Sensitive information ingestion | I | High |
| MED-AI-THR-006 | Knowledge base poisoning | T | High |
| MED-AI-THR-007 | Unauthorized knowledge publication | E/R | High |
| MED-AI-THR-008 | Stale or revoked knowledge retrieval | Integrity | High |
| MED-AI-THR-009 | Cross-tenant information leakage | I/E | Critical |
| MED-AI-THR-010 | Direct prompt injection | T/E | High |
| MED-AI-THR-011 | Indirect prompt injection | T/E | High |
| MED-AI-THR-012 | Unsupported factual answers | Integrity | High |
| MED-AI-THR-013 | Incorrect or fabricated citations | Integrity | High |
| MED-AI-THR-014 | Incorrect pricing calculations | Integrity | High |
| MED-AI-THR-015 | Unsafe clinical advice | Safety | High |
| MED-AI-THR-016 | Incorrect emergency guidance | Safety | Critical |
| MED-AI-THR-017 | Sensitive conversation logging | I | High |
| MED-AI-THR-018 | Unauthorized external data transfer | I | High |
| MED-AI-THR-019 | Compute and inference exhaustion | D | High |
| MED-AI-THR-020 | Unauthorized tool execution | E | High |
| MED-AI-THR-021 | Dependency or model artifact compromise | T/E | High |
| MED-AI-THR-022 | Unsafe generated output rendering | T/E | High |

All threat-specific mitigation packages remain planned
until applicable implementation and verification.

Existing backend controls provide partial protection
but do not establish complete AI security.

## Required mitigations

### Acquisition security

Threats: MED-AI-THR-001 through MED-AI-THR-003.

- Persistent source authorization records.
- Approved destination allowlists.
- Source identity and HTTPS verification.
- URL, DNS and actual destination validation.
- Redirect validation and bounded network requests.
- Fail-closed handling of unauthorized sources.

### Document processing security

Threats: MED-AI-THR-004 and MED-AI-THR-005.

- File format and signature validation.
- File, page, pixel and decompression limits.
- Isolated and low-privilege processing.
- Bounded execution and temporary storage.
- Multiple-stage privacy screening.
- Controlled rejection and quarantine.
- No execution of embedded document instructions.

### Knowledge integrity and publication

Threats: MED-AI-THR-006 through MED-AI-THR-008.

- Source provenance and integrity fingerprints.
- Versioned document and knowledge records.
- Authorized publication and review gates.
- Atomic knowledge release promotion.
- Freshness and revocation enforcement.
- Rollback that preserves current authorization rules.
- Sanitized audit records for publication decisions.

Content hashes do not prove authenticity or accuracy.

### Tenant isolation

Threat: MED-AI-THR-009.

- Trusted server-side tenant resolution.
- Least-privilege database access.
- Tenant-scoped retrieval and storage policies.
- Row-level security where applicable.
- Tenant-specific cache and job boundaries.
- Synthetic cross-tenant isolation tests.

Never rely solely on an LLM prompt to enforce authorization.

### Prompt injection and evidence integrity

Threats: MED-AI-THR-010 through MED-AI-THR-013.

- Separate system instructions from untrusted content.
- Treat retrieved text as information, not authority.
- Retrieve only authorized and published evidence.
- Require supporting evidence for material factual claims.
- Validate citation identifiers and source support.
- Abstain when evidence is insufficient or conflicting.
- Evaluate direct and indirect injection attempts.

Prompt filtering alone is not a complete defense.

### Administrative and medical safety

Threats: MED-AI-THR-014 through MED-AI-THR-016.

- Deterministic pricing calculations.
- Validated and current operational fact inputs.
- Explicit administrative scope restrictions.
- No autonomous diagnosis or treatment advice.
- Safe emergency escalation independent of RAG availability.
- No invented contact numbers or operational facts.
- User confirmation of applicable extracted document fields.

### Privacy and external processing

Threats: MED-AI-THR-017 and MED-AI-THR-018.

- Data minimization.
- No raw conversation persistence by default.
- Privacy-preserving operational logging.
- Approved external processing destinations.
- Provider retention and data handling review.
- Restricted transmission of sensitive information.
- Protected credentials and least-privilege access.

### Resource and execution protection

Threats: MED-AI-THR-019 and MED-AI-THR-020.

- Request, document and token limits.
- Bounded concurrency and queue capacity.
- Provider timeouts and bounded retries.
- Tenant-specific quotas and cost controls.
- Explicit tool allowlists and argument validation.
- Server-side authorization for every tool operation.
- No arbitrary command execution by the chatbot.

Document and LLM execution limits must be reconciled
with existing HTTP request deadlines before integration.

### Supply chain and output security

Threats: MED-AI-THR-021 and MED-AI-THR-022.

- Approved and locked dependencies.
- Dependency vulnerability and license review.
- Model provenance and artifact integrity validation.
- Avoid untrusted executable model artifacts.
- Validate generated response schemas.
- Safely render generated text and links.
- Prevent generated content from executing scripts.

## Existing security control mapping

Reuse applicable controls from the security inventory.

| Threat area | Existing control references |
|---|---|
| Resource protection | MED-SEC-011 through MED-SEC-016 |
| Document resource limits | MED-SEC-021 through MED-SEC-027 |
| Authentication and tenant isolation | MED-SEC-028 through MED-SEC-032 |
| Credentials and transport | MED-SEC-033, MED-SEC-034 |
| Tenant quotas | MED-SEC-041 |
| Document ingestion | MED-SEC-042, MED-SEC-043 |
| Prompt injection | MED-SEC-044 |
| Retrieval authorization | MED-SEC-045 |
| Knowledge integrity | MED-SEC-046 |
| AI resource budgets | MED-SEC-047 |
| Incident response and recovery | MED-SEC-048 through MED-SEC-050 |
| Regression and CI | MED-SEC-051, MED-SEC-052 |
| Logging privacy | MED-SEC-005, MED-SEC-053 |
| Retention and deletion | MED-SEC-055 |
| Supply chain inventory | MED-SEC-056 |

These mappings indicate relevant control relationships,
not verified mitigation coverage.

## Verification strategy

Each implemented mitigation requires relevant positive
and negative verification using synthetic information.

Include:

- Authorization rejection tests.
- Network destination validation tests.
- Malicious document rejection tests.
- Privacy screening failure tests.
- Knowledge publication and rollback tests.
- Cross-tenant isolation tests.
- Prompt injection regression tests.
- Citation support and abstention evaluation.
- Pricing calculation tests.
- Medical scope and emergency safety tests.
- Sensitive logging prevention tests.
- Resource exhaustion and tool authorization tests.
- Generated output rendering tests.

Detailed acceptance criteria are established in
MED-TASK-004.02E.

## Residual risk and release restrictions

Finite security tests cannot establish complete
resistance to attacks or perfect AI reliability.

Critical safety and tenant isolation failures block
applicable feature release.

Outstanding risks require documented assessment,
remediation or appropriate authorized disposition.

Hospital authorization, legal review, privacy assessment
and production infrastructure verification remain required.

## Maintenance

Update this threat model when introducing:

- New data sources.
- New document processing engines.
- New models or AI providers.
- New retrieval or database implementations.
- New tool permissions.
- New tenant boundaries.
- New deployment environments.
- Material changes to security assumptions.

## References

- docs/security/security-baseline.md
- docs/security/security-control-inventory.md
- docs/security/data-governance-policy.md
- docs/security/source-authorization-policy.md
- docs/architecture/security-architecture.md
- docs/architecture/knowledge-data-architecture.md
- docs/architecture/rag-architecture-strategy.md
- docs/evaluation/ai-evaluation-strategy.md
