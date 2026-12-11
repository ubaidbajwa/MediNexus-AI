# Software Bill of Materials

## Purpose

Maintain dependency transparency, software supply chain
security and engineering traceability.

## Verified baseline

- SBOM run: 20261208T204458Z-95d4e4f9
- Security evidence run: 20261208T203924Z-bfa56d12
- Format: CycloneDX 1.5
- Production components: 16
- Complete components: 65
- Additional components: 49
- Production graph records: 17
- Complete graph records: 66

## Evidence files

Location: reports/sbom/20261208T204458Z-95d4e4f9/

- production-sbom.cdx.json
- complete-sbom.cdx.json
- license-inventory.json
- license-assessment.json
- sbom-evidence-manifest.json

## Verification history

Both SBOM files passed strict schema validation.
Three negative validation controls passed.
Production distribution hashes matched: 50.
Complete distribution hashes matched: 294.
Dependency references and graph connectivity passed.

These results are historical and are not rerun here.

## Integrity and retention

Evidence uses SHA-256 fingerprints and file sizes.
Generated local reports are excluded from Git.
Approved release evidence requires controlled storage.
Fingerprints are not digital signatures.

## Regeneration triggers

Regenerate after dependency configuration, lockfile,
dependency group or relevant tooling changes.
Regenerate for each release candidate.

## Limitations

The SBOM covers locked Python dependencies only.
Frontend, operating system, container and model inventories
require separate assessment.

The UV exporter is experimental.
The schema validator was not fully hermetic.
Hash comparison is not independent binary verification.
License assessment is not legal certification.

Engineering evidence: VERIFIED.
Commercial release approval: PENDING.
