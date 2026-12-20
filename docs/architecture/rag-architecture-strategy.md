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

### First local native PDF extraction

The native PDF service extracts text from the machine-readable synthetic OPD
PDF in the [evaluation plan](../evaluation/ai-evaluation-strategy.md#first-synthetic-extraction-slice).
The service runs locally without an HTTP endpoint, network access, persistence,
publication or automatic OCR fallback. An image-only page returns an
OCR-required rejection. OCR for scans and images remains deferred.

- **Input** — immutable synthetic PDF bytes, a `SourceRecord`, `DocumentRecord`
  and `DocumentVersion`, plus trusted scope, evaluation time, an applicable
  `SourceAuthorization` and validated limits. The service checks exact record
  linkage, scope, synthetic classification, declared format, byte count and
  fingerprint before parsing. The existing evaluator checks `EXTRACTION`.
  The caller still establishes the provenance and trust of the synthetic inputs.
- **Output** — one deterministic in-memory extraction result, suitable for
  a synthetic JSON snapshot, with source, document and version IDs, scope,
  normalized page text, 1-based page anchors, and the fixture's administrative
  fields where supported. Report typed rejection or OCR-required outcomes
  without partial success. Preserve the original bytes and metadata as
  inputs and keep document contents out of operational logs.
- **Limits** — the 10 MiB upload and 20-page defaults are ceilings. The
  service also caps extracted UTF-8 text at 64 KiB and the worker deadline
  at five seconds, both adjustable downward. It uses strict parsing and
  scoped pypdf stream, page-tree and cross-reference limits. One spawned
  worker per interpreter uses bounded shared memory for input and output.
  The parent terminates and joins a timed-out worker. These checks provide
  no verified process memory ceiling. Arbitrary uploads remain unsupported.
- **Minimum verification** — compare normalized page text, fields, IDs,
  scope and anchors with independent fixture expectations. Include repeat
  execution, an over-limit byte case rejected before parsing, an invalid
  format case, and a cross-tenant mismatch case. Success requires exact
  fixture output and deterministic rejection without partial output.

The native parser is [pypdf 7.4.2](https://pypi.org/project/pypdf/7.4.2/),
pinned without extras and verified on Windows with Python 3.12.16.
[BSD-3-Clause](https://raw.githubusercontent.com/py-pdf/pypdf/7.4.2/LICENSE)
permits commercial use and redistribution subject to its license terms.
Tesseract and PaddleOCR remain candidates for printed OCR. Before selecting
an OCR tool, compare CPU latency, memory and fixture accuracy, and verify
binary, language-data and dependency licensing and Python compatibility.

### Request and engine deadlines at HTTP integration

The current defaults are a 30-second cooperative HTTP deadline, a 120-second
OCR timeout and a 60-second LLM timeout. Engine limits are configuration
until enforced by their processing paths. Before exposing these services
through HTTP, define engine budgets within the request deadline or agree on
an explicit work lifecycle for longer requests. Verify cancellation and
worker cleanup so a timed-out response does not leave work running or consume
concurrency capacity. This integration requirement leaves the existing
middleware and its deadline unchanged.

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
