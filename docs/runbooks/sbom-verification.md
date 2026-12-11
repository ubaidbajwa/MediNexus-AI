# SBOM Verification Runbook

## Preconditions

Run from the repository root.
Use the approved Python and UV versions.
Verify the dependency lockfile.
Create a new evidence directory.
Never overwrite approved historical evidence.

## Export commands

Production export:

    uv export --locked --no-dev --no-default-groups --format cyclonedx1.5

Complete export:

    uv export --locked --all-groups --format cyclonedx1.5

Capture original JSON output using explicit paths.
Review optional extras separately when introduced.

## Required validation

1. Validate strict CycloneDX schema.
2. Execute invalid-document negative controls.
3. Verify package names, versions and PURLs.
4. Compare locked dependency inventories.
5. Verify dependency graph connectivity.
6. Compare distribution hashes.
7. Extract and assess license metadata.
8. Generate the evidence manifest.
9. Independently verify fingerprints.

## Historical baseline

- Run: 20261208T204458Z-95d4e4f9
- Production components: 16
- Complete components: 65

Historical counts are not permanent requirements.

## Validator tooling

- Python 3.12.16
- cyclonedx-python-lib 11.14.0
- jsonschema 4.26.0

Establish a separately pinned and audited validator
environment before automated release gating.

## Failure handling

Stop the affected workflow when verification fails.
Preserve failure evidence and investigate the cause.
Never silently replace trusted fingerprints.

## Evidence retention

Exclude generated local reports from Git.
Retain approved release evidence in controlled storage.
Never include patient information or credentials.

Engineering verification does not authorize deployment.
