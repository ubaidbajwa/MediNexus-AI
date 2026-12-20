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
OCR-required rejection. Scanned PDF rasterization remains deferred.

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

### Local English OCR for synthetic PNGs

`extract_png_ocr` accepts immutable standalone PNG bytes, the existing source,
document and version records, trusted scope, evaluation time, an `EXTRACTION`
grant, and validated resource limits. It shares the native PDF record linkage,
authorization and fingerprint gates. These gates run before Pillow or
Tesseract. Success retains scope, source, document, version and fingerprint,
with one logical page numbered 1 and the recognized `clinic`, `day`, `desk`
and `hours` fields anchored to it where present.

The service requires the PNG to end at its first `IEND` chunk, then Pillow
verifies it before decoding. The local slice accepts single-frame
bilevel, grayscale and RGB PNGs and rejects other modes, including images with
alpha channels. The service re-encodes grayscale pixels without the input
metadata and sends the result on stdin. It calls a configured Tesseract binary
with fixed English options and reads the result from stdout. The service
creates no intermediate image file and discards bounded process diagnostics.
Failures return one typed code. There is no HTTP route, network request, model
download or automatic handoff from the native PDF service.

Input uses the existing byte ceiling. Image ceilings are 4,096 pixels on either
axis and 8,000,000 total pixels, with a lower configured pixel limit honored.
One OCR operation per interpreter uses one Tesseract process, with a 15-second
ceiling on the launch and recognition budget, 64 KiB stdout and 8 KiB stderr.
The parent kills and reaps a timed-out child and joins its pipe threads. Pillow
decodes in the caller process and cannot be interrupted by the child deadline.
There is no hard process memory ceiling or native process sandbox. The trusted
local runtime directory must be protected from modification and DLL substitution.
Each invocation checks the executable and English model SHA-256 before launch.
DLL checks are part of provisioning and can be repeated against the local receipt.
Arbitrary uploads, scanned PDF OCR and Urdu OCR remain outside the verified scope.

#### Windows x64 runtime provisioning

1. Obtain the [MSYS2 UCRT64 Tesseract package][ocr-msys2] at `5.5.5-2` and
   its UCRT64 runtime dependency closure. Verify the signed repository index and
   detached package signatures against the [official MSYS2 keyring][ocr-keyring].
   Compare each package to the SHA-256 recorded in the verified index. The
   Tesseract package SHA-256 is
   `7b21a425511d1c6406fe927aa747e98e4272d78932728e3778a9480e116dfd11`.
2. Verify the [tessdata_fast 4.1.0 tag][ocr-model] and obtain only
   `eng.traineddata` from commit `65727574dfcd264acbb0c3e07860e4e9e9b22185`.
   Its Git blob is `bbef4675053b5b468cdb477053e28b1c698ba08e`.
3. Keep `tesseract.exe` and the verified runtime DLLs together in `bin`,
   `eng.traineddata` in `tessdata`, and the license notices and artifact receipt
   beside those directories. The local install uses
   `%LOCALAPPDATA%\MediNexus-AI\ocr\tesseract-5.5.5-ucrt64-r2`.
   Use the absolute executable and tessdata paths. Verify `--version` reports
   `5.5.5`, and run `--list-langs --tessdata-dir <absolute-tessdata-path>` to
   confirm `eng` is available. A global PATH change is unnecessary.
4. Use the project's locked Python 3.12.16 environment with
   [Pillow 13.0.0][ocr-pillow]. The Windows x64 CPython 3.12 wheel SHA-256 is
   `ff3fe9eb621fbb9db4c4be33ab946f6bac5f98ab50ca8d3260503653656c961b`.

Configure `TesseractRuntime` with the paths and these installed SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| `tesseract.exe` | `f66212cd3ed02533bfa584b468c5daf1eaeb76d41e81ced7b9e77788575d4a57` |
| `eng.traineddata` | `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2` |

The verified runtime and English model used 87,839,375 bytes on disk before
filesystem allocation overhead. The local `artifact-provenance.json` records
the 48 package signatures, package digests and extracted file digests.
Tesseract and the English model use Apache-2.0. Pillow uses MIT-CMU. Keep
the applicable DLL licenses and notices for redistribution. The
[Tesseract release notes][ocr-release] and [Pillow APNG advisory][ocr-apng]
document fixes included in the pinned releases. Local closure rechecked all
138 provisioned file hashes against the receipt. The Python lock audit covers
Python packages. The native advisory review was separate and targeted.

The installed `libpng` 1.6.59 includes the fix for [CVE-2026-46675][ocr-libpng].
Published advisories cover upstream OpenJPEG 2.5.4, including
[OSV-2025-219][ocr-openjpeg-decoder] and [CVE-2026-107080][ocr-openjpeg-encoder].
Their backport status in the installed MSYS2 `2.5.4-2` DLL
was not verified. This OCR path passes freshly encoded grayscale PNG bytes
to the native process and does not invoke JPEG 2000 processing.

[ocr-msys2]: https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-tesseract-ocr?repo=ucrt64
[ocr-keyring]: https://www.msys2.org/dev/keyring/
[ocr-model]: https://github.com/tesseract-ocr/tessdata_fast/releases/tag/4.1.0
[ocr-pillow]: https://pypi.org/project/pillow/13.0.0/
[ocr-release]: https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.5
[ocr-apng]: https://github.com/python-pillow/Pillow/security/advisories/GHSA-5xm2-6676-qcp9
[ocr-libpng]: https://github.com/pnggroup/libpng/security/advisories/GHSA-qvg3-h654-xq3j
[ocr-openjpeg-decoder]: https://osv.dev/vulnerability/OSV-2025-219
[ocr-openjpeg-encoder]: https://alas.aws.amazon.com/AL2023/ALAS2023-2026-3596.html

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
