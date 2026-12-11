"""Synchronize verified security documentation."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from scripts.evidence_contract import (
        EvidenceManifest,
        validate_manifest_json,
    )
else:
    from evidence_contract import (
        EvidenceManifest,
        validate_manifest_json,
    )

ROOT = Path(__file__).resolve().parents[1]

SECURITY = ROOT / "docs/security"

BEGIN = "<!-- MED-SEC-FOUNDATION:BEGIN -->"
END = "<!-- MED-SEC-FOUNDATION:END -->"
CURRENT_BEGIN = "<!-- MED-SEC-CURRENT:BEGIN -->"
CURRENT_END = "<!-- MED-SEC-CURRENT:END -->"

STATUSES = {
    "LIVE-VERIFIED",
    "ASGI-VERIFIED",
    "CONFIGURED",
    "DOCUMENTED",
    "PLANNED",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def load_evidence(run_id: str) -> EvidenceManifest:
    require(
        re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{8}", run_id) is not None,
        "Invalid evidence run ID.",
    )
    run = ROOT / "reports/security-evidence" / run_id
    require(run.is_dir(), "Selected evidence run does not exist.")

    manifest = validate_manifest_json(read(run / "evidence-manifest.json"))

    require(
        manifest["status"] == "passed",
        "Evidence failed.",
    )

    tests = manifest["tests"]
    coverage = manifest["coverage"]

    if manifest["schema_version"] == "1.0":
        require(
            tests["tests"] == tests["passed"] == 319,
            "Historical test count mismatch.",
        )
    else:
        baseline = json.loads(
            (ROOT / "docs/security/regression-baseline.json").read_text(
                encoding="utf-8"
            )
        )
        require(
            tests["tests"] >= baseline["minimum_tests"],
            "Test count below reviewed baseline.",
        )
        current = cast(dict[str, object], manifest)
        mypy = current.get("mypy")
        repository_security = current.get("repository_security")
        pre_commit = current.get("pre_commit_integration")
        require(isinstance(mypy, dict), "MyPy evidence missing.")
        require(
            cast(dict[str, object], mypy).get("passed") is True
            and cast(dict[str, object], mypy).get("errors") == 0,
            "MyPy verification failed.",
        )
        require(
            isinstance(repository_security, dict)
            and repository_security.get("passed") is True,
            "Repository security verification failed.",
        )
        require(
            isinstance(pre_commit, dict)
            and pre_commit.get("passed") is True
            and pre_commit.get("configured_hooks") == 5
            and pre_commit.get("integration_tests") == 1,
            "Full configured five-hook integration missing.",
        )

    require(
        all(tests[key] == 0 for key in ("failures", "errors", "skipped")),
        "Unsuccessful tests.",
    )

    require(
        coverage["statements"] == coverage["covered_statements"] == 514,
        "Statement coverage mismatch.",
    )

    require(
        coverage["branches"] == coverage["covered_branches"] == 130,
        "Branch coverage mismatch.",
    )

    require(
        all(
            coverage[key] == 0
            for key in (
                "missing_statements",
                "missing_branches",
                "partial_branches",
            )
        ),
        "Incomplete coverage.",
    )

    require(
        manifest["ruff"]["passed"] is True and manifest["ruff"]["findings"] == 0,
        "Ruff verification failed.",
    )

    for name, expected in manifest["source_fingerprints"].items():
        require(
            digest(ROOT / name) == expected,
            f"Source mismatch: {name}",
        )

    for name, metadata in manifest["report_fingerprints"].items():
        path = run / name

        require(
            digest(path) == metadata["sha256"],
            f"Report mismatch: {name}",
        )

        require(
            path.stat().st_size == metadata["size_bytes"],
            f"Report size mismatch: {name}",
        )

    print("[PASS] Evidence and fingerprints verified")

    return manifest


def extract_controls(content: str) -> dict[str, str]:
    controls = {}

    for line in content.splitlines():
        if not re.match(r"^\|\s*MED-SEC-\d{3}\s*\|", line):
            continue

        columns = [value.strip() for value in line.strip("|").split("|")]

        control = columns[0]

        matches = [value for value in columns if value in STATUSES]

        require(
            control not in controls and len(matches) == 1,
            f"Invalid control row: {control}",
        )

        controls[control] = matches[0]

    expected = {f"MED-SEC-{number:03}" for number in range(1, 57)}

    require(
        set(controls) == expected,
        "Control registry mismatch.",
    )

    return controls


def update_inventory(
    content: str,
    controls: dict[str, str],
) -> str:
    extract_controls(content)

    lines = []

    for line in content.splitlines():
        if re.match(r"^\|\s*MED-SEC-\d{3}\s*\|", line):
            columns = line.strip("|").split("|")
            control = columns[0].strip()

            columns = [
                f" {controls[control]} " if value.strip() in STATUSES else value
                for value in columns
            ]

            line = "|" + "|".join(columns) + "|"

        line = re.sub(
            r"(?<![\w/])middleware/",
            "api/middleware/",
            line,
        )

        lines.append(line)

    updated = "\n".join(lines)

    require(
        extract_controls(updated) == controls,
        "Inventory synchronization failed.",
    )

    return updated


def managed_section(content: str, body: str) -> str:
    block = BEGIN + "\n" + body.strip() + "\n" + END

    starts = content.count(BEGIN)
    ends = content.count(END)

    require(
        starts == ends and starts <= 1,
        "Invalid documentation markers.",
    )

    if starts == 0:
        return content.rstrip() + "\n\n" + block + "\n"

    start = content.index(BEGIN)
    end = content.index(END)

    require(start < end, "Invalid marker order.")

    return content[:start] + block + content[end + len(END) :]


def managed_current_section(content: str, body: str) -> str:
    """Update a separate current-evidence block without changing history."""
    block = CURRENT_BEGIN + "\n" + body.strip() + "\n" + CURRENT_END
    starts = [match.start() for match in re.finditer(re.escape(CURRENT_BEGIN), content)]
    ends = [match.start() for match in re.finditer(re.escape(CURRENT_END), content)]
    require(len(starts) == len(ends), "Invalid current evidence markers.")
    if not starts:
        return content.rstrip() + "\n\n" + block + "\n"
    require(
        all(start < end for start, end in zip(starts, ends, strict=True))
        and all(left < right for left, right in zip(ends, starts[1:], strict=False)),
        "Invalid current evidence marker order.",
    )
    chunks: list[str] = []
    cursor = 0
    for index, (start, end) in enumerate(zip(starts, ends, strict=True)):
        chunks.append(content[cursor:start])
        if index == 0:
            chunks.append(block)
        cursor = end + len(CURRENT_END)
    chunks.append(content[cursor:])
    return "".join(chunks)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True, help="Explicit evidence run ID")
    arguments = parser.parse_args()
    manifest = load_evidence(arguments.run_id)

    trace = SECURITY / "security-test-traceability.md"
    inventory = SECURITY / "security-control-inventory.md"

    controls = extract_controls(read(trace))

    current_manifest = cast(dict[str, object], manifest)
    mypy = current_manifest.get("mypy", {})
    repository_security = current_manifest.get("repository_security", {})
    pre_commit_integration = current_manifest.get("pre_commit_integration", {})
    if not isinstance(mypy, dict):
        mypy = {}
    if not isinstance(repository_security, dict):
        repository_security = {}
    if not isinstance(pre_commit_integration, dict):
        pre_commit_integration = {}

    statement_values = manifest["coverage"]
    scanner_test_count = repository_security.get(
        "scanner_tests", "historical evidence unavailable"
    )
    mypy_error_count = mypy.get("errors", "historical evidence unavailable")
    hook_count = pre_commit_integration.get(
        "configured_hooks", "historical evidence unavailable"
    )
    scanner_coverage = current_manifest.get("scanner_coverage", {})
    if not isinstance(scanner_coverage, dict):
        scanner_coverage = {}

    current_evidence = f"""
