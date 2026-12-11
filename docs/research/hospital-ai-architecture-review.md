# MediNexus AI - Independent Architecture Consultation

## Document control

- Task: MED-TASK-004.01
- Version: 1.0
- Status: Accepted consultation decision record
- Implementation status: Planned
- Review date: 2026-12-12

## Consultation objective

Independently evaluate the proposed hospital knowledge
engineering and RAG architecture before implementation.

## Participants

- Human project owner: Final decision authority.
- ChatGPT: Primary architecture and technical planning.
- Perplexity: External research and technology consultation.
- Claude: Independent architecture and security review.

External AI responses are advisory material, not independent
proof of technical correctness or regulatory compliance.

## Original architecture

Authorized acquisition, raw storage, HTML/PDF/OCR extraction,
normalization, deduplication, privacy validation, metadata,
chunking, embeddings and vector retrieval.

## Common findings

Both external reviews identified the need for:

- Persistent source authorization.
- Document versioning and provenance.
- Knowledge freshness and change detection.
- Staging, publication and rollback.
- Human review of important operational facts.
- Multiple privacy validation boundaries.
- Early evaluation and regression testing.
- Tenant isolation.
- Citation enforcement and abstention.
- Prompt-injection defenses.
- Safe medical scope and emergency handling.
- Structured retrieval for exact hospital facts.

## Accepted decisions

CONSULT-001: Establish a persistent source registry with
authorization, expiry and revocation records.

CONSULT-002: Adopt a living knowledge base rather than
a one-time dataset pipeline.

CONSULT-003: Separate document, document version and chunk
identities with traceable processing lineage.

CONSULT-004: Maintain raw and normalized SHA-256 fingerprints.

CONSULT-005: Use tenant_id for customer organizations and
facility_id where branch-level identification is required.

CONSULT-006: Enforce tenant isolation through trusted
server-side authorization and database security policies.

CONSULT-007: Prefer deterministic structured retrieval
for verified operational facts and pricing calculations.

CONSULT-008: Compare keyword, vector and hybrid retrieval
using task-specific evaluation evidence.

CONSULT-009: Introduce staging, review, publication,
supersession, retirement and rollback.

CONSULT-010: Establish evaluation requirements before
retrieval and generation tuning.

CONSULT-011: Use synthetic or explicitly authorized
non-confidential information during development.

CONSULT-012: Implement a thin end-to-end vertical slice
before expanding acquisition and infrastructure.

CONSULT-013: Minimize collection and retention of user
conversation content.

CONSULT-014: Preserve Document-to-Action Intelligence
and all existing mandatory MVP requirements.

## Reconciled recommendations

Perplexity recommended early hybrid retrieval.
Claude recommended introducing complexity only when justified.

Decision:
Preserve hybrid retrieval as a product capability while
establishing measurable keyword and vector baselines first.

Perplexity recommended 150 to 300 evaluation questions.
Claude recommended approximately 100 to 150.

Decision:
Target 150 initial curated chatbot evaluation cases,
with separate OCR and security evaluation suites.

Claude recommended tenant_id instead of hospital_id.

Decision:
Adopt tenant_id and distinguish facility identity where needed.

Both reviews recommended multilingual evaluation.

Decision:
English and Roman Urdu remain mandatory.
Urdu script remains an early evaluation candidate and
secondary product capability.

## Deferred recommendations

- GraphRAG
- Model fine-tuning
- Autonomous agentic retrieval
- Kubernetes
- Kafka
- Airflow and Dagster
- Separate vector database infrastructure
- Complex distributed processing
- Dedicated databases per tenant
- Voice and messaging integrations

Reconsider only when measured requirements justify them.

## Technology candidates

The consultations identified candidate technologies for
HTTP acquisition, HTML parsing, PDF extraction, OCR,
privacy detection, multilingual embeddings and evaluation.

No dependency, model or external provider is approved
solely because an AI assistant recommended it.

Selection requires official documentation, license review,
security assessment, resource analysis and benchmark evidence.

## Research reference verification

External consultation referenced biomedical RAG research,
MedRAG, evaluation literature, PostgreSQL security practices
and web acquisition guidance.

These research references require targeted verification
before being used as authoritative engineering evidence.

Healthcare research results must not be assumed to transfer
directly to hospital administrative question answering.

Legal claims concerning Pakistan, international privacy
requirements and commercial data rights remain unverified.

## Consultation privacy policy

- Share only authorized and sanitized technical context.
- Never disclose real credentials or patient information.
- Never upload private repository content without approval.
- Treat external AI recommendations as untrusted advice.
- Validate important claims against primary sources.
- Resolve conflicting recommendations using project evidence.
- Record meaningful decisions and their rationale.
- Obtain owner approval before implementation.

## Outstanding requirements

- Hospital source authorization.
- Applicable legal and commercial review.
- Dependency and model license verification.
- Metadata contract implementation.
- AI threat model.
- Evaluation dataset creation.
- Tenant isolation testing.
- Runtime performance validation.

## Authoritative project references

- docs/02-product-requirements.md
- docs/architecture/knowledge-data-architecture.md
- docs/architecture/rag-architecture-strategy.md
- docs/adr/ADR-002-technology-and-cost-strategy.md

This record documents consultation decisions.
It does not establish implementation or production readiness.
