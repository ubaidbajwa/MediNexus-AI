# MediNexus AI - RAG and Document Intelligence Strategy

## Document control

- Task: MED-TASK-004.01
- Version: 1.0
- Status: Accepted architecture baseline
- Implementation status: Planned

## Product objective

Provide reliable hospital-specific administrative assistance
through a multilingual website chatbot.

Preserve Document-to-Action Intelligence as the flagship
product capability.

## Mandatory capabilities

- Hospital-specific RAG assistant
- Source-supported answers and citations
- English and Roman Urdu support
- Printed document OCR
- Structured document extraction and user confirmation
- Doctor and department search
- Verified service pricing retrieval
- Deterministic cost calculation
- Intelligent query routing
- Website chatbot integration
- Tenant isolation
- Knowledge base management
- Safety guardrails and human escalation

These capabilities are inherited from the existing PRD.

Urdu script remains a secondary feature and an early evaluation
candidate until its scope is formally revised.

## Request processing architecture

1. Validate incoming request and resource limits.
2. Resolve trusted tenant and facility context.
3. Apply privacy and safety checks.
4. Identify request intent and administrative scope.
5. Route to structured lookup, RAG or document processing.
6. Retrieve authorized and current source evidence.
7. Validate evidence sufficiency.
8. Generate or calculate the response.
9. Verify factual claims, citations and safety constraints.
10. Return an answer, clarification, abstention or escalation.

Emergency handling must not depend solely on successful
retrieval or generative model availability.

## Structured operational knowledge

Use deterministic retrieval for exact operational information
when verified structured records are available.

Examples:

- Doctor and department identities
- Service prices
- Consultation schedules
- Official contact information
- Facility information

Every structured fact must retain source provenance and
appropriate freshness and verification metadata.

Pricing calculations must use validated arithmetic and
verified source values.

The LLM must not invent missing fees or perform authoritative
pricing calculations without validated inputs.

## Unstructured knowledge

Use retrieval-augmented generation for descriptive information:

- Hospital policies
- Administrative FAQs
- Service descriptions
- Approved brochures
- Admission and discharge guidance

Start with a measurable retrieval baseline.

Compare keyword, vector and hybrid retrieval using the
project evaluation dataset.

Introduce reranking or advanced retrieval only when
benchmark results justify the added complexity.

## Document-to-Action Intelligence

1. Accept permitted synthetic or authorized documents.
2. Validate file format, size and processing boundaries.
3. Extract text using native parsing or OCR.
4. Identify supported administrative fields.
5. Validate extracted values and confidence.
6. Present uncertain or extracted values for confirmation.
7. Route confirmed information to approved workflows.
8. Produce cited information or deterministic calculations.

Document content must not authorize external actions.

No autonomous clinical decisions, unauthorized appointments,
medical record access or treatment recommendations.

## Evidence-gated generation

- Retrieve only authorized tenant-specific knowledge.
- Treat retrieved content as untrusted data.
- Require evidence for material factual claims.
- Validate citation identifiers against retrieved sources.
- Evaluate whether cited passages support the claims.
- Prefer abstention over unsupported answers.
- Detect stale and conflicting operational information.
- Do not expose internal instructions or private data.

## Medical and emergency boundaries

The assistant is an administrative information service.

It must not diagnose, prescribe or recommend treatment.

Potential emergency requests must receive safe escalation
guidance using verified applicable contact information.

Do not invent emergency telephone numbers or availability.

Clinical questions outside the approved scope require
appropriate refusal or human escalation.

## Model selection

No specific embedding model, OCR engine or generation
provider is approved by this document.

Evaluate candidates for:

- Task-specific accuracy
- English and Roman Urdu performance
- Urdu script feasibility
- Resource consumption
- CPU and approved experimental GPU compatibility
- Commercial licensing
- Dependency security
- Privacy and provider data handling
- Latency and operational costs

Keep production interfaces provider-independent.

## Evaluation requirements

Preserve existing PRD quality targets.

Add evaluation for:

- Retrieval quality
- Citation support and correctness
- Grounded factual answers
- Correct abstention
- Multilingual consistency
- OCR and structured extraction accuracy
- Deterministic pricing accuracy
- Medical scope enforcement
- Emergency escalation
- Prompt-injection resistance
- Cross-tenant isolation
- Latency and resource usage

Use development and held-out evaluation cases.

Treat all proposed thresholds as targets until actual
measurements establish results.

## Deployment architecture

- Next.js and TypeScript frontend
- Tailwind CSS user interface
- FastAPI backend
- Pydantic validation
- PostgreSQL and pgvector target storage
- Least-privilege database access
- Tenant-aware authorization
- Bounded resource usage

Google Colab is reserved for approved experiments and
is not a production hosting environment.

## Deferred enhancements

- GraphRAG
- Model fine-tuning
- Autonomous agentic workflows
- Complex distributed orchestration
- Separate vector infrastructure
- Voice and messaging integrations
- Unauthorized hospital system integrations

Reconsider only through approved requirements and evidence.

## References

- docs/02-product-requirements.md
- docs/adr/ADR-002-technology-and-cost-strategy.md
- docs/architecture/knowledge-data-architecture.md
- docs/architecture/security-architecture.md

This document describes the intended architecture.
No AI performance or production readiness is claimed.
