
import os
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
        followlinks=False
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
                    detail=f"File exceeds the 5 MB limit: {filename}"
                )

            if file_count > MAX_FILES:
                raise HTTPException(
                    status_code=413,
                    detail="Repository exceeds the 5,000 file limit."
                )

            if total_size > MAX_TOTAL_FILE_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail="Repository exceeds the 50 MB source-file limit."
                )

    return {
        "file_count": file_count,
        "total_size_bytes": total_size
    }


def clone_public_repository(owner: str, repository: str) -> dict:
    """Clone and validate a public GitHub repository."""

    workspace = Path(
        tempfile.mkdtemp(prefix="reposage_")
    )

    destination = workspace / "source"

    github_url = (
        f"https://github.com/{owner}/{repository}.git"
    )

    environment = os.environ.copy()

    environment["GIT_TERMINAL_PROMPT"] = "0"
    environment["GIT_LFS_SKIP_SMUDGE"] = "1"
    environment["GIT_CONFIG_NOSYSTEM"] = "1"
    environment["GIT_CONFIG_GLOBAL"] = os.devnull

    command = [
        "git",
        "-c", "protocol.allow=never",
        "-c", "protocol.https.allow=always",
        "clone",
        "--depth", "1",
        "--single-branch",
        "--no-tags",
        "--no-recurse-submodules",
        github_url,
        str(destination)
    ]

    try:
        subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
            env=environment
        )

        # Check the actual source files after cloning.
        stats = validate_repository_size(destination)

        return {
            "local_path": str(destination),
            **stats
        }

    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Git is not installed or could not be found."
        )

    except subprocess.TimeoutExpired:
        raise HTTPException(
            status_code=504,
            detail="Repository download timed out."
        )

    except subprocess.CalledProcessError:
        raise HTTPException(
            status_code=502,
            detail="Unable to download the GitHub repository."
        )

    finally:
        # Remove temporary files if cloning or validation fails.
        if not destination.exists() or not (
            'stats' in locals()
        ):
            shutil.rmtree(workspace, ignore_errors=True)
