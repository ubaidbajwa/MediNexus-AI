"""Inspect Git-indexed content for repository security violations."""

from __future__ import annotations

import re
import shutil
import subprocess
from collections import Counter

MAX_FILE_BYTES = 5 * 1024 * 1024

PATTERNS: dict[str, re.Pattern[bytes]] = {
    "PRIVATE_KEY": re.compile(
        rb"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?"
        rb"PRIVATE KEY-----"
    ),
    "AWS_ACCESS_KEY": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "GITHUB_TOKEN": re.compile(
        rb"\b(?:ghp_|gho_|ghu_|ghs_|ghr_)"
        rb"[A-Za-z0-9]{36,255}\b"
    ),
    "GITHUB_FINE_GRAINED_TOKEN": re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{40,255}\b"),
    "GOOGLE_API_KEY": re.compile(rb"\bAIza[A-Za-z0-9_-]{35}\b"),
    "OPENAI_STYLE_KEY": re.compile(rb"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,255}\b"),
    "SLACK_TOKEN": re.compile(rb"\bxox[baprs]-[A-Za-z0-9-]{20,255}\b"),
    "CREDENTIAL_URL": re.compile(
        rb"(?i)\b(?:postgresql|postgres|mysql|mongodb"
        rb"(?:\+srv)?|redis|amqp)://"
        rb"[^/\s:@]+:[^/\s@]+@"
    ),
    "HARDCODED_SECRET": re.compile(
        rb"""(?im)\b(?:api[_-]?key|client[_-]?secret|"""
        rb"""access[_-]?token|secret[_-]?key|password)"""
        rb"""["']?\s*[:=]\s*["']([^"'\r\n]{12,512})["']"""
    ),
}

PLACEHOLDER_VALUES = frozenset(
    {
        b"your_api_key_here",
        b"your_password_here",
        b"your_secret_here",
        b"replace_me_here",
        b"change_me_here",
        b"placeholder_value",
        b"example_password",
    }
)


def scan_content(content: bytes) -> set[str]:
    """Return violation categories without exposing matched values."""
    findings: set[str] = set()

    if len(content) > MAX_FILE_BYTES:
        findings.add("OVERSIZED_FILE")
        return findings

    if b"\x00" in content:
        findings.add("BINARY_CONTENT_REVIEW_REQUIRED")
        return findings

    for category, pattern in PATTERNS.items():
        if category == "HARDCODED_SECRET":
            for match in pattern.finditer(content):
                value = match.group(1).strip().lower()

                if value in PLACEHOLDER_VALUES:
                    continue

                findings.add(category)
                break

        elif pattern.search(content):
            findings.add(category)

    return findings


def git_output(*arguments: str) -> bytes:
    """Execute a Git read operation."""
    git = shutil.which("git")

    if git is None:
        raise RuntimeError("Git executable not available.")

    result = subprocess.run(  # noqa: S603
        [git, *arguments],
        check=True,
        capture_output=True,
    )

    return result.stdout


def main() -> int:
    """Inspect indexed blobs and reject policy violations."""
    violations: Counter[str] = Counter()
    inspected = 0

    try:
        entries = git_output("ls-files", "--stage", "-z")
        for entry in entries.split(b"\0"):
            if not entry:
                continue

            metadata, _path = entry.split(b"\t", 1)
            mode, object_id, stage = metadata.decode("ascii").split()

            if stage != "0":
                violations["UNMERGED_INDEX_ENTRY"] += 1
                continue

            if mode not in {"100644", "100755"}:
                violations["UNSUPPORTED_INDEX_ENTRY"] += 1
                continue

            if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", object_id):
                raise ValueError("Invalid Git object identifier.")

            size = int(git_output("cat-file", "-s", object_id))
            inspected += 1

            if size > MAX_FILE_BYTES:
                violations["OVERSIZED_FILE"] += 1
                continue

            content = git_output("cat-file", "blob", object_id)

            if len(content) != size:
                raise ValueError("Git blob size mismatch.")

            for category in scan_content(content):
                violations[category] += 1
    except (
        OSError,
        RuntimeError,
        ValueError,
        IndexError,
        subprocess.CalledProcessError,
    ):
        print("[FAIL] Git index inspection failed")
        return 1

    print("Git-indexed blobs inspected:", inspected)

    if violations:
        for category, count in sorted(violations.items()):
            print(f"[BLOCK] {category}: {count}")

        print("[FAIL] Repository content policy violated")
        return 1

    print("[PASS] No configured content violations detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