## Verified Backend Security Testing Baseline

Task: {manifest["task_id"]}

Evidence run: {manifest["run_id"]}

Completed UTC: {manifest["completed_at_utc"]}

| Metric | Result |
|---|---:|
| Regression tests | {manifest["tests"]["tests"]} |
| Passed tests | {manifest["tests"]["passed"]} |
| Failed tests | 0 |
| Errors | 0 |
| Skipped tests | 0 |
| Stmts | {statement_values["covered_statements"]}/{statement_values["statements"]} |
| App statement coverage | {statement_values["statement_coverage_percent"]}% |
| App branches | {statement_values["covered_branches"]}/{statement_values["branches"]} |
| App branch coverage | {statement_values["branch_coverage_percent"]}% |
| Missing statements | 0 |
| Missing branches | 0 |
| Partial branches | 0 |
| Ruff findings | {manifest["ruff"]["findings"]} |
| MyPy errors | {mypy_error_count} |
| Repository scanner tests | {scanner_test_count} |
| Configured pre-commit hooks | {hook_count} |

## Current Verification - MED-TASK-003.09F.6

Evidence run: {manifest["run_id"]}

Regression tests: {manifest["tests"]["passed"]} passed.

Application statement coverage: {statement_values["statement_coverage_percent"]}%.

