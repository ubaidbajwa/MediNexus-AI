"""Check Git-indexed paths against repository security policy."""

from __future__ import annotations

import shutil
import subprocess
from collections import Counter
from pathlib import PurePosixPath

PROTECTED_DIRECTORIES = (
    "data/raw/",
    "data/interim/",
    "data/processed/",
    "data/external/",
    "reports/security-evidence/",
    "reports/dependency-audit/",
    "reports/sbom/",
)

PRIVATE_KEY_EXTENSIONS = frozenset(
    {
        ".pem",
        ".key",
        ".p12",
        ".pfx",
        ".jks",
        ".keystore",
    }
)

CREDENTIAL_FILENAMES = frozenset(
    {
        "credentials.json",
        "secrets.json",
        "service-account.json",
        "service_account.json",
        "id_rsa",
        "id_ed25519",
        ".netrc",
        ".npmrc",
        ".pypirc",
    }
)


def classify_path(path: str) -> str | None:
    """Return the policy violation category, if any."""
    normalized = path.replace("\\", "/").lower()
    parsed = PurePosixPath(normalized)
    filename = parsed.name

    if filename == ".env" or (
        filename.startswith(".env.") and filename != ".env.example"
    ):
        return "ENVIRONMENT_SECRET"

    if parsed.suffix in PRIVATE_KEY_EXTENSIONS:
        return "PRIVATE_KEY_FILE"

    if filename in CREDENTIAL_FILENAMES:
        return "CREDENTIAL_FILE"

    if any(normalized.startswith(directory) for directory in PROTECTED_DIRECTORIES):
        if filename == ".gitkeep":
            return None

        return "PROTECTED_DATA_OR_EVIDENCE"

    return None


def indexed_entries() -> list[tuple[str, str, str, str]]:
    """Return indexed path, mode and stage entries."""
    git = shutil.which("git")

    if git is None:
        raise RuntimeError("Git executable not available.")

    result = subprocess.run(  # noqa: S603
        [git, "ls-files", "--cached", "--stage", "-z"],
        check=True,
        capture_output=True,
    )

    entries: list[tuple[str, str, str, str]] = []

    for raw_entry in result.stdout.split(b"\0"):
        if not raw_entry:
            continue

        metadata, raw_path = raw_entry.split(b"\t", 1)
        mode, object_id, stage = metadata.decode("ascii").split()
        entries.append(
            (
                raw_path.decode("utf-8", errors="surrogateescape"),
                mode,
                stage,
                object_id,
            )
        )

    return entries


def indexed_blob_size(object_id: str) -> int:
    """Return an indexed blob size without reading working-tree content."""
    git = shutil.which("git")

    if git is None:
        raise RuntimeError("Git executable not available.")

    result = subprocess.run(  # noqa: S603
        [git, "cat-file", "-s", object_id],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(result.stdout.strip())


def main() -> int:
    """Fail closed when indexed paths violate repository policy."""
    violations: Counter[str] = Counter()

    try:
        entries = indexed_entries()

        for path, mode, stage, object_id in entries:
            if stage != "0":
                violations["UNMERGED_INDEX_ENTRY"] += 1
                continue

            if mode not in {"100644", "100755"}:
                violations["UNSUPPORTED_INDEX_ENTRY"] += 1
                continue

            category = classify_path(path)

            if category is not None:
                violations[category] += 1
                continue

            normalized = path.replace("\\", "/").lower()
            if any(
                normalized.startswith(directory) for directory in PROTECTED_DIRECTORIES
            ):
                if PurePosixPath(normalized).name == ".gitkeep":
                    if indexed_blob_size(object_id) != 0:
                        violations["NON_EMPTY_PROTECTED_GITKEEP"] += 1
    except (
        OSError,
        RuntimeError,
        ValueError,
        IndexError,
        subprocess.CalledProcessError,
    ):
        print("[FAIL] Git index inspection failed")
        return 1

    print("Git-indexed paths inspected:", len(entries))

    if violations:
        for category, count in sorted(violations.items()):
            print(f"[BLOCK] {category}: {count}")

        print("[FAIL] Repository security policy violated")
        return 1

    print("[PASS] No prohibited indexed paths detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
