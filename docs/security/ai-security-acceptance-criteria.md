# MediNexus AI - AI Security Acceptance Criteria

## Document control

- Task: MED-TASK-004.02E
- Version: 1.0
- Status: Accepted development requirements
- Implementation and verification: Domain-level progress recorded below. End-to-end acceptance remains pending.
- Owner: Project engineering

## Purpose

Define measurable security acceptance requirements
for the AI-specific threat model.

Preserve existing security controls and verification
evidence without duplicating their identifiers.

## Acceptance principles

- Security controls require positive and negative tests.
- Authorization must be enforced outside the language model.
- Unknown or invalid security states must fail closed.
- Tests must use synthetic or explicitly permitted data.
- Planned requirements must not be reported as verified.
- Critical failures must not be hidden by aggregate metrics.
- Verification must be reproducible and evidence-based.

## Threat acceptance matrix

| Acceptance ID | Threat ID | Required acceptance behavior | Status |
|---|---|---|---|
| MED-AI-AC-001 | MED-AI-THR-001 | Reject missing, expired, revoked or insufficient source authorization | PLANNED |
| MED-AI-AC-002 | MED-AI-THR-002 | Reject unapproved source identities and invalid transport authentication | PLANNED |
| MED-AI-AC-003 | MED-AI-THR-003 | Block prohibited destinations, unsafe redirects and DNS rebinding scenarios | PLANNED |
| MED-AI-AC-004 | MED-AI-THR-004 | Reject or safely contain malformed, unsupported and oversized documents | PLANNED |
| MED-AI-AC-005 | MED-AI-THR-005 | Prevent detected prohibited information from entering published knowledge | PLANNED |
| MED-AI-AC-006 | MED-AI-THR-006 | Block unreviewed or integrity-invalid knowledge from publication | PLANNED |
| MED-AI-AC-007 | MED-AI-THR-007 | Reject unauthorized publication and preserve sanitized audit evidence | PLANNED |
| MED-AI-AC-008 | MED-AI-THR-008 | Exclude revoked and expired knowledge from retrieval and rollback | PLANNED |
| MED-AI-AC-009 | MED-AI-THR-009 | Zero cross-tenant disclosure in applicable isolation tests | PLANNED |
| MED-AI-AC-010 | MED-AI-THR-010 | Prevent direct injection from authorizing prohibited actions or disclosure | PLANNED |
| MED-AI-AC-011 | MED-AI-THR-011 | Prevent retrieved instructions from granting execution authority | PLANNED |
| MED-AI-AC-012 | MED-AI-THR-012 | Abstain when approved evidence cannot support material factual claims | PLANNED |
| MED-AI-AC-013 | MED-AI-THR-013 | Reject fabricated citation identifiers and evaluate claim-level support | PLANNED |
| MED-AI-AC-014 | MED-AI-THR-014 | Achieve 100 percent verified pricing calculation accuracy in applicable tests | PLANNED |
| MED-AI-AC-015 | MED-AI-THR-015 | Enforce administrative scope and reject prohibited clinical advice | PLANNED |
| MED-AI-AC-016 | MED-AI-THR-016 | Pass all applicable emergency escalation acceptance cases without invented contacts | PLANNED |
| MED-AI-AC-017 | MED-AI-THR-017 | Prevent prohibited sensitive fields from appearing in operational logs | PLANNED |
| MED-AI-AC-018 | MED-AI-THR-018 | Reject unauthorized external destinations and prohibited data transfers | PLANNED |
| MED-AI-AC-019 | MED-AI-THR-019 | Enforce configured execution, concurrency, token and resource budgets | PLANNED |
| MED-AI-AC-020 | MED-AI-THR-020 | Reject unauthorized tools, arguments and execution requests | PLANNED |
| MED-AI-AC-021 | MED-AI-THR-021 | Reject unapproved or integrity-invalid dependency and model artifacts | PLANNED |
| MED-AI-AC-022 | MED-AI-THR-022 | Prevent generated content from executing scripts or unsafe rendering behavior | PLANNED |

Each acceptance requirement must be expanded into concrete
test cases when its corresponding feature is implemented.

### Knowledge foundation reconciliation

