"""Regression tests for historical and current evidence contracts."""

from __future__ import annotations

import runpy
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
CONTRACT = runpy.run_path(str(ROOT / "scripts/evidence_contract.py"))
GENERATOR = runpy.run_path(str(ROOT / "scripts/generate-test-evidence.py"))
SYNCHRONIZER = runpy.run_path(str(ROOT / "scripts/sync-security-documentation.py"))


def historical_manifest() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "project": "MediNexus AI",
        "task_id": "MED-TASK-003.08F.6F.2A",
        "run_id": "20261208T221523Z-26d6d7c8",
        "status": "passed",
        "started_at_utc": "2026-12-08T22:15:23+00:00",
        "completed_at_utc": "2026-12-08T22:15:47+00:00",
        "environment": {
            "python": "3.12.16",
            "operating_system": "Windows",
            "architecture": "AMD64",
        },
        "package_versions": {},
        "tests": {
            "tests": 319,
            "passed": 319,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
        },
        "coverage": {
            "statements": 514,
            "covered_statements": 514,
            "missing_statements": 0,
            "statement_coverage_percent": 100.0,
            "branches": 130,
            "covered_branches": 130,
            "missing_branches": 0,
            "partial_branches": 0,
            "branch_coverage_percent": 100.0,
            "combined_coverage_percent": 100.0,
        },
        "ruff": {"passed": True, "findings": 0},
        "source_fingerprints": {},
        "report_fingerprints": {},
        "limitations": [],
    }


def test_historical_schema_remains_accepted() -> None:
    validate = CONTRACT["validate_manifest"]
    assert validate(historical_manifest())["schema_version"] == "1.0"


def test_current_schema_requires_scanner_and_mypy_evidence() -> None:
    payload = historical_manifest()
    payload["schema_version"] = "2.0"
    payload["tests"] = {
        "tests": 403,
        "passed": 403,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
    }
    payload["application_coverage"] = {
        "scope": "medinexus",
        "statements": 514,
        "covered_statements": 514,
        "branches": 130,
        "covered_branches": 130,
    }
    scanner = {
        "passed": True,
        "indexed_paths": 20,
        "indexed_blobs": 20,
        "scanner_tests": 78,
    }
    payload["scanner_coverage"] = scanner
    payload["repository_security"] = scanner
    payload["mypy"] = {"passed": True, "errors": 0}
    payload["pre_commit_integration"] = {
        "passed": True,
        "configured_hooks": 5,
        "synthetic_commits": 1,
    }
    assert CONTRACT["validate_manifest"](payload)["schema_version"] == "2.0"
    del payload["mypy"]
    with pytest.raises(ValidationError):
        CONTRACT["validate_manifest"](payload)


def test_test_evidence_rejects_reduction_failures_and_skips(tmp_path: Path) -> None:
    report = tmp_path / "pytest-results.xml"
    validate = GENERATOR["validate_test_results"]
    for count, skipped, failure in ((402, 0, 0), (403, 1, 0), (403, 0, 1)):
        report.write_text(
            (
                f'<testsuite tests="{count}" failures="{failure}" '
                f'errors="0" skipped="{skipped}">'
            )
            + "".join("<testcase />" for _ in range(count))
            + "</testsuite>",
            encoding="utf-8",
        )
        with pytest.raises(RuntimeError):
            validate(tmp_path)


def test_help_is_read_only_and_sync_requires_explicit_run_id() -> None:
    before = set((ROOT / "reports/security-evidence").iterdir())
    for script in (
        "scripts/generate-test-evidence.py",
        "scripts/sync-security-documentation.py",
    ):
        result = subprocess.run(  # noqa: S603
            [sys.executable, str(ROOT / script), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        assert "usage:" in result.stdout.lower()
    assert set((ROOT / "reports/security-evidence").iterdir()) == before
    with pytest.raises(SystemExit):
        SYNCHRONIZER["main"]()


def test_historical_document_content_is_preserved_by_current_section_sync() -> None:
    sync = SYNCHRONIZER["managed_current_section"]
    content = "Historical baseline: 319 tests.\n"
    updated = sync(content, "Current baseline: 396 tests.")
    assert "Historical baseline: 319 tests." in updated
    assert "Current baseline: 396 tests." in updated


def test_current_section_sync_is_idempotent() -> None:
    sync = SYNCHRONIZER["managed_current_section"]
    once = sync("Historical evidence.\n", "Current evidence A.")
    twice = sync(once, "Current evidence B.")
    assert twice.count("<!-- MED-SEC-CURRENT:BEGIN -->") == 1
    assert "Current evidence A." not in twice
    assert "Historical evidence." in twice


def test_current_section_sync_collapses_duplicate_blocks() -> None:
    sync = SYNCHRONIZER["managed_current_section"]
    begin = "<!-- MED-SEC-CURRENT:BEGIN -->"
    end = "<!-- MED-SEC-CURRENT:END -->"
    content = f"Before\n{begin}\nOld A\n{end}\nMiddle\n{begin}\nOld B\n{end}\nAfter"
    updated = sync(content, "Fresh evidence")
    assert updated.count(begin) == 1
    assert "Middle" in updated
    assert "Old A" not in updated and "Old B" not in updated
    assert "Before" in updated and "After" in updated
