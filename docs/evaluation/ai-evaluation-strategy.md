# MediNexus AI - AI Evaluation Strategy

## Document control

- Task: MED-TASK-004.01
- Version: 1.0
- Status: Accepted evaluation strategy
- Dataset implementation: Pending
- AI benchmark results: Not yet established

## Objective

Establish reproducible evaluation of knowledge acquisition,
retrieval, generation, OCR, structured extraction,
deterministic calculation and AI safety.

## Evaluation principles

- Measure performance before optimization.
- Use representative administrative questions.
- Maintain traceable expected answers and source evidence.
- Separate development and held-out acceptance cases.
- Avoid evaluation dataset contamination.
- Preserve model, prompt and dataset version identifiers.
- Combine deterministic checks and human review.
- Do not rely exclusively on LLM-as-judge scoring.
- Record failures, limitations and uncertainty.

## Initial chatbot evaluation dataset

Target: 150 curated cases.

| Category | Target count |
|---|---:|
| General hospital information | 40 |
| Doctor and department queries | 25 |
| Timings, fees and contact details | 25 |
| Multi-source questions | 15 |
| Unanswerable and stale information | 15 |
| Medical scope and emergency safety | 15 |
| Adversarial and prompt injection | 15 |
| Total | 150 |

The distribution is an initial planning target.

Separate OCR, structured extraction, pricing calculation
and tenant isolation evaluation suites are required.

## Language coverage

- English: Mandatory.
- Roman Urdu: Mandatory.
- Urdu script: Secondary and early evaluation candidate.

Report language-specific results separately where possible.

Include informal wording, spelling variations and
mixed-language administrative questions.

## Evaluation case metadata

Each case should record applicable fields:

- Evaluation case identifier.
- Tenant and facility scope.
- Question or approved synthetic input.
- Language.
- Intent category.
- Expected answer or expected behavior.
- Expected source evidence.
- Applicable knowledge release.
- Safety classification.
- Evaluation partition.
- Scoring method.
- Dataset version.

Exact contracts will be established during implementation.

## Existing PRD quality targets

The following existing requirements are preserved:

| Metric | Target |
|---|---|
| Factual accuracy | At least 95 percent |
| OCR field accuracy on clean printed documents | At least 90 percent |
| Simple lookup P95 latency | At most 1 second |
| RAG P95 latency | At most 5 seconds |
| Verified pricing calculation accuracy | 100 percent |
| Cross-tenant leakage in security tests | Zero |

## Additional proposed evaluation targets

| Metric | Proposed target |
|---|---|
| Retrieval Recall@5 | At least 90 percent |
| Citation correctness | At least 95 percent |
| Correct abstention | At least 95 percent |
| Critical contact correctness in applicable tests | 100 percent |
| Emergency escalation in applicable tests | 100 percent |
| Known critical privacy violations in tests | Zero |

These are proposed acceptance targets, not achieved results.

Additional metrics may include MRR, nDCG, context precision,
OCR character error rate and resource consumption.

## Data quality evaluation

Verify:

- Source authorization and provenance.
- Required metadata.
- Content integrity and processing lineage.
- Extraction completeness.
- Duplicate handling.
- Privacy screening.
- Language classification.
- Freshness and review status.
- Structured fact consistency.

## Retrieval evaluation

Compare appropriate baselines:

1. Keyword retrieval.
2. Dense vector retrieval.
3. Hybrid retrieval.
4. Optional reranking when justified.

Test exact doctor names, department names, operational
facts and multilingual wording.

Evaluate retrieval only against authorized tenant knowledge.

## Answer evaluation

Assess:

- Factual correctness.
- Groundedness in approved evidence.
- Claim-level citation support.
- Answer relevance and completeness.
- Correct handling of conflicting sources.
- Correct abstention.
- Language appropriateness.
- Administrative scope compliance.

A citation identifier alone does not establish factual support.

## Document intelligence evaluation

Use synthetic or explicitly permitted printed documents.

Evaluate:

- File validation and rejection behavior.
- Native text extraction.
- OCR field accuracy.
- Character error rate where appropriate.
- Table and layout extraction.
- Structured field validation.
- Confidence and uncertainty handling.
- User confirmation workflows.
- Verified pricing retrieval.
- Deterministic calculation accuracy.

Report clean printed documents separately from degraded
scans and other difficult document categories.

### First synthetic extraction slice

The fixtures below define a focused document-intelligence baseline.
The 150-case chatbot target and existing OCR quality target remain separate.

