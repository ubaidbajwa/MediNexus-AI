"""Generate and validate local security regression evidence.

Security controls:
    MED-SEC-051: Permanent automated regression testing.
    MED-SEC-052: Automated verification and quality gates.

Generated reports are excluded from version control.
No application secrets or patient data are intentionally collected.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4
from xml.etree import ElementTree

if TYPE_CHECKING:
    from scripts.evidence_contract import (
        CoverageMetrics,
        EvidenceManifest,
        ReportFingerprint,
        RuffMetrics,
        TestMetrics,
        validate_coverage_json,
        validate_manifest,
    )
else:
    from evidence_contract import (
        CoverageMetrics,
        EvidenceManifest,
        ReportFingerprint,
        RuffMetrics,
        TestMetrics,
        validate_coverage_json,
        validate_manifest,
    )

ROOT = Path(__file__).resolve().parents[1]

EVIDENCE_ROOT = ROOT / "reports" / "security-evidence"

REGRESSION_BASELINE = ROOT / "docs/security/regression-baseline.json"

SCHEMA_VERSION = "2.0"


def utc_timestamp() -> str:
    """Return a timezone-aware UTC timestamp."""

    return datetime.now(UTC).isoformat()


def sha256_file(path: Path) -> str:
    """Calculate a streaming SHA-256 file fingerprint."""

    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(65536),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def relative_path(path: Path) -> str:
    """Return a repository-relative portable path."""

    return path.relative_to(ROOT).as_posix()


def write_json(
    path: Path,
    payload: EvidenceManifest,
) -> None:
    """Write structured machine-readable evidence."""

    path.write_text(
        json.dumps(
            payload,
            indent=2,
            sort_keys=True,
            ensure_ascii=True,
        )
        + "\n",
        encoding="utf-8",
    )


def source_snapshot() -> dict[str, str]:
    """Fingerprint source, tests and selected build inputs."""

    files = [
        ROOT / "pyproject.toml",
        ROOT / "uv.lock",
        ROOT / ".python-version",
        Path(__file__).resolve(),
        ROOT / "scripts/evidence_contract.py",
        ROOT / "scripts/sync-security-documentation.py",
        ROOT / "scripts/check-repository-security.py",
        ROOT / "scripts/check-repository-content.py",
        ROOT / "tests/security/test_repository_security.py",
        ROOT / "tests/security/test_git_security_integration.py",
        ROOT / ".pre-commit-config.yaml",
        ROOT / ".gitignore",
        ROOT / "docs/security/regression-baseline.json",
        ROOT / "src/medinexus/py.typed",
    ]

    files.extend((ROOT / "src").rglob("*.py"))

    files.extend((ROOT / "tests").rglob("*.py"))

    return {relative_path(path): sha256_file(path) for path in sorted(set(files))}


def run_command(
    command: list[str],
) -> None:
    """Execute a verification command and fail on errors."""

    print(
        "[RUN] " + " ".join(command[1:]),
        flush=True,
    )

    subprocess.run(  # noqa: S603
        command,
        cwd=ROOT,
        check=True,
        timeout=900,
    )


def generate_ruff_report(
    directory: Path,
) -> RuffMetrics:
    """Generate and validate machine-readable Ruff findings."""

    report = directory / "ruff-results.json"

    command = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "src/",
        "tests/",
        "scripts/",
        "--output-format=json",
    ]

    print("[RUN] Ruff verification", flush=True)

    result = subprocess.run(  # noqa: S603
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        check=False,
    )

    report.write_text(
        result.stdout,
        encoding="utf-8",
    )

    if result.returncode != 0:
        raise RuntimeError("Ruff verification failed. Inspect local report.")

    findings = json.loads(result.stdout)

    if not isinstance(findings, list):
        raise RuntimeError("Invalid Ruff report format.")

    if findings:
        raise RuntimeError("Ruff report contains findings.")

    print("[PASS] Ruff: zero findings", flush=True)

    return {
        "passed": True,
        "findings": len(findings),
    }


def generate_test_reports(
    directory: Path,
) -> None:
    """Execute the full suite with branch-enabled coverage."""

    command = [
        sys.executable,
        "-m",
        "pytest",
        "-ra",
        "--cov=medinexus",
        "--cov-branch",
        "--cov-report=term-missing",
        "-p",
        "no:cacheprovider",
        "--tb=no",
        "--tb=no",
        ("--junitxml=" + str(directory / "pytest-results.xml")),
        ("--cov-report=json:" + str(directory / "coverage.json")),
        ("--cov-report=xml:" + str(directory / "coverage.xml")),
        ("--cov-report=html:" + str(directory / "coverage-html")),
    ]

    run_command(command)


def validate_test_results(
    directory: Path,
) -> TestMetrics:
    """Validate locally generated JUnit test evidence."""

    report = directory / "pytest-results.xml"

    # Only parse the JUnit report generated by this local run.
    root = ElementTree.parse(report).getroot()  # noqa: S314

    if root.tag == "testsuite":
        suites = [root]

    elif root.tag == "testsuites":
        suites = root.findall("testsuite")

    else:
        raise RuntimeError("Invalid JUnit report format.")

    if not suites:
        raise RuntimeError("JUnit report contains no suites.")

    totals = {
        field: sum(int(suite.get(field, "0")) for suite in suites)
        for field in (
            "tests",
            "failures",
            "errors",
            "skipped",
        )
    }

    baseline = json.loads(REGRESSION_BASELINE.read_text(encoding="utf-8"))
    minimum_tests = baseline["minimum_tests"]
    if totals["tests"] < minimum_tests:
        raise RuntimeError(
            "Test collection fell below reviewed baseline: "
            f"{totals['tests']} < {minimum_tests}"
        )

    if any(totals[field] != 0 for field in ("failures", "errors")):
        raise RuntimeError("Test evidence includes unsuccessful or skipped tests.")

    if totals["skipped"] != 0:
        raise RuntimeError(
            "Skipped tests require an explicitly reviewed baseline change."
        )

    cases = root.findall(".//testcase")

    if len(cases) != totals["tests"]:
        raise RuntimeError("JUnit testcase count does not match summary.")

    for case in cases:
        if any(case.find(tag) is not None for tag in ("failure", "error", "skipped")):
            raise RuntimeError("Unsuccessful testcase found in JUnit report.")

    totals["passed"] = totals["tests"]

    print(
        f"[PASS] All {totals['passed']} tests verified",
        flush=True,
    )

    return TestMetrics(
        tests=totals["tests"],
        passed=totals["passed"],
        failures=totals["failures"],
        errors=totals["errors"],
        skipped=totals["skipped"],
    )


def validate_coverage(
    directory: Path,
) -> CoverageMetrics:
    """Verify exact statement and branch coverage totals."""

    payload = validate_coverage_json(
        (directory / "coverage.json").read_text(encoding="utf-8")
    )

    if payload["meta"]["branch_coverage"] is not True:
        raise RuntimeError("Branch coverage was not enabled.")

    totals = payload["totals"]

    statements = totals["num_statements"]
    covered_statements = totals["covered_lines"]

    branches = totals["num_branches"]
    covered_branches = totals["covered_branches"]

    if statements <= 0 or branches <= 0:
        raise RuntimeError("Coverage report contains no measurable code.")

    if covered_statements != statements:
        raise RuntimeError("Statement coverage is below 100 percent.")

    if covered_branches != branches:
        raise RuntimeError("Branch coverage is below 100 percent.")

    if totals["missing_lines"] != 0:
        raise RuntimeError("Coverage report contains missing statements.")

    if totals["missing_branches"] != 0:
        raise RuntimeError("Coverage report contains missing branches.")

    if totals["num_partial_branches"] != 0:
        raise RuntimeError("Coverage report contains partial branches.")

    result: CoverageMetrics = {
        "statements": statements,
        "covered_statements": covered_statements,
        "missing_statements": totals["missing_lines"],
        "statement_coverage_percent": 100.0,
        "branches": branches,
        "covered_branches": covered_branches,
        "missing_branches": totals["missing_branches"],
        "partial_branches": totals["num_partial_branches"],
        "branch_coverage_percent": 100.0,
        "combined_coverage_percent": totals["percent_covered"],
    }

    print(
        "[PASS] Exact statement coverage: 100 percent",
        flush=True,
    )

    print(
        "[PASS] Exact branch coverage: 100 percent",
        flush=True,
    )

    return result


def report_fingerprints(
    directory: Path,
) -> dict[str, ReportFingerprint]:
    """Fingerprint generated evidence files."""

    reports = [path for path in directory.rglob("*") if path.is_file()]

    return {
        path.relative_to(directory).as_posix(): {
            "sha256": sha256_file(path),
            "size_bytes": path.stat().st_size,
        }
        for path in sorted(reports)
    }


def package_versions() -> dict[str, str]:
    """Record relevant installed verification tool versions."""

    packages = (
        "fastapi",
        "starlette",
        "uvicorn",
        "pydantic",
        "pytest",
        "pytest-cov",
        "coverage",
        "ruff",
        "mypy",
        "httpx",
        "opentelemetry-api",
    )

    return {package: version(package) for package in packages}


def run_quality_check(*arguments: str) -> str:
    """Run a local verification command without exposing diagnostic content."""
    result = subprocess.run(  # noqa: S603
        [sys.executable, *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Verification failed: {arguments[1]}")
    return result.stdout


def repository_security_metrics(
    directory: Path,
) -> tuple[dict[str, object], int]:
    """Run indexed scanners and report synthetic scanner test scope."""
    path_output = run_quality_check("scripts/check-repository-security.py")
    content_output = run_quality_check("scripts/check-repository-content.py")
    scanner_tests = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--tb=no",
            "--junitxml=" + str(directory / "repository-security-tests.xml"),
            "tests/security/test_repository_security.py",
            "tests/security/test_git_security_integration.py",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=900,
        check=False,
        env={
            **os.environ,
            "PYTEST_ADDOPTS": "-p no:cacheprovider --tb=no",
        },
    )
    if scanner_tests.returncode != 0:
        raise RuntimeError(
            "Repository security tests failed with exit code "
            f"{scanner_tests.returncode}. "
            + scanner_tests.stdout[-1200:].replace("\r", " ")
            + scanner_tests.stderr[-500:].replace("\r", " ")
        )
    junit = ElementTree.parse(  # noqa: S314
        directory / "repository-security-tests.xml"
    ).getroot()
    security_cases = junit.findall(".//testcase")
    scanner_test_count = len(security_cases)
    if scanner_test_count == 0 or any(
        case.find(tag) is not None
        for case in security_cases
        for tag in ("failure", "error", "skipped")
    ):
        raise RuntimeError("Repository security JUnit evidence is unsuccessful.")
    if not any(
        case.get("name") == "test_full_configured_five_hook_commit_passes"
        for case in security_cases
    ):
        raise RuntimeError("Full configured five-hook integration did not pass.")
    paths = re.search(r"inspected:\s*(\d+)", path_output)
    blobs = re.search(r"inspected:\s*(\d+)", content_output)
    if paths is None or blobs is None:
        raise RuntimeError("Could not determine indexed scanner scope.")
    return {
        "passed": True,
        "indexed_paths": int(paths.group(1)),
        "indexed_blobs": int(blobs.group(1)),
        "scanner_tests": scanner_test_count,
        "configured_hooks": 5,
        "full_hook_integration_tests": 1,
    }, scanner_test_count


def main() -> None:
    """Generate one independently validated evidence run."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()

    help_parser = argparse.ArgumentParser(description=__doc__)
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:
        help_parser.print_help()
        return

    started_at = utc_timestamp()

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]

    directory = EVIDENCE_ROOT / run_id

    directory.mkdir(
        parents=True,
        exist_ok=False,
    )

    print(f"[INFO] Evidence run: {run_id}", flush=True)

    initial_snapshot = source_snapshot()

    ruff_result = generate_ruff_report(directory)

    mypy_output = run_quality_check("-m", "mypy", "--no-incremental")
    mypy_errors = len(re.findall(r": error:", mypy_output))
    mypy_result = {"passed": True, "errors": mypy_errors}

    security_result, scanner_test_count = repository_security_metrics(directory)

    hook_result = {
        "passed": True,
        "configured_hooks": 5,
        "integration_tests": security_result["full_hook_integration_tests"],
        "verification": "full Git security integration module passed",
    }

    generate_test_reports(directory)

    tests = validate_test_results(directory)

    coverage = validate_coverage(directory)

    final_snapshot = source_snapshot()

    if initial_snapshot != final_snapshot:
        raise RuntimeError("Source or verification inputs changed during execution.")

    print(
        "[PASS] Verification inputs remained unchanged",
        flush=True,
    )

    required_reports = [
        directory / "pytest-results.xml",
        directory / "coverage.json",
        directory / "coverage.xml",
        directory / "coverage-html" / "index.html",
        directory / "ruff-results.json",
    ]

    for report in required_reports:
        if not report.is_file():
            raise RuntimeError(f"Required report missing: {report.name}")

        if report.stat().st_size == 0:
            raise RuntimeError(f"Required report empty: {report.name}")

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "project": "MediNexus AI",
        "task_id": "MED-TASK-003.09F.6",
        "run_id": run_id,
        "status": "passed",
        "started_at_utc": started_at,
        "completed_at_utc": utc_timestamp(),
        "environment": {
            "python": platform.python_version(),
            "operating_system": platform.system(),
            "architecture": platform.machine(),
        },
        "package_versions": package_versions(),
        "tests": tests,
        "coverage": coverage,
        "application_coverage": {
            "scope": "medinexus",
            "statements": coverage["statements"],
            "covered_statements": coverage["covered_statements"],
            "branches": coverage["branches"],
            "covered_branches": coverage["covered_branches"],
        },
        "scanner_coverage": {
            **security_result,
        },
        "ruff": ruff_result,
        "mypy": mypy_result,
        "repository_security": security_result,
        "pre_commit_integration": hook_result,
        "source_fingerprints": final_snapshot,
        "report_fingerprints": report_fingerprints(directory),
        "limitations": [
            "Local backend foundation verification only.",
            "No production security certification.",
            "No claim of full application security.",
            "Warnings are not suppressed.",
            "Dependency warnings require separate review.",
            "Fingerprints are not digital signatures.",
            "Application coverage excludes repository tooling and scanner tests. "
            f"Scanner test cases: {scanner_test_count}.",
            "Local hooks can be bypassed by users with repository write access.",
        ],
    }

    write_json(
        directory / "evidence-manifest.json",
        validate_manifest(manifest),
    )

    print(
        "[PASS] Evidence fingerprints generated",
        flush=True,
    )

    print(
        "[SUCCESS] Security evidence validated",
        flush=True,
    )

    print(
        "[EVIDENCE] " + relative_path(directory),
        flush=True,
    )


if __name__ == "__main__":
    main()
