"""Shared data contracts for security verification evidence.

Task: MED-TASK-003.09B.3C.

These contracts validate evidence structure, not independent authenticity.
"""

from typing import Literal

from pydantic import TypeAdapter
from typing_extensions import TypedDict


class TestMetrics(TypedDict):
    """Permanent regression test execution metrics."""

    tests: int
    passed: int
    failures: int
    errors: int
    skipped: int


class CoverageMetrics(TypedDict):
    """Exact statement and branch coverage metrics."""

    statements: int
    covered_statements: int
    missing_statements: int
    statement_coverage_percent: float
    branches: int
    covered_branches: int
    missing_branches: int
    partial_branches: int
    branch_coverage_percent: float
    combined_coverage_percent: float


class RuffMetrics(TypedDict):
    """Static code-quality verification result."""

    passed: bool
    findings: int


class MyPyMetrics(TypedDict):
    """Static type verification result."""

    passed: bool
    errors: int


class RepositorySecurityMetrics(TypedDict):
    """Indexed repository scanner verification result."""

    passed: bool
    indexed_paths: int
    indexed_blobs: int
    scanner_tests: int


class ApplicationCoverageMetrics(TypedDict):
    """Coverage for the medinexus application package."""

    scope: Literal["medinexus"]
    statements: int
    covered_statements: int
    branches: int
    covered_branches: int


class EnvironmentDetails(TypedDict):
    """Verification execution environment."""

    python: str
    operating_system: str
    architecture: str


class ReportFingerprint(TypedDict):
    """Generated evidence file fingerprint."""

    sha256: str
    size_bytes: int


class CoverageMetadata(TypedDict):
    """Required coverage report metadata."""

    branch_coverage: bool


class CoverageTotals(TypedDict):
    """Required fields from the coverage JSON report."""

    num_statements: int
    covered_lines: int
    missing_lines: int
    num_branches: int
    covered_branches: int
    missing_branches: int
    num_partial_branches: int
    percent_covered: float


class CoverageReport(TypedDict):
    """Required coverage report structure."""

    meta: CoverageMetadata
    totals: CoverageTotals


class HistoricalEvidenceManifest(TypedDict):
    """Structured security verification manifest."""

    schema_version: Literal["1.0"]
    project: str
    task_id: str
    run_id: str
    status: Literal["passed"]
    started_at_utc: str
    completed_at_utc: str
    environment: EnvironmentDetails
    package_versions: dict[str, str]
    tests: TestMetrics
    coverage: CoverageMetrics
    ruff: RuffMetrics
    source_fingerprints: dict[str, str]
    report_fingerprints: dict[str, ReportFingerprint]
    limitations: list[str]


class CurrentEvidenceManifest(TypedDict):
    """Current verification evidence with reviewed baseline and tooling."""

    schema_version: Literal["2.0"]
    project: str
    task_id: str
    run_id: str
    status: Literal["passed"]
    started_at_utc: str
    completed_at_utc: str
    environment: EnvironmentDetails
    package_versions: dict[str, str]
    tests: TestMetrics
    coverage: CoverageMetrics
    application_coverage: ApplicationCoverageMetrics
    scanner_coverage: RepositorySecurityMetrics
    ruff: RuffMetrics
    mypy: MyPyMetrics
    repository_security: RepositorySecurityMetrics
    pre_commit_integration: dict[str, object]
    source_fingerprints: dict[str, str]
    report_fingerprints: dict[str, ReportFingerprint]
    limitations: list[str]


EvidenceManifest = HistoricalEvidenceManifest | CurrentEvidenceManifest


MANIFEST_ADAPTER: TypeAdapter[EvidenceManifest] = TypeAdapter(EvidenceManifest)

COVERAGE_ADAPTER: TypeAdapter[CoverageReport] = TypeAdapter(CoverageReport)


def validate_manifest(payload: object) -> EvidenceManifest:
    """Validate evidence data before serialization."""

    return MANIFEST_ADAPTER.validate_python(
        payload,
        strict=True,
    )


def validate_manifest_json(payload: str) -> EvidenceManifest:
    """Validate serialized evidence before consumption."""

    return MANIFEST_ADAPTER.validate_json(
        payload,
        strict=True,
    )


def validate_coverage_json(payload: str) -> CoverageReport:
    """Validate the required coverage report fields."""

    return COVERAGE_ADAPTER.validate_json(
        payload,
        strict=True,
    )
