# Dependency Security Audit

Document ID: MED-SEC-DEP-001
Version: 1.0
Audit Date: 2026-12-09
Milestone: MED-TASK-003.09C.6C

## Purpose

Assess known vulnerabilities and adverse project statuses
in MediNexus AI Python dependencies using independent
scanner implementations.

## Verified Environment

- Project version: 0.1.0
- Python: 3.12.16
- UV: 0.13.8
- Pip-audit: 2.10.1
- Installed environment packages: 66
- Unique third-party packages: 65

## Audit Results

| Scope | Packages audited | Known vulnerabilities |
|---|---:|---:|
| Production dependencies | 16 | 0 |
| Development dependencies | 53 | 0 |
| Combined dependencies | 65 | 0 |
| Secondary installed-environment audit | 65 | 0 |

All three native UV audit scopes reported zero adverse
project statuses.

The interactive audit commands returned exit code zero.

Production and development scopes share dependencies.
Their package counts must not be added together.

## Local Package Exclusion

The secondary scanner skipped medinexus-ai version 0.1.0
because the private local package is not available on PyPI.

This is a documented scanner coverage limitation,
not a vulnerability suppression or security exemption.

## Evidence Reference

Audit run:

    20261208T201651Z-6ba822a4

Evidence directory:

    reports/dependency-audit/20261208T201651Z-6ba822a4/

Evidence artifacts:

- production-audit.json
- development-audit.json
- complete-audit.json
- pip-audit.json
- dependency-audit-manifest.json

The manifest records four report fingerprints and two
configuration fingerprints.

Generated evidence is retained locally and excluded
from Git.

## Reference Security Evidence

    20261208T200812Z-c597a81f

The lockfile and project configuration fingerprints
match the reference security evidence manifest.

## Remediation Decision

No dependency remediation was indicated by this audit.

No dependency upgrades, downgrades, removals or
vulnerability suppressions were required.

## Repeatable Audit Commands

    uv pip check

    uv audit --locked --no-dev --no-default-groups --service-format osv

    uv audit --locked --only-dev --service-format osv

    uv audit --locked --service-format osv

    uv run --locked pip-audit --vulnerability-service pypi

Review all scanner results and exit codes before
promoting a release candidate.

## Maintenance Policy

- Repeat audits when dependencies change.
- Repeat audits before release promotion.
- Review new security advisories regularly.
- Assess findings before applying dependency updates.
- Preserve historical audit evidence.
- Do not suppress findings without documented review.
- Validate generated reports and configuration integrity.
- Re-run regression tests after dependency changes.

## Known Limitations

Native UV audit is experimental and its JSON schema
may change in future versions.

OSV and PyPI advisory services provide point-in-time
coverage of known vulnerability information.

These scanners do not establish the security of
private application code, infrastructure or AI systems.

SHA-256 fingerprints establish consistency with the
recorded manifest, not independent authenticity.

The OpenTelemetry deprecation warning remains tracked
separately under MED-DEBT-001.

## Release Restrictions

This dependency audit does not grant hospital production
deployment authorization or regulatory certification.

Real patient information remains prohibited until
applicable production security controls are implemented
and assessed.

## Next Milestone

MED-TASK-003.09D: OpenTelemetry warning investigation.
