"""Permanent regression tests for repository security controls."""

import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

PATH_SCANNER = runpy.run_path(str(ROOT / "scripts/check-repository-security.py"))

CONTENT_SCANNER = runpy.run_path(str(ROOT / "scripts/check-repository-content.py"))

classify_path = PATH_SCANNER["classify_path"]
scan_content = CONTENT_SCANNER["scan_content"]
MAX_FILE_BYTES = CONTENT_SCANNER["MAX_FILE_BYTES"]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (".env", "ENVIRONMENT_SECRET"),
        (".env.production", "ENVIRONMENT_SECRET"),
        ("backend/.env.local", "ENVIRONMENT_SECRET"),
        ("backend/.ENV.PRODUCTION", "ENVIRONMENT_SECRET"),
        ("certificates/private.key", "PRIVATE_KEY_FILE"),
        ("certificates/server.pem", "PRIVATE_KEY_FILE"),
        ("certificates/server.pfx", "PRIVATE_KEY_FILE"),
        ("certificates/server.p12", "PRIVATE_KEY_FILE"),
        ("certificates/server.jks", "PRIVATE_KEY_FILE"),
        ("certificates/server.keystore", "PRIVATE_KEY_FILE"),
        ("configs/credentials.json", "CREDENTIAL_FILE"),
        ("configs/secrets.json", "CREDENTIAL_FILE"),
        ("configs/service-account.json", "CREDENTIAL_FILE"),
        ("configs/service_account.json", "CREDENTIAL_FILE"),
        ("configs/id_rsa", "CREDENTIAL_FILE"),
        ("configs/id_ed25519", "CREDENTIAL_FILE"),
        (".netrc", "CREDENTIAL_FILE"),
        (".npmrc", "CREDENTIAL_FILE"),
        (".pypirc", "CREDENTIAL_FILE"),
        ("data/raw/sample.csv", "PROTECTED_DATA_OR_EVIDENCE"),
        ("data/interim/sample.json", "PROTECTED_DATA_OR_EVIDENCE"),
        ("data/processed/sample.json", "PROTECTED_DATA_OR_EVIDENCE"),
        ("data/external/sample.csv", "PROTECTED_DATA_OR_EVIDENCE"),
        (
            "reports/security-evidence/test.json",
            "PROTECTED_DATA_OR_EVIDENCE",
        ),
        (
            "reports/dependency-audit/test.json",
            "PROTECTED_DATA_OR_EVIDENCE",
        ),
        (
            "reports/sbom/test.json",
            "PROTECTED_DATA_OR_EVIDENCE",
        ),
        (
            r"data\raw\sample.csv",
            "PROTECTED_DATA_OR_EVIDENCE",
        ),
        (
            "DATA/RAW/sample.csv",
            "PROTECTED_DATA_OR_EVIDENCE",
        ),
    ],
)
def test_prohibited_paths_are_blocked(path, expected):
    assert classify_path(path) == expected


@pytest.mark.parametrize(
    "path",
    [
        ".env.example",
        "backend/.env.example",
        "README.md",
        "pyproject.toml",
        "uv.lock",
        "src/medinexus/api/main.py",
        "tests/security/test_logging_security.py",
        "data/synthetic/test-records.json",
        "data/raw/.gitkeep",
        "data/processed/.gitkeep",
        "data/external/.gitkeep",
        "data/interim/.gitkeep",
        "docs/security/security-baseline.md",
        "data/raw-example/sample.json",
    ],
)
def test_permitted_paths_are_allowed(path):
    assert classify_path(path) is None


@pytest.mark.parametrize(
    ("category", "payload"),
    [
        (
            "PRIVATE_KEY",
            b"-----BEGIN " + b"PRIVATE KEY-----",
        ),
        (
            "PRIVATE_KEY",
            b"-----BEGIN RSA " + b"PRIVATE KEY-----",
        ),
        (
            "PRIVATE_KEY",
            b"-----BEGIN OPENSSH " + b"PRIVATE KEY-----",
        ),
        (
            "AWS_ACCESS_KEY",
            b"AKIA" + b"Z" * 16,
        ),
        (
            "AWS_ACCESS_KEY",
            b"ASIA" + b"Z" * 16,
        ),
        (
            "GITHUB_TOKEN",
            b"ghp_" + b"Z" * 36,
        ),
        (
            "GITHUB_FINE_GRAINED_TOKEN",
            b"github_pat_" + b"Z" * 60,
        ),
        (
            "GOOGLE_API_KEY",
            b"AIza" + b"Z" * 35,
        ),
        (
            "OPENAI_STYLE_KEY",
            b"sk-proj-" + b"Z" * 48,
        ),
        (
            "SLACK_TOKEN",
            b"xoxb-" + b"Z" * 40,
        ),
        (
            "CREDENTIAL_URL",
            b"postgresql://" + b"synthetic:fake-value@localhost/db",
        ),
        (
            "CREDENTIAL_URL",
            b"mongodb+srv://" + b"synthetic:fake-value@localhost/db",
        ),
        (
            "HARDCODED_SECRET",
            b'api_key="' + b"Z" * 24 + b'"',
        ),
        (
            "HARDCODED_SECRET",
            b'password="' + b"Z" * 24 + b'"',
        ),
        (
            "BINARY_CONTENT_REVIEW_REQUIRED",
            b"\x00\x01\x02",
        ),
    ],
)
def test_prohibited_content_is_detected(category, payload):
    assert category in scan_content(payload)


@pytest.mark.parametrize(
    "payload",
    [
        b'print("MediNexus AI")',
        b'api_key = os.getenv("API_KEY")',
        b'api_key = ""',
        b'api_key = "your_api_key_here"',
        b"Configure credentials using environment variables.",
        b'{"status": "ok"}',
        b"https://localhost:8000",
        b"",
        b"AKIA" + b"Z" * 15,
        b"ghp_" + b"Z" * 10,
    ],
)
def test_normal_content_is_allowed(payload):
    assert scan_content(payload) == set()


def test_exact_file_size_limit_is_allowed():
    assert scan_content(b"x" * MAX_FILE_BYTES) == set()


def test_file_above_size_limit_is_blocked():
    assert scan_content(b"x" * (MAX_FILE_BYTES + 1)) == {"OVERSIZED_FILE"}


def test_multiple_credential_categories_are_detected():
    payload = b"AKIA" + b"Z" * 16 + b"\n" + b"ghp_" + b"Z" * 36

    findings = scan_content(payload)

    assert findings == {
        "AWS_ACCESS_KEY",
        "GITHUB_TOKEN",
    }


def test_scanner_does_not_print_secret_values(capsys):
    payload = b"ghp_" + b"Z" * 36

    assert "GITHUB_TOKEN" in scan_content(payload)

    captured = capsys.readouterr()

    assert captured.out == ""
    assert captured.err == ""
