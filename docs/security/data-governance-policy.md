# MediNexus AI - Data Governance and Privacy Policy

## Document control

- Task: MED-TASK-004.02B
- Version: 1.0
- Status: Accepted development policy
- Technical enforcement: Pending applicable implementation
- Policy owner: Project engineering

## Purpose

Establish secure and accountable management of data
throughout the hospital knowledge and AI lifecycle.

This policy applies to development, acquisition,
document processing, knowledge storage, retrieval,
evaluation and external processing environments.

## Governing principles

- Privacy by design.
- Data minimization.
- Purpose limitation.
- Explicit authorization.
- Least privilege.
- Tenant isolation.
- Source accountability.
- Controlled retention and deletion.
- Evidence-based verification.
- Fail-closed handling of unauthorized data.

## Data classification

PUBLIC:
Information intentionally published for public access.
Acquisition and reuse remain subject to source authorization.

SYNTHETIC:
Artificial information created for development and testing.
Must not reproduce identifiable real patient information.

INTERNAL:
Non-public institutional information.
Excluded from the current MVP development scope.

CONFIDENTIAL:
Sensitive organizational, financial or operational records.
Prohibited in current development.

RESTRICTED:
Patient records, identifiable health information,
identity documents and other highly sensitive information.
Prohibited in current development.

Unknown or ambiguous classification must fail closed.

## Permitted development data

Only synthetic data and explicitly authorized,
non-confidential public information may enter the
development knowledge pipeline.

Public availability does not establish unrestricted
collection, storage or commercial reuse permission.

## Prohibited development data

- Real patient records.
- Medical histories and identifiable prescriptions.
- Patient identification documents.
- Confidential hospital documents.
- Private appointment and patient portal information.
- Authentication credentials and private keys.
- Unauthorized personal information.

Do not create synthetic fixtures by copying real
patient records and merely changing their names.

## Data lifecycle

1. Identify and authorize the source.
2. Classify the intended data.
3. Acquire within approved boundaries.
4. Screen before durable storage.
5. Extract and validate content.
6. Screen extracted and normalized representations.
7. Record source provenance and processing lineage.
8. Create versioned knowledge records.
9. Review and validate before publication.
10. Monitor freshness and authorization.
11. Retire, delete or replace invalid knowledge.

## Privacy validation

Privacy screening is required at multiple boundaries:

- Before persistent raw content storage.
- After document extraction and normalization.
- Before knowledge publication.
- Before external provider transmission.

Automated detection is not sufficient proof that
content contains no personal information.

Uncertain content must remain unavailable to retrieval
until appropriately reviewed.

## Quarantine policy

Suspicious or invalid content must not enter
published knowledge or evaluation datasets.

Use controlled, isolated quarantine handling.

Avoid retaining prohibited personal information merely
to support debugging or investigation.

Record sanitized rejection reasons without exposing
the detected sensitive values.

## Tenant ownership

All tenant-owned data must have explicit ownership.

Enforce authorized tenant boundaries across:

- Source registration.
- Documents and document versions.
- Structured operational facts.
- Document chunks and embeddings.
- Knowledge releases.
- Processing jobs.
- Storage and caches.
- Evaluation artifacts.

Tenant identity must be resolved through trusted
server-side context and authorization.

## Data storage

Use the approved repository data directory structure.

Raw, intermediate and processed datasets must remain
outside version control where existing policies prohibit them.

Never commit patient information, credentials or
unauthorized hospital documents.

Published knowledge must be traceable to authorized
source versions.

Storage permissions must follow least privilege.

## Conversation privacy

Users may attempt to submit personal or medical
information even when the chatbot is administrative.

The interface must discourage unnecessary disclosure
of personal and medical information.

Do not persist raw conversation content by default
during MVP development.

Operational logs must exclude:

- Raw prompts and responses.
- Patient identifiers.
- Document contents.
- Credentials and authentication information.
- Unnecessary personal information.

Any future conversation retention requires explicit
purpose, authorization, access controls and deletion rules.

## External processing

External AI providers, OCR services and experimental
environments require explicit approval.

Before transmitting permitted data, evaluate:

- Provider data handling terms.
- Retention and model training policies.
- Processing location.
- Access and deletion controls.
- Commercial usage rights.
- Security and operational risks.

Google Colab is restricted to approved experiments
using synthetic or authorized non-confidential data.

Never upload credentials or confidential datasets.

## Retention

Retain only data required for approved engineering
and operational purposes.

Define retention periods by data category before
persistent production storage is introduced.

Temporary processing files must be removed when
their approved processing purpose is complete.

Indefinite retention is not the default.

Documented retention schedules and backup expiry
procedures are required before commercial deployment.

## Deletion and permission revocation

Support authorized removal of source information.

Deletion must account for applicable:

- Raw snapshots.
- Extracted documents.
- Structured facts.
- Document chunks.
- Embeddings.
- Search indexes.
- Caches.
- Published knowledge releases.
- Evaluation artifacts.
- Backup retention and expiry.

Revoked or withdrawn information must become unavailable
to retrieval without waiting for physical backup expiry.

Rollback must not restore revoked or prohibited content.

Do not claim deletion completion without verifying the
applicable storage and retrieval boundaries.

## Data integrity

Record source provenance and SHA-256 fingerprints.

Maintain stable document and version identities.

Content hashes support integrity and change detection;
they do not establish source authenticity or accuracy.

Only authorized and reviewed knowledge may be published.

## Incident handling

If prohibited or unauthorized information is detected:

1. Stop the affected processing operation.
2. Prevent further disclosure or publication.
3. Restrict affected data access.
4. Report the incident using sanitized information.
5. Assess the affected processing and storage boundaries.
6. Perform authorized containment and remediation.
7. Verify that affected content is unavailable to retrieval.
8. Record corrective action without reproducing sensitive data.

## Verification requirements

Applicable implementations require tests for:

- Unauthorized data rejection.
- Unknown classification rejection.
- Privacy validation failure handling.
- Tenant ownership enforcement.
- Publication authorization.
- Sensitive logging prevention.
- Source revocation and retirement.
- Deletion and rollback behavior.
- External transmission restrictions.

Test cases must use synthetic information.

## Commercial release restrictions

Production processing requires additional institutional,
legal, privacy and infrastructure review.

Retention schedules, contractual responsibilities,
incident response and tenant offboarding must be defined.

No regulatory compliance or production readiness
claim is established by this policy alone.

## References

- docs/security/security-baseline.md
- docs/security/security-control-inventory.md
- docs/architecture/security-architecture.md
- docs/architecture/knowledge-data-architecture.md
- docs/architecture/rag-architecture-strategy.md
- docs/adr/ADR-004-knowledge-architecture-strategy.md
- docs/product/commercial-product-strategy.md
