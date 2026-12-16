import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi import HTTPException


# Repository import limits
MAX_REPOSITORY_SIZE_KB = 50 * 1024
MAX_FILES = 5000
MAX_TOTAL_FILE_SIZE = 50 * 1024 * 1024
MAX_SINGLE_FILE_SIZE = 5 * 1024 * 1024
GIT_COMMIT_SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")

EXCLUDED_DIRECTORIES = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "coverage",
}


def validate_repository_size(repository_path: Path) -> dict:
    """Check source file count and sizes without following symlinks."""

    file_count = 0
    total_size = 0

    for root, directories, files in os.walk(
        repository_path,
        followlinks=False,
    ):
        directories[:] = [
            directory
            for directory in directories
            if directory not in EXCLUDED_DIRECTORIES
            and not (Path(root) / directory).is_symlink()
        ]

        for filename in files:
            file_path = Path(root) / filename

            if file_path.is_symlink():
                continue

            try:
                file_size = file_path.stat().st_size
            except OSError:
                continue

            file_count += 1
            total_size += file_size

            if file_size > MAX_SINGLE_FILE_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds the 5 MB limit: {filename}",
                )

            if file_count > MAX_FILES:
                raise HTTPException(
                    status_code=413,
                    detail="Repository exceeds the 5,000 file limit.",
                )

            if total_size > MAX_TOTAL_FILE_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail="Repository exceeds the 50 MB source-file limit.",
                )

    return {
        "file_count": file_count,
        "total_size_bytes": total_size,
    }


def _run_git(command: list[str], environment: dict[str, str]) -> str:
    result = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
        env=environment,
    )
    return result.stdout.strip()


def clone_public_repository(
    owner: str,
    repository: str,
    commit_sha: str | None = None,
) -> dict:
    """Clone and validate a public GitHub repository at an optional pinned commit."""

    if commit_sha is not None and not GIT_COMMIT_SHA_PATTERN.fullmatch(commit_sha):
        raise HTTPException(
            status_code=400,
            detail="Invalid repository commit identifier.",
        )

    workspace = Path(tempfile.mkdtemp(prefix="reposage_"))
    destination = workspace / "source"
    github_url = f"https://github.com/{owner}/{repository}.git"
    successful = False

    environment = os.environ.copy()
    environment["GIT_TERMINAL_PROMPT"] = "0"
    environment["GIT_LFS_SKIP_SMUDGE"] = "1"
    environment["GIT_CONFIG_NOSYSTEM"] = "1"
    environment["GIT_CONFIG_GLOBAL"] = os.devnull

    git_prefix = [
        "git",
        "-c", "protocol.allow=never",
        "-c", "protocol.https.allow=always",
    ]

    try:
        _run_git(
            git_prefix + [
                "clone",
                "--depth", "1",
                "--single-branch",
                "--no-tags",
                "--no-recurse-submodules",
                github_url,
                str(destination),
            ],
            environment,
        )

        if commit_sha is not None:
            current_sha = _run_git(
                git_prefix + ["-C", str(destination), "rev-parse", "HEAD"],
                environment,
            )

            if current_sha != commit_sha:
                _run_git(
                    git_prefix + [
                        "-C", str(destination),
                        "fetch", "--depth", "1", "origin", commit_sha,
                    ],
                    environment,
                )
                _run_git(
                    git_prefix + [
                        "-C", str(destination),
                        "checkout", "--detach", commit_sha,
                    ],
                    environment,
                )

        actual_commit_sha = _run_git(
            git_prefix + ["-C", str(destination), "rev-parse", "HEAD"],
            environment,
        )

        if commit_sha is not None and actual_commit_sha != commit_sha:
            raise RuntimeError(
                "Git did not check out the requested repository revision."
            )

        stats = validate_repository_size(destination)
        successful = True

        return {
            "local_path": str(destination),
            "commit_sha": actual_commit_sha,
            **stats,
        }

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=503,
            detail="Git is not installed or could not be found.",
        ) from error

    except subprocess.TimeoutExpired as error:
        raise HTTPException(
            status_code=504,
            detail="Repository download timed out.",
        ) from error

    except subprocess.CalledProcessError as error:
        raise HTTPException(
            status_code=502,
            detail="Unable to download the requested GitHub repository revision.",
        ) from error

    finally:
        if not successful:
            shutil.rmtree(workspace, ignore_errors=True)
