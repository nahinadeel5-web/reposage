
import logging
import os
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path, PurePosixPath

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import close_database_pool
from app.github import parse_github_url, get_repository_metadata
from app.schemas import (
    RepositoryRequest,
    RepositoryImportRequest,
    RepositoryQuestionRequest,
    RepositorySearchRequest,
)
from app.repository_service import import_repository
from app.repository import clone_public_repository
from app.session_store import repository_sessions
from app.source_reader import read_source_file
from app.semantic_search import semantic_code_search
from app.codebase_qa import answer_codebase_question
from app.vector_store import delete_repository_embeddings
from app.cleanup_service import repository_cleanup_worker


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Vercel runs this app as a serverless function. A permanent background
    # thread is not reliable in that environment, so periodic cleanup is
    # only started on a persistent server.
    is_vercel = os.getenv("VERCEL") == "1"

    if not is_vercel:
        repository_cleanup_worker.start()

    try:
        yield
    finally:
        if not is_vercel:
            repository_cleanup_worker.stop()
        close_database_pool()


app = FastAPI(
    title="RepoSage API",
    description="AI-powered GitHub codebase analyst",
    version="0.3.2",
    lifespan=lifespan,
)


allowed_origins = list(settings.frontend_origins)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


def get_ready_session(repository_id: str) -> dict:
    session = repository_sessions.get_internal_session(repository_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Repository session not found or expired.",
        )

    if session["status"] != "ready":
        raise HTTPException(
            status_code=409,
            detail=(
                "Repository is not ready. "
                f"Current status: {session['status']}."
            ),
        )

    return session


def resolve_repository_file(
    local_path: str,
    relative_path: PurePosixPath,
) -> Path:
    root = Path(local_path).resolve()
    current = root

    for part in relative_path.parts:
        current = current / part

        if current.is_symlink():
            raise HTTPException(
                status_code=404,
                detail="File not found or not available for viewing.",
            )

    try:
        resolved = current.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError):
        raise HTTPException(
            status_code=404,
            detail="File not found or not available for viewing.",
        )

    if not resolved.is_file():
        raise HTTPException(
            status_code=404,
            detail="File not found or not available for viewing.",
        )

    return resolved


def remove_repository_workspace(local_path: str | None) -> None:
    if not local_path:
        return

    try:
        repository_path = Path(local_path).resolve()
        workspace = repository_path.parent
        temporary_root = Path(tempfile.gettempdir()).resolve()

        if (
            workspace.parent == temporary_root
            and workspace.name.startswith("reposage_")
            and repository_path.name == "source"
        ):
            shutil.rmtree(workspace, ignore_errors=True)

    except (OSError, ValueError):
        pass


@app.get("/")
def home():
    return {
        "message": "Welcome to RepoSage API!",
        "status": "running",
        "version": "0.3.2",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "project": "RepoSage",
    }


@app.post("/repositories/parse")
def parse_repository(request: RepositoryRequest):
    return parse_github_url(str(request.url))


@app.post("/repositories/metadata")
def repository_metadata(request: RepositoryRequest):
    repository = parse_github_url(str(request.url))

    return get_repository_metadata(
        repository["owner"],
        repository["repository"],
    )


@app.post("/repositories/import")
def import_github_repository(request: RepositoryImportRequest):
    return import_repository(str(request.url))


@app.get("/repositories/{repository_id}/status")
def repository_status(repository_id: str):
    session = repository_sessions.get_session(repository_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Repository session not found or expired.",
        )

    return session


@app.get("/repositories/{repository_id}")
def repository_dashboard(repository_id: str):
    session = get_ready_session(repository_id)

    return {
        "repository_id": repository_id,
        "repository_url": session["repository_url"],
        "owner": session["owner"],
        "repository": session["repository"],
        "metadata": session["metadata"],
        "analysis": session["analysis"],
        "embedding_count": session["embedding_count"],
        "status": session["status"],
    }


