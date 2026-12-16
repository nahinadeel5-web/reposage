
import shutil
import tempfile
from pathlib import Path

from fastapi import HTTPException

from app.github import parse_github_url, get_repository_metadata
from app.repository import (
    clone_public_repository,
    MAX_REPOSITORY_SIZE_KB,
)
from app.analyzer import analyze_repository
from app.embedding_pipeline import generate_repository_embeddings
from app.vector_store import (
    store_code_embeddings,
    delete_repository_embeddings,
)
from app.session_store import repository_sessions


def _update_or_raise(repository_id: str, **updates) -> dict:
    """Update a session or stop processing if it has expired."""

    updated = repository_sessions.update_session(
        repository_id,
        **updates,
    )

    if updated is None:
        raise HTTPException(
            status_code=410,
            detail="This repository session has expired. Please import it again.",
        )

    return updated


def _remove_workspace(workspace: Path | None) -> None:
    """
    Remove only workspaces created by RepoSage's temporary clone process.
    """

    if workspace is None:
        return

    try:
        resolved_workspace = workspace.resolve()
        temporary_root = Path(tempfile.gettempdir()).resolve()

        if (
            resolved_workspace.parent == temporary_root
            and resolved_workspace.name.startswith("reposage_")
        ):
            shutil.rmtree(resolved_workspace, ignore_errors=True)

    except (OSError, ValueError):
        # Cleanup should never hide the original import error.
        pass


def import_repository(url: str) -> dict:
    """Import, analyze and index a public GitHub repository."""

    session = None
    workspace = None

    try:
        # 1. Validate the submitted GitHub URL.
        parsed = parse_github_url(url)

        owner = parsed["owner"]
        repository = parsed["repository"]

        # 2. Retrieve repository metadata.
        metadata = get_repository_metadata(owner, repository)

        if metadata.get("size_kb", 0) > MAX_REPOSITORY_SIZE_KB:
            raise HTTPException(
                status_code=413,
                detail="Repository exceeds the 50 MB download limit.",
            )

        # 3. Create a temporary repository session.
        session = repository_sessions.create_session(
            repository_url=url,
            owner=owner,
            repository=repository,
        )

        repository_id = session["repository_id"]

        _update_or_raise(
            repository_id,
            status="cloning",
        )

        # 4. Clone the public repository.
        clone_result = clone_public_repository(
            owner,
            repository,
        )

        local_path = Path(clone_result["local_path"])
        workspace = local_path.parent

        _update_or_raise(
            repository_id,
            local_path=str(local_path),
            commit_sha=clone_result["commit_sha"],
            metadata=metadata,
            status="analyzing",
        )

        # 5. Scan and analyze repository files.
        analysis = analyze_repository(str(local_path))

        # Keep only safe relative file metadata in the session.
        file_index = [
            {
                "path": item["path"],
                "size_bytes": item["size_bytes"],
            }
            for item in analysis["source_files"]
        ]

        analysis_summary = {
            "statistics": analysis["statistics"],
            "languages": analysis["languages"],
            "file_tree": analysis["file_tree"],
            "files": file_index,
        }

        _update_or_raise(
            repository_id,
            analysis=analysis_summary,
            status="indexing",
        )

        # 6. Generate code embeddings.
        embedded_chunks = generate_repository_embeddings(
            analysis["source_files"]
        )

        # 7. Store embeddings under this repository's unique ID.
        embedding_count = store_code_embeddings(
            embedded_chunks=embedded_chunks,
            repository_id=repository_id,
        )

        if embedding_count is None:
            raise RuntimeError(
                "The vector database did not confirm embedding storage."
            )

        # 8. Mark the repository ready.
        _update_or_raise(
            repository_id,
            embedding_count=embedding_count,
            status="ready",
        )

        return {
            "repository_id": repository_id,
            "repository_url": url,
            "owner": owner,
            "repository": repository,
            "status": "ready",
            "metadata": metadata,
            "analysis": analysis_summary,
            "embedding_count": embedding_count,
        }

    except HTTPException as error:
        _handle_import_failure(
            session,
            workspace,
            str(error.detail),
        )
        raise

    except RuntimeError as error:
        _handle_import_failure(
            session,
            workspace,
            str(error),
        )

        raise HTTPException(
            status_code=503,
            detail=str(error),
        ) from error

    except Exception as error:
        _handle_import_failure(
            session,
            workspace,
            "Repository import failed. Please try again.",
        )

        raise HTTPException(
            status_code=500,
            detail="Repository import failed. Please try again.",
        ) from error


def _handle_import_failure(
    session: dict | None,
    workspace: Path | None,
    message: str,
) -> None:
    """Clean up embeddings, session state and temporary files."""

    if session is not None:
        repository_id = session["repository_id"]

        try:
            delete_repository_embeddings(repository_id)
        except Exception:
            # Do not hide the original import failure.
            pass

        try:
            repository_sessions.update_session(
                repository_id,
                status="failed",
                error=message,
                local_path=None,
            )
        except Exception:
            pass

    _remove_workspace(workspace)
