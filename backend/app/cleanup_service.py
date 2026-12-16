
import logging
import threading
import tempfile
import shutil
from pathlib import Path

from app.session_store import repository_sessions
from app.vector_store import delete_repository_embeddings


logger = logging.getLogger("reposage.cleanup")

CLEANUP_INTERVAL_SECONDS = 60


def remove_workspace(local_path: str | None) -> None:
    """Remove only a workspace created by RepoSage."""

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
        logger.exception("Could not clean a repository workspace.")


def cleanup_expired_repositories() -> int:
    """Clean expired sessions, retrying failed embedding deletions."""

    expired_sessions = repository_sessions.cleanup_expired_sessions()
    cleaned_count = 0

    for session in expired_sessions:
        repository_id = session["repository_id"]

        try:
            # If this fails, retain the session so a later cycle can retry.
            delete_repository_embeddings(repository_id)

            # Remove the local files only after embedding deletion succeeds.
            remove_workspace(session.get("local_path"))

            # Finally remove the expired session record.
            finalized = repository_sessions.finalize_expired_session(
                repository_id
            )

            if finalized:
                cleaned_count += 1

        except Exception:
            logger.exception(
                "Cleanup failed for repository %s. It will be retried.",
                repository_id,
            )

    return cleaned_count


class RepositoryCleanupWorker:
    """Run repository expiration cleanup periodically."""

    def __init__(self, interval_seconds: int = CLEANUP_INTERVAL_SECONDS):
        self.interval_seconds = max(10, interval_seconds)
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        self._stop_event.clear()

        self._thread = threading.Thread(
            target=self._run,
            name="reposage-cleanup",
            daemon=True,
        )
        self._thread.start()

        logger.info("Repository cleanup worker started.")

    def stop(self) -> None:
        self._stop_event.set()

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)

        logger.info("Repository cleanup worker stopped.")

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                cleaned = cleanup_expired_repositories()

                if cleaned:
                    logger.info(
                        "Cleaned up %s expired repository session(s).",
                        cleaned,
                    )

            except Exception:
                logger.exception("Repository cleanup cycle failed.")

            self._stop_event.wait(self.interval_seconds)


repository_cleanup_worker = RepositoryCleanupWorker()
