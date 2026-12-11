# Static Type Safety Baseline

Document ID: MED-ENG-TYPE-001
Project: MediNexus AI
Milestone: MED-TASK-003.09B.4.2

## 1. Purpose

This document records the verified static type safety
baseline for the MediNexus AI Python backend, regression
tests and engineering automation.

## 2. Verified Source Scope

| Component | Python source files | Policy |
|---|---:|---|
| Production application | 23 | Strict |
| Regression tests and fixtures | 16 | Balanced |
| Engineering automation | 3 | Strict |
| Total | 42 | Unified verification |

## 3. Permanent Type Checking Configuration

- Python target version: 3.12.
- Central configuration: pyproject.toml.
- Unified MyPy source discovery enabled.
- Explicit package bases enabled.
- Namespace package discovery enabled.
- Pydantic MyPy plugin enabled.
- Production strict checking enabled.
- Engineering automation strict checking enabled.
- Test function body checking enabled.
- Unreachable code warnings enabled.
- Unused type-ignore warnings enabled.
- Global missing-import suppression disabled.
- PEP 561 typed-package marker included.

Typed-package marker:

    src/medinexus/py.typed

## 4. Intentional Test Exceptions

Four narrowly scoped type-ignore comments preserve
negative immutability tests for:

- RateLimitDecision.
- Settings.
- ErrorDetail.
- ErrorResponse.

These tests intentionally attempt prohibited runtime
mutations and verify that immutability is enforced.

A test-only callable boundary permits dynamic Settings
constructor inputs for configuration rejection tests.

These exceptions do not disable production type checking.

## 5. Engineering Automation Contracts

Shared evidence contracts are maintained in:

    scripts/evidence_contract.py

The following automation scripts use those contracts:

    scripts/generate-test-evidence.py
    scripts/sync-security-documentation.py

TypedDict structures define static evidence contracts.

Pydantic TypeAdapter validation checks evidence data
structures at runtime.

Both automation modules retain direct-script execution
compatibility and unified static type checking.

## 6. Verified Quality Baseline

| Metric | Result |
|---|---:|
| Unified MyPy source files | 42 |
| MyPy errors | 0 |
| Ruff findings | 0 |
| Permanent regression tests | 319 |
| Passed regression tests | 319 |
| Failed regression tests | 0 |
| Skipped regression tests | 0 |
| Executable statements | 514 |
| Covered statements | 514 |
| Measured branches | 130 |
| Covered branches | 130 |
| Missing statements | 0 |
| Missing branches | 0 |
| Partial branches | 0 |
| Statement coverage | 100% |
| Branch coverage | 100% |

## 7. Evidence Reference

Verified evidence run:

    20261208T200812Z-c597a81f

Evidence directory:

    reports/security-evidence/20261208T200812Z-c597a81f/

Independent verification results:

- Evidence integrity checks: 9 passed.
- Source fingerprints verified: 46.
- Report fingerprints verified: 36.
- Evidence contract behavioral checks: 8 previously passed.

The evidence manifest records SHA-256 fingerprints for
verification inputs and generated reports.

## 8. Reproducible Verification Commands

Run from the repository root:

    uv sync --locked

    uv pip check

    uv run --locked ruff check src/ tests/ scripts/

    uv run --locked mypy --no-incremental

    uv run --locked pytest --cov=medinexus --cov-branch --cov-report=term-missing

    uv run --locked python scripts/generate-test-evidence.py

Documentation synchronization must only follow successful
evidence generation and integrity verification.

    uv run --locked python scripts/sync-security-documentation.py

## 9. Maintenance Policy

New production code must satisfy strict type checking.

Engineering automation must preserve typed interfaces.

New tests must satisfy the configured test typing policy.

New type-ignore comments require a documented rationale
and must use narrowly scoped diagnostic codes.

Coverage and regression count changes must be reviewed
before updating milestone-specific evidence requirements.

Historical evidence runs must not be rewritten to reflect
new source versions.

## 10. Known Limitations

Regression test modules do not yet enforce every strict
MyPy rule.

Pydantic constructor input typing is intentionally relaxed
to support runtime validation boundaries.

Evidence fingerprints demonstrate consistency with the
recorded manifest, not independently signed authenticity.

The unified MyPy result is verified separately and is not
yet stored as a fingerprinted report in this evidence run.

Temporary evidence validation checks are not yet part of
the permanent regression suite.

MED-DEBT-001 was technically resolved through the
FastAPI 0.165.2 patch upgrade.
See docs/engineering/MED-DEBT-001-resolution.md.

Complete measured coverage and static type checking do
not establish absence of vulnerabilities, regulatory
compliance or hospital production readiness.

## 11. Subsequent Engineering Gates

- Dependency vulnerability auditing.
- Dependency warning investigation.
- Software Bill of Materials generation.
- Pre-commit quality hooks.
- Unified automated quality gates.
- Engineering documentation closure.
- CI/CD foundation.

Real patient information must not be introduced before
the applicable privacy and deployment controls have
been implemented and independently assessed.