Application branch coverage: {statement_values["branch_coverage_percent"]}%.

Ruff findings: {manifest["ruff"]["findings"]}.

MyPy errors: {mypy_error_count}.

Repository scanner tests: {scanner_test_count}.

Indexed paths: {scanner_coverage.get("indexed_paths", "n/a")}.

Indexed blobs: {scanner_coverage.get("indexed_blobs", "n/a")}.

Full configured pre-commit integration: {hook_count} hooks.

Application coverage excludes scanner and tooling results.

Local hooks can be bypassed by repository writers.

AI permission evidence validates stored configuration only.

Runtime sandbox enforcement remains unverified.
"""

    documents = [ROOT / "README.md", SECURITY / "security-baseline.md", trace]

    prepared = {
        path: managed_current_section(read(path), current_evidence)
        for path in documents
    }

    prepared[inventory] = managed_current_section(
        update_inventory(read(inventory), controls), current_evidence
    )

    trace_content = read(trace)
    current_test_registry = """
## Current Repository Security Test Modules

| Suite | Module | Scope |
|---|---|---|
| Scanner tests | tests/security/test_repository_security.py | Policy checks |
| Git integration | tests/security/test_git_security_integration.py | Hook commits |
| Evidence contracts | tests/unit/test_evidence_contract.py | Schema validation |
"""
    prepared[trace] = managed_current_section(
        trace_content, current_evidence + current_test_registry
    )

    closure = managed_current_section(
        read(SECURITY / "security-testing-closure.md"), current_evidence
    )

    runbook_path = ROOT / "docs/runbooks/security-verification.md"
    runbook = read(runbook_path)
    runbook = re.sub(r"^\s*uv sync --locked\s*\n", "", runbook, flags=re.MULTILINE)
    runbook = runbook.replace(
        "Use the repository root and pinned dependencies.",
        "Use the repository root and pinned dependencies. Do not synchronize "
        "dependencies or use network access during verification.",
    )
    prepared[runbook_path] = runbook
    prepared[SECURITY / "security-testing-closure.md"] = closure

    for path, content in prepared.items():
        path.parent.mkdir(parents=True, exist_ok=True)

        path.write_text(
            content.rstrip() + "\n",
            encoding="utf-8",
        )

        print(f"[OK] {path.relative_to(ROOT)}")

    require(
        extract_controls(read(inventory)) == extract_controls(read(trace)),
        "Final control verification failed.",
    )

    print("[PASS] All 56 control classifications synchronized")
    print(f"[SUCCESS] {len(prepared)} documents synchronized")


if __name__ == "__main__":
    main()
