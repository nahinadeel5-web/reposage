import os
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

import httpx
from fastapi import HTTPException


# Repository import limits
MAX_REPOSITORY_SIZE_KB = 50 * 1024
MAX_FILES = 5000
MAX_TOTAL_FILE_SIZE = 50 * 1024 * 1024
MAX_SINGLE_FILE_SIZE = 5 * 1024 * 1024


def validate_repository_size(repository_path: Path) -> dict:
    """Check source file count and sizes without following symlinks."""
    file_count = 0
    total_size = 0

    for root, directories, files in os.walk(repository_path, followlinks=False):
        directories[:] = [
            directory for directory in directories
            if directory not in {".git", "node_modules", ".venv", "venv",
                                 "__pycache__", "dist", "build", ".next",
                                 "coverage"}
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
                raise HTTPException(status_code=413, detail=f"File exceeds the 5 MB limit: {filename}")
            if file_count > MAX_FILES:
                raise HTTPException(status_code=413, detail="Repository exceeds the 5,000 file limit.")
            if total_size > MAX_TOTAL_FILE_SIZE:
                raise HTTPException(status_code=413, detail="Repository exceeds the 50 MB source-file limit.")

    return {"file_count": file_count, "total_size_bytes": total_size}


def clone_public_repository(
    owner: str,
    repository: str,
    commit_sha: str | None = None,
) -> dict:
    """Download and safely extract a public GitHub source archive; no Git binary required."""
    workspace = Path(tempfile.mkdtemp(prefix="reposage_"))
    destination = workspace / "source"
    destination.mkdir(parents=True, exist_ok=True)
    api_headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "RepoSage",
    }
    successful = False

    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, read=120.0), follow_redirects=True) as client:
            if commit_sha is None:
                repo_response = client.get(
                    f"https://api.github.com/repos/{owner}/{repository}",
                    headers=api_headers,
                )
                if repo_response.status_code == 404:
                    raise HTTPException(status_code=404, detail="Repository not found or is not publicly accessible.")
                if repo_response.status_code in (403, 429):
                    raise HTTPException(status_code=429, detail="GitHub API rate limit reached. Please try again later.")
                repo_response.raise_for_status()
                branch = repo_response.json()["default_branch"]
                commit_response = client.get(
                    f"https://api.github.com/repos/{owner}/{repository}/commits/{branch}",
                    headers=api_headers,
                )
                commit_response.raise_for_status()
                commit_sha = commit_response.json()["sha"]

            if not isinstance(commit_sha, str) or len(commit_sha) != 40 or any(c not in "0123456789abcdef" for c in commit_sha.lower()):
                raise HTTPException(status_code=400, detail="Invalid repository commit identifier.")

            archive_response = client.get(
                f"https://api.github.com/repos/{owner}/{repository}/zipball/{commit_sha}",
                headers=api_headers,
            )
            if archive_response.status_code == 404:
                raise HTTPException(status_code=404, detail="Repository revision not found or not publicly accessible.")
            if archive_response.status_code in (403, 429):
                raise HTTPException(status_code=429, detail="GitHub API rate limit reached. Please try again later.")
            archive_response.raise_for_status()

        archive_path = workspace / "repository.zip"
        if len(archive_response.content) > 100 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Repository archive exceeds the download limit.")
        archive_path.write_bytes(archive_response.content)

        with zipfile.ZipFile(archive_path) as archive:
            members = archive.infolist()
            if len(members) > MAX_FILES + 1:
                raise HTTPException(status_code=413, detail="Repository exceeds the 5,000 file limit.")

            # GitHub zipballs contain one top-level directory. Strip it and reject unsafe paths.
            for member in members:
                member_path = PurePosixPath(member.filename)
                if len(member_path.parts) < 2 or member_path.is_absolute() or ".." in member_path.parts:
                    continue
                relative_parts = member_path.parts[1:]
                if not relative_parts:
                    continue
                target = destination.joinpath(*relative_parts)
                try:
                    target.resolve().relative_to(destination.resolve())
                except ValueError:
                    continue

                # Do not extract symbolic links or other special file types.
                mode = (member.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    continue
                if member.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(member) as source, target.open("wb") as output:
                        shutil.copyfileobj(source, output)

        archive_path.unlink(missing_ok=True)
        stats = validate_repository_size(destination)
        successful = True
        return {"local_path": str(destination), "commit_sha": commit_sha, **stats}

    except HTTPException:
        raise
    except httpx.TimeoutException as error:
        raise HTTPException(status_code=504, detail="GitHub repository download timed out.") from error
    except httpx.HTTPStatusError as error:
        raise HTTPException(status_code=502, detail="Unable to download the requested GitHub repository revision.") from error
    except (httpx.RequestError, zipfile.BadZipFile, OSError) as error:
        raise HTTPException(status_code=502, detail="Unable to download or extract the GitHub repository.") from error
    finally:
        if not successful:
            shutil.rmtree(workspace, ignore_errors=True)
