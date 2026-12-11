# MediNexus AI — Product Requirements Document

**Document Version:** 1.0
**Task ID:** MED-TASK-002
**Status:** Proposed MVP Baseline

## Product Overview

MediNexus AI is a multi-tenant hospital administrative intelligence platform combining RAG, OCR, structured data retrieval, intelligent routing, and evidence-based response generation.

## Target Market

Private and trust hospitals in Pakistan.

## Initial Demonstration

Ittefaq Hospital, Lahore, using publicly available information and synthetic documents.

## Mandatory MVP Features

- Hospital-specific RAG assistant
- Evidence-based answers with citations
- English and Roman Urdu support
- OCR for printed documents
- Structured document extraction and user confirmation
- Doctor and department search
- Verified service pricing retrieval
- Deterministic cost calculation
- Intelligent query routing
- Website chatbot widget
- Tenant isolation
- Knowledge base management
- Safety guardrails and human escalation

## Secondary Features

- Administrative dashboard
- Knowledge gap detection
- Knowledge drift detection
- Advanced analytics
- Urdu script support

## Out of Scope

- Medical diagnosis
- Treatment recommendations
- Medicine prescriptions
- Live appointment scheduling without authorized integration
- Electronic medical record access
- Insurance verification
- Autonomous clinical decisions

## Quality Targets

- Factual accuracy: at least 95% on a curated dataset
- OCR field accuracy: at least 90% on clean printed documents
- Simple lookup P95 latency: at most 1 second
- RAG P95 latency: at most 5 seconds
- Verified pricing calculation accuracy: 100%
- Zero cross-tenant leakage in security tests

## Constraints

- Zero additional development cost target
- CPU-based development environment
- No real patient records during MVP development
- Public or authorized knowledge sources only

## Success Criteria

The MVP must demonstrate reliable hospital information retrieval, OCR-driven administrative workflows, accurate pricing calculations, safe fallback behavior, and reusable website integration.

All quality targets require empirical validation before commercial production release.

## Knowledge Architecture Baseline

MED-TASK-004.01 establishes the accepted knowledge and
AI architecture direction under ADR-004.

All existing mandatory MVP features and quality targets
remain applicable.

Document-to-Action Intelligence remains the flagship
product capability.

English and Roman Urdu remain mandatory.
Urdu script remains secondary and an early evaluation candidate.

Architecture, commercial and evaluation references:

- docs/adr/ADR-004-knowledge-architecture-strategy.md
- docs/architecture/knowledge-data-architecture.md
- docs/architecture/rag-architecture-strategy.md
- docs/product/commercial-product-strategy.md
- docs/evaluation/ai-evaluation-strategy.md

These references establish design intent.
Implementation and empirical validation remain pending.