@app.get("/repositories/{repository_id}/files")
def repository_files(repository_id: str):
    session = get_ready_session(repository_id)
    analysis = session.get("analysis") or {}

    return {
        "file_tree": analysis.get("file_tree", {}),
        "files": analysis.get("files", []),
    }


@app.get("/repositories/{repository_id}/files/content")
def repository_file_content(
    repository_id: str,
    path: str = Query(..., min_length=1, max_length=500),
):
    session = get_ready_session(repository_id)
    analysis = session.get("analysis") or {}

    allowed_paths = {
        item["path"]
        for item in analysis.get("files", [])
        if isinstance(item, dict) and isinstance(item.get("path"), str)
    }

    if "\\" in path or "\x00" in path:
        raise HTTPException(
            status_code=404,
            detail="File not found or not available for viewing.",
        )

    requested_path = PurePosixPath(path)

    if (
        requested_path.is_absolute()
        or ".." in requested_path.parts
        or "." in requested_path.parts
        or path not in allowed_paths
    ):
        raise HTTPException(
            status_code=404,
            detail="File not found or not available for viewing.",
        )

    local_path = session.get("local_path")
    local_directory_available = bool(
        local_path and Path(local_path).is_dir()
    )

    if not local_directory_available:
        commit_sha = session.get("commit_sha")

        if not commit_sha:
            raise HTTPException(
                status_code=410,
                detail="This session predates revision recovery. Please import the repository again.",
            )

        clone_result = clone_public_repository(
            session["owner"],
            session["repository"],
            commit_sha=commit_sha,
        )
        local_path = clone_result["local_path"]

        updated_session = repository_sessions.update_session(
            repository_id,
            local_path=local_path,
        )

        if updated_session is None:
            remove_repository_workspace(local_path)
            raise HTTPException(
                status_code=410,
                detail="This repository session has expired. Please import it again.",
            )

    file_path = resolve_repository_file(
        local_path,
        requested_path,
    )

    result = read_source_file(file_path)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="File could not be read safely.",
        )

    return {
        "path": path,
        "content": result["content"],
        "size_bytes": result["size_bytes"],
        "line_count": result["line_count"],
    }


@app.post("/repositories/{repository_id}/search")
def search_repository(
    repository_id: str,
    request: RepositorySearchRequest,
):
    get_ready_session(repository_id)

    try:
        results = semantic_code_search(
            question=request.query,
            repository_id=repository_id,
            top_k=request.top_k,
        )

        return {
            "repository_id": repository_id,
            "query": request.query,
            "results": results,
        }

    except HTTPException:
        raise

    except Exception as error:
        logging.exception("RepoSage semantic search failed")
        raise HTTPException(
            status_code=503,
            detail="The AI search service is unavailable.",
        ) from error


@app.post("/repositories/{repository_id}/ask")
def ask_repository(
    repository_id: str,
    request: RepositoryQuestionRequest,
):
    get_ready_session(repository_id)

    try:
        return answer_codebase_question(
            question=request.question,
            repository_id=repository_id,
            top_k=request.top_k,
        )

    except HTTPException:
        raise

    except Exception as error:
        logging.exception("RepoSage question answering failed")
        # Surface a concise diagnostic so the deployed frontend can show
        # the real failure instead of masking every provider/search issue.
        diagnostic = f"{type(error).__name__}: {str(error)[:300]}"
        raise HTTPException(
            status_code=503,
            detail=f"The AI assistant failed: {diagnostic}",
        ) from error


@app.delete("/repositories/{repository_id}")
def delete_repository(repository_id: str):
    session = repository_sessions.get_internal_session(repository_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Repository session not found or expired.",
        )

    try:
        delete_repository_embeddings(repository_id)
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="Repository data could not be deleted. Please try again.",
        ) from error

    deleted_session = repository_sessions.delete_session(repository_id)

    if deleted_session is None:
        raise HTTPException(
            status_code=404,
            detail="Repository session no longer exists.",
        )

    remove_repository_workspace(deleted_session.get("local_path"))

    return {
        "message": "Repository session deleted successfully.",
        "repository_id": repository_id,
    }