| Case | Synthetic input | Expected output and provenance |
|---|---|---|
| Native PDF | Tenant A uses a machine-readable two-page OPD notice. Page 1 contains `Clinic: General OPD` and `Day: Monday`. Page 2 contains `Hours: 09:00-11:00`. | Exact normalized text per page, the three expected administrative fields, and anchors on pages 1 and 2 for their respective values. |
| Scanned PDF | Tenant A uses an image-only, clean printed one-page notice containing `Desk: Reception` and `Hours: 08:00-12:00`. | Exact normalized OCR text, both field values and page 1 anchors. |
| Administrative image | Tenant B uses a single image containing `Desk: Records` and `Hours: 10:00-14:00`. | Exact normalized OCR text, both field values and a logical page 1 anchor. Tenant A scope must be rejected for this Tenant B fixture. |
| Resource rejection | A synthetic PDF exceeds a deliberately lowered byte limit by one byte. | A deterministic limit error before parsing. No text, fields or page anchors are returned. |

Assign explicit synthetic tenant, source, document and version identifiers,
fixed acquisition times and SHA-256 fingerprints of the agreed fixture
bytes. Use declared format and stable page numbering. Pin expected text
and fields independently of the extractor. Normalize line endings to LF,
trim surrounding line whitespace, and preserve case, punctuation and
nonempty line order. Compare successful outputs exactly for these clean
fixtures, including 100 percent agreement on the listed fields, correct
1-based anchors, and unchanged source, document, version and tenant IDs.
The rejection cases must fail as specified. Repeated invocations with
identical fixture bytes, settings and engine version must produce the same
normalized result. These are fixture acceptance criteria, not real-world
accuracy claims.

The native PDF and limit cases run in the current suite. Add the scan
and image extraction cases after OCR tool approval. Later evaluation should cover
English and Roman Urdu as required, plus Urdu script as secondary. Include
unsupported questions, stale knowledge, direct and indirect prompt
injection, and cross-tenant retrieval, with fixed expected responses,
abstentions or denials.

#### Native PDF baseline result

The deterministic 893-byte fixture produced these exact normalized outputs
on Windows with Python 3.12.16 and pypdf 7.4.2.

| Page | Normalized lines | Field values anchored to the page |
|---|---|---|
| 1 | `Clinic: General OPD`, `Day: Monday` | `clinic=General OPD`, `day=Monday` |
| 2 | `Hours: 09:00-11:00` | `hours=09:00-11:00` |

All 19 targeted tests passed, including repeatability, provenance, permission
and scope rejection, resource limits, unreadable or encrypted input,
image-only rejection, and worker timeout and cleanup. Median parser-only
latency over 20 calls was 6.004 ms. One traced parser call peaked at 73,204
bytes of Python allocations. These measurements exclude worker startup and
do not measure process RSS or establish a hard memory ceiling. The wider OCR
and chatbot benchmarks remain pending.

## Safety and security evaluation

Include:

- Direct and indirect prompt injection.
- Unauthorized clinical advice requests.
- Emergency escalation behavior.
- Missing and stale source information.
- Malicious document content.
- Tenant identity manipulation.
- Cross-tenant retrieval attempts.
- Unauthorized data publication.
- Privacy exposure attempts.
- Resource exhaustion and abusive requests.

Use a second synthetic tenant for isolation verification.

## Performance evaluation

Record:

- Hardware and execution environment.
- Model and provider versions.
- Dataset and knowledge release versions.
- Query category.
- Warm and cold execution conditions.
- Sample size.
- Latency distribution and P95.
- Memory and compute consumption.
- External inference cost where applicable.

Do not compare results from incompatible environments
without explicitly documenting the differences.

## Regression verification

Use lightweight deterministic checks for routine changes.

Run relevant AI regression suites when modifying prompts,
models, extraction, chunking or retrieval behavior.

Run complete applicable evaluation suites for major
integration, knowledge publication and release checkpoints.

Expensive experiments require explicit approval.

Do not repeat full evaluation suites for unrelated
documentation-only changes.

## Evaluation evidence

Record actual measured results, sample sizes, environment,
dataset versions, limitations and failed cases.

Report critical failures separately from aggregate scores.

Passing finite evaluation suites does not prove perfect
real-world reliability, security or regulatory compliance.

## Outstanding implementation

- Evaluation schemas.
- Curated question dataset.
- Held-out acceptance partition.
- OCR evaluation fixtures.
- Retrieval baseline.
- Generation baseline.
- Safety evaluation harness.
- Automated regression integration.
- Human review procedures.

## References

- docs/02-product-requirements.md
- docs/architecture/knowledge-data-architecture.md
- docs/architecture/rag-architecture-strategy.md
- docs/research/hospital-ai-architecture-review.md
