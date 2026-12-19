# ADR-004: Knowledge Architecture and AI Intelligence Strategy

## Status

Accepted for MVP development.
The typed knowledge foundation and source authorization evaluator are
implemented and regression-verified at the domain layer in MED-TASK-004.03.
Persistent authorization, runtime tenant isolation, release and retrieval
enforcement, and empirical AI verification remain pending. See the
[knowledge architecture implementation status](../architecture/knowledge-data-architecture.md#implemented-knowledge-foundation)
and [verification checkpoint](../STATUS.md#knowledge-foundation-verification).

## Context

MediNexus AI requires a secure, commercially reusable
hospital administrative intelligence architecture.

The initial architecture was evaluated through supplementary
AI-assisted technical consultation and reconciled against
existing product and security requirements.

## Decisions

1. Retain the modular monolith architecture.
2. Adopt a versioned living knowledge base.
3. Establish persistent source authorization.
4. Separate document, version and chunk identities.
5. Use tenant_id and applicable facility_id.
6. Enforce tenant isolation at all relevant boundaries.
7. Prefer deterministic retrieval for exact operational facts.
8. Use RAG for unstructured administrative information.
9. Preserve Document-to-Action Intelligence.
10. Require evidence-supported generation and citations.
11. Introduce staging, review, publication and rollback.
12. Maintain source freshness and retirement policies.
13. Establish evaluation baselines before optimization.
14. Implement a thin end-to-end vertical slice first.
15. Preserve provider-independent AI interfaces.
16. Maintain free-first development and commercial cost review.

## Language strategy

English and Roman Urdu remain mandatory MVP languages.

Urdu script remains a secondary capability and an early
evaluation candidate.

## Retrieval strategy

Preserve hybrid retrieval as a product capability.

Evaluate keyword and vector retrieval baselines before
introducing additional retrieval complexity.

Verified operational facts and pricing calculations must
use deterministic methods where applicable.

## Technology constraints

No new dependency, model or provider is approved solely
by this architecture decision.

Technology selection requires license, security, quality,
resource and cost evaluation.

ADR-002 remains applicable.

## Alternatives deferred

- Distributed microservices
- Complex orchestration platforms
- Separate vector database infrastructure
- GraphRAG
- Model fine-tuning
- Autonomous agentic retrieval
- Dedicated databases per tenant

## Consequences

Positive:

- Improved provenance and reproducibility.
- Reduced stale-information risk.
- Stronger tenant isolation design.
- Measurable AI evaluation.
- Simpler initial infrastructure.
- Reusable commercial product architecture.

Trade-offs:

- Additional metadata and lifecycle management.
- Human review requirements.
- Evaluation dataset maintenance.
- Source authorization and freshness responsibilities.
- Future production infrastructure costs.

## Security and release limitations

Architecture acceptance does not establish implementation,
runtime security, regulatory compliance or commercial
deployment readiness.

Hospital authorization and applicable commercial release
requirements remain outstanding.

## Authoritative references

- docs/02-product-requirements.md
- docs/adr/ADR-002-technology-and-cost-strategy.md
- docs/architecture/knowledge-data-architecture.md
- docs/architecture/rag-architecture-strategy.md
- docs/research/hospital-ai-architecture-review.md
- docs/product/commercial-product-strategy.md
- docs/evaluation/ai-evaluation-strategy.md
