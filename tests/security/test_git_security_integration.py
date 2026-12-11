"""Isolated Git and pre-commit integration tests for repository security."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECURITY_SCRIPT = ROOT / "scripts/check-repository-security.py"
CONTENT_SCRIPT = ROOT / "scripts/check-repository-content.py"
PRE_COMMIT_CONFIG = ROOT / ".pre-commit-config.yaml"


def git(
    repo: Path, *args: str, input_text: str | None = None
) -> subprocess.CompletedProcess[str]:
    environment = isolated_environment(repo)
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=repo,
        env=environment,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )


def isolated_environment(repo: Path) -> dict[str, str]:
    """Prevent inherited Git overrides, redirects and hook bypasses."""
    environment = os.environ.copy()
    for variable in list(environment):
        if variable.startswith("GIT_"):
            environment.pop(variable)
    for variable in ("SKIP", "PRE_COMMIT_ALLOW_NO_CONFIG"):
        environment.pop(variable, None)
    environment.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": str(repo / "isolated-git-config"),
            "GIT_CONFIG_SYSTEM": str(repo / "missing-system-config"),
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "commit.gpgsign",
            "GIT_CONFIG_VALUE_0": "false",
            "GIT_CONFIG_KEY_1": "tag.gpgsign",
            "GIT_CONFIG_VALUE_1": "false",
            "GIT_AUTHOR_NAME": "Synthetic Author",
            "GIT_AUTHOR_EMAIL": "synthetic@example.invalid",
            "GIT_COMMITTER_NAME": "Synthetic Committer",
            "GIT_COMMITTER_EMAIL": "synthetic@example.invalid",
            "PRE_COMMIT_HOME": str(repo / ".pre-commit-home"),
        }
    )
    return environment


def isolated_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    assert git(repo, "init", "--quiet").returncode == 0
    assert git(repo, "config", "user.name", "Synthetic Author").returncode == 0
    assert (
        git(repo, "config", "user.email", "synthetic@example.invalid").returncode == 0
    )
    (repo / "scripts").mkdir()
    (repo / "scripts/check-repository-security.py").write_bytes(
        SECURITY_SCRIPT.read_bytes()
    )
    (repo / "scripts/check-repository-content.py").write_bytes(
        CONTENT_SCRIPT.read_bytes()
    )
    shutil.copytree(ROOT / "src", repo / "src")
    shutil.copytree(ROOT / "tests", repo / "tests")
    (repo / "tests/security/test_git_security_integration.py").unlink(missing_ok=True)
    (repo / "tests/security/test_evidence_contract.py").unlink(missing_ok=True)
    shutil.copy2(ROOT / "pyproject.toml", repo / "pyproject.toml")
    shutil.copy2(ROOT / "uv.lock", repo / "uv.lock")
    (repo / ".python-version").write_text("3.12.16\n", encoding="utf-8")
    (repo / "src/medinexus/py.typed").touch()
    configuration = PRE_COMMIT_CONFIG.read_text(encoding="utf-8")
    python_command = sys.executable.replace(chr(92), "/")
    configuration = configuration.replace("uv run --locked python", python_command)
    configuration = configuration.replace(
        "uv run --locked ruff", f"{python_command} -m ruff"
    )
    configuration = configuration.replace(
        "uv run --locked mypy", f"{python_command} -m mypy"
    )
    (repo / ".pre-commit-config.yaml").write_text(configuration, encoding="utf-8")
    pre_commit = [sys.executable, "-m", "pre_commit"]
    pre_commit_environment = isolated_environment(repo)
    shim_directory = repo / "bin"
    shim_directory.mkdir()
    python_directory = Path(sys.executable).parent
    pre_commit_environment["PATH"] = (
        str(python_directory) + os.pathsep + pre_commit_environment.get("PATH", "")
    )
    pre_commit_environment["UV_PROJECT_ENVIRONMENT"] = str(ROOT / ".venv")
    pre_commit_environment["UV_CACHE_DIR"] = str(repo / ".uv-cache")
    pre_commit_environment["UV_NO_SYNC"] = "1"
    pre_commit_environment["UV_OFFLINE"] = "1"
    installed = subprocess.run(  # noqa: S603
        [*pre_commit, "install", "--config", ".pre-commit-config.yaml"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env=pre_commit_environment,
    )
    assert installed.returncode == 0, installed.stderr
    (repo / "safe.txt").write_text("synthetic safe content\n", encoding="utf-8")
    committed = git(repo, "add", "safe.txt")
    assert committed.returncode == 0
    committed = git(repo, "commit", "-m", "chore: synthetic baseline")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    return repo


def test_full_configured_five_hook_commit_passes(tmp_path: Path) -> None:
    repo = isolated_repo(tmp_path)
    result = commit(repo, "five-hooks.txt", b"safe synthetic content\n")
    assert result.returncode == 0, result.stdout + result.stderr
    output = result.stdout + result.stderr
    assert output.count("Passed") == 5


def commit(repo: Path, path: str, content: bytes) -> subprocess.CompletedProcess[str]:
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    assert git(repo, "add", path).returncode == 0
    return git(repo, "commit", "-m", "test: synthetic security case")


def test_clean_commit_is_accepted(tmp_path: Path) -> None:
    repo = isolated_repo(tmp_path)
    result = commit(repo, "clean.txt", b"safe\n")
    assert result.returncode == 0, result.stdout + result.stderr


def test_sensitive_filename_and_credential_content_are_rejected_without_secret_output(
    tmp_path: Path,
) -> None:
    repo = isolated_repo(tmp_path)
    before = git(repo, "rev-parse", "HEAD").stdout.strip()
    result = commit(repo, "credentials.json", b'{"token":"synthetic-placeholder"}\n')
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "CREDENTIAL_FILE" in output
    assert git(repo, "rev-parse", "HEAD").stdout.strip() == before
    assert b"synthetic-placeholder" not in output.encode()

    repo = isolated_repo(tmp_path / "content")
    result = commit(repo, "safe.txt", b"ghp_" + b"Z" * 36)
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "GITHUB_TOKEN" in output
    assert b"Z" * 36 not in output.encode()


def test_empty_gitkeep_is_accepted_and_nonempty_gitkeep_is_rejected(
    tmp_path: Path,
) -> None:
    repo = isolated_repo(tmp_path)
    empty = repo / "data/raw/.gitkeep"
    empty.parent.mkdir(parents=True)
    empty.write_bytes(b"")
    assert git(repo, "add", "data/raw/.gitkeep").returncode == 0
    assert git(repo, "commit", "-m", "test: empty marker").returncode == 0

    repo = isolated_repo(tmp_path / "nonempty")
    result = commit(repo, "data/raw/.gitkeep", b"unexpected content\n")
    assert result.returncode != 0
    assert "NON_EMPTY_PROTECTED_GITKEEP" in result.stdout + result.stderr


def test_hooks_use_staged_content_for_both_worktree_directions(tmp_path: Path) -> None:
    repo = isolated_repo(tmp_path)
    path = repo / "staged.txt"
    path.write_text("safe\n", encoding="utf-8")
    assert git(repo, "add", "staged.txt").returncode == 0
    path.write_bytes(b"ghp_" + b"Z" * 36)
    accepted = git(repo, "commit", "-m", "test: staged safe content")
    assert accepted.returncode == 0, accepted.stdout + accepted.stderr

    repo = isolated_repo(tmp_path / "reverse")
    path = repo / "staged.txt"
    path.write_bytes(b"ghp_" + b"Z" * 36)
    assert git(repo, "add", "staged.txt").returncode == 0
    path.write_text("safe\n", encoding="utf-8")
    rejected = git(repo, "commit", "-m", "test: staged credential content")
    assert rejected.returncode != 0
    assert "GITHUB_TOKEN" in rejected.stdout + rejected.stderr


def test_oversized_and_unsupported_index_entries_are_rejected(tmp_path: Path) -> None:
    repo = isolated_repo(tmp_path)
    result = commit(repo, "large.bin", b"x" * (5 * 1024 * 1024 + 1))
    assert result.returncode != 0
    assert "OVERSIZED_FILE" in result.stdout + result.stderr

    repo = isolated_repo(tmp_path / "unsupported")
    blob = git(
        repo, "hash-object", "-w", "--stdin", input_text="synthetic link"
    ).stdout.strip()
    indexed = git(repo, "update-index", "--add", "--cacheinfo", f"120000,{blob},link")
    assert indexed.returncode == 0
    checked = subprocess.run(  # noqa: S603
        [sys.executable, str(CONTENT_SCRIPT)],
        cwd=repo,
        env=isolated_environment(repo),
        capture_output=True,
        text=True,
    )
    assert checked.returncode != 0
    assert "UNSUPPORTED_INDEX_ENTRY" in checked.stdout


def test_unmerged_index_and_git_inspection_failures_fail_closed(tmp_path: Path) -> None:
    repo = isolated_repo(tmp_path)
    (repo / "conflict.txt").write_text("one\n", encoding="utf-8")
    assert git(repo, "checkout", "-b", "synthetic-conflict").returncode == 0
    assert git(repo, "add", "conflict.txt").returncode == 0
    assert git(repo, "commit", "-m", "test: conflict branch").returncode == 0
    assert git(repo, "checkout", "-").returncode == 0
    (repo / "conflict.txt").write_text("two\n", encoding="utf-8")
    assert git(repo, "add", "conflict.txt").returncode == 0
    assert git(repo, "commit", "-m", "test: main conflict").returncode == 0
    assert git(repo, "merge", "synthetic-conflict").returncode != 0
    checked = subprocess.run(  # noqa: S603
        [sys.executable, str(CONTENT_SCRIPT)],
        cwd=repo,
        env=isolated_environment(repo),
        capture_output=True,
        text=True,
    )
    assert checked.returncode != 0
    assert "UNMERGED_INDEX_ENTRY" in checked.stdout

    missing_git = tmp_path / "no-git"
    missing_git.mkdir()
    environment = isolated_environment(repo)
    environment["PATH"] = str(missing_git)
    failed = subprocess.run(  # noqa: S603
        [sys.executable, str(SECURITY_SCRIPT)],
        cwd=repo,
        env=environment,
        capture_output=True,
        text=True,
    )
    assert failed.returncode != 0
    assert "Git index inspection failed" in failed.stdout