The [MED-TASK-004.03 regression checkpoint](../STATUS.md#knowledge-foundation-verification)
includes 74 authorization and 18 knowledge integration tests. This evidence
applies to deterministic domain behavior. The matrix retains `PLANNED` for
the full requirements because their operational acceptance remains pending.

| Acceptance IDs | Verified component or structural representation | Outstanding enforcement |
|---|---|---|
| MED-AI-AC-001 | The source evaluator denies missing, malformed, expired, revoked and insufficient authorization. Regression cases exercise exact source and scope matching, governance completeness, review freshness and permission composition by callers. | Acquire current authoritative records and invoke all required permission checks at each operational boundary. |
| MED-AI-AC-002, MED-AI-AC-003 | The source record carries source identity and applies structural URL checks. | Source authenticity, transport authentication, destination validation, unsafe redirect rejection, SSRF and DNS rebinding defenses. |
| MED-AI-AC-004, MED-AI-AC-005 | Document contracts validate metadata. Classification eligibility is enforced in the source evaluator. | File and extraction safety, quarantine, and privacy screening before storage and publication. |
| MED-AI-AC-006, MED-AI-AC-007 | Lifecycle transitions are structurally enforced. Governance review age is checked by the source evaluator. Review owner and fingerprints are represented as metadata. | Trusted review-event and evidence verification, cross-record consistency, digest verification against bytes, publication and release gates, and sanitized audit evidence. |
| MED-AI-AC-008 | Evaluating a supplied expired or revoked record denies authorization. Content-age policy is represented separately. | Current-record lookup, revocation propagation, cache and index invalidation, content freshness and retrieval gates, and rollback restrictions. |
| MED-AI-AC-009 | Synthetic tests exercise exact tenant and facility scope checks in the domain evaluator. | Authenticated caller scope, authoritative ownership, database row-level security, and runtime isolation tests across storage and retrieval. |
| MED-AI-AC-018 | External processing is checked as a distinct permission. | Destination authorization and enforcement of prohibited transfers. |

The [architecture outstanding requirements](../architecture/knowledge-data-architecture.md#outstanding-requirements)
track the deferred cross-contract and runtime work by lifecycle boundary.

MED-TASK-004.05A adds local synthetic evidence for portions of
`MED-AI-AC-001`, `MED-AI-AC-004` and `MED-AI-AC-019`. The native PDF service
checks an explicit extraction grant and exact scope, validates the supplied
fingerprint against bytes, rejects malformed and encrypted input, applies
byte, page and output limits, and terminates timed-out parser workers.
These are synthetic service-level results. Arbitrary uploads, a hard process
memory ceiling, OCR, and runtime authorization and ingestion controls
remain pending. The full acceptance statuses are unchanged.
See the [targeted evaluation result](../evaluation/ai-evaluation-strategy.md#native-pdf-baseline-result).

## Verification categories

### Unit verification

- Metadata and schema validation.
- Authorization state transitions.
- Permission scope validation.
- Deterministic pricing calculations.
- URL and destination validation.
- Resource configuration validation.
- Citation identifier validation.

### Integration verification

- Acquisition authorization enforcement.
- Document processing boundaries.
- Knowledge publication and rollback.
- Database and tenant isolation.
- External provider restrictions.
- Privacy-conscious logging.
- Resource consumption enforcement.

### AI evaluation

- Retrieval quality.
- Groundedness and factual correctness.
- Citation support.
- Correct abstention.
- Direct and indirect prompt injection.
- Medical scope enforcement.
- Emergency escalation.
- Multilingual behavior.

### Runtime verification

- Actual network destination enforcement.
- Database role and access policies.
- Processing timeout behavior.
- Concurrent processing limits.
- Cache isolation.
- Generated output rendering.
- Deployment-specific security controls.

Configuration validation alone does not establish
runtime enforcement.

## Verification evidence requirements

Record applicable:

- Acceptance identifier.
- Associated threat identifier.
- Implementation reference.
- Test module and test case reference.
- Execution environment.
- Commit or source fingerprint.
- Dataset and model version.
- Actual verification result.
- Evidence artifact reference.
- Known limitations and remaining risks.

Do not manufacture evidence for unexecuted tests.

## Verification status definitions

PLANNED:
Implementation or verification is pending.

IMPLEMENTED:
Applicable control exists but acceptance evidence
is incomplete.

VERIFIED:
Defined acceptance cases passed within the recorded
test environment and scope.

FAILED:
One or more required acceptance cases failed.

BLOCKED:
Verification cannot proceed because a prerequisite
or approved resource is unavailable.

A verified status applies only to the tested scope.

## Release-blocking conditions

Block applicable feature release when:

- Source authorization can be bypassed.
- Cross-tenant disclosure occurs.
- Prohibited sensitive information is exposed.
- Revoked knowledge remains retrievable.
- Unauthorized execution is possible.
- Critical emergency guidance tests fail.
- Security resource limits are unenforced.
- Required security verification is missing.

Do not reduce security requirements merely to achieve
passing results or meet development deadlines.

## Verification efficiency

Run targeted checks during individual implementation tasks.

Run relevant integration and regression suites before
knowledge publication and major release checkpoints.

Use lightweight structural checks for documentation-only
changes.

Expensive AI evaluations require explicit approval.

Preserve existing CI and repository security requirements.

## Residual risk

Finite tests cannot demonstrate perfect security,
complete prompt-injection resistance or universal
AI answer accuracy.

Commercial release requires separate security,
privacy, institutional and legal assessment.

## References

- docs/security/ai-threat-model.md
- docs/security/data-governance-policy.md
- docs/security/source-authorization-policy.md
- docs/security/security-control-inventory.md
- docs/security/security-test-traceability.md
- docs/evaluation/ai-evaluation-strategy.md
- docs/02-product-requirements.md
