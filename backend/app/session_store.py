
import secrets
import threading
import time
from typing import Any


SESSION_TTL_SECONDS = 2 * 60 * 60
MAX_ACTIVE_SESSIONS = 100
MAX_CONCURRENT_IMPORTS = 3

VALID_STATUSES = {
    "pending",
    "cloning",
    "analyzing",
    "indexing",
    "ready",
    "failed",
}

IMPORT_STATUSES = {
    "pending",
    "cloning",
    "analyzing",
    "indexing",
}


class RepositorySessionStore:
    """Thread-safe in-memory repository session storage."""

    def __init__(self):
        self._sessions: dict[str, dict[str, Any]] = {}
        self._lock = threading.RLock()
        self._active_imports = 0

    def create_session(
        self,
        repository_url: str,
        owner: str,
        repository: str,
    ) -> dict:
        with self._lock:
            if len(self._sessions) >= MAX_ACTIVE_SESSIONS:
                raise RuntimeError(
                    "Maximum active repository sessions reached."
                )

            if self._active_imports >= MAX_CONCURRENT_IMPORTS:
                raise RuntimeError(
                    "RepoSage is currently processing the maximum "
                    "number of imports. Please try again shortly."
                )

            now = time.time()
            session_id = secrets.token_urlsafe(32)

            session = {
                "repository_id": session_id,
                "repository_url": repository_url,
                "owner": owner,
                "repository": repository,
                "local_path": None,
                "metadata": None,
                "analysis": None,
                "embedding_count": 0,
                "status": "pending",
                "error": None,
                "created_at": now,
                "updated_at": now,
                "expires_at": now + SESSION_TTL_SECONDS,
            }

            self._sessions[session_id] = session
            self._active_imports += 1

            return self._public_session(session)

    def get_session(self, repository_id: str) -> dict | None:
        with self._lock:
            session = self._sessions.get(repository_id)

            if session is None or session["expires_at"] <= time.time():
                return None

            return self._public_session(session)

    def get_internal_session(
        self,
        repository_id: str,
    ) -> dict | None:
        with self._lock:
            session = self._sessions.get(repository_id)

            if session is None or session["expires_at"] <= time.time():
                return None

            return dict(session)

    def update_session(
        self,
        repository_id: str,
        **updates,
    ) -> dict | None:
        allowed_fields = {
            "local_path",
            "metadata",
            "analysis",
            "embedding_count",
            "status",
            "error",
        }

        if not updates or not set(updates).issubset(allowed_fields):
            raise ValueError("Invalid session update fields.")

        if "status" in updates:
            if updates["status"] not in VALID_STATUSES:
                raise ValueError("Invalid repository status.")

        with self._lock:
            session = self._sessions.get(repository_id)

            if session is None or session["expires_at"] <= time.time():
                return None

            previous_status = session["status"]
            new_status = updates.get("status", previous_status)

            if (
                previous_status in IMPORT_STATUSES
                and new_status not in IMPORT_STATUSES
            ):
                self._active_imports = max(
                    0,
                    self._active_imports - 1,
                )

            elif (
                previous_status not in IMPORT_STATUSES
                and new_status in IMPORT_STATUSES
            ):
                if self._active_imports >= MAX_CONCURRENT_IMPORTS:
                    raise RuntimeError(
                        "Maximum concurrent imports reached."
                    )

                self._active_imports += 1

            session.update(updates)
            session["updated_at"] = time.time()

            return self._public_session(session)

    def delete_session(self, repository_id: str) -> dict | None:
        with self._lock:
            session = self._sessions.pop(repository_id, None)

            if (
                session is not None
                and session["status"] in IMPORT_STATUSES
            ):
                self._active_imports = max(
                    0,
                    self._active_imports - 1,
                )

            return session

    def cleanup_expired_sessions(self) -> list[dict]:
        """
        Return expired sessions without removing them.

        The cleanup service must successfully delete associated resources
        before calling finalize_expired_session().
        """
        now = time.time()

        with self._lock:
            return [
                dict(session)
                for session in self._sessions.values()
                if session["expires_at"] <= now
            ]

    def finalize_expired_session(self, repository_id: str) -> bool:
        """Remove an expired session after its resources are cleaned."""

        with self._lock:
            session = self._sessions.get(repository_id)

            if session is None:
                return False

            if session["expires_at"] > time.time():
                return False

            self._sessions.pop(repository_id)

            if session["status"] in IMPORT_STATUSES:
                self._active_imports = max(
                    0,
                    self._active_imports - 1,
                )

            return True

    @staticmethod
    def _public_session(session: dict) -> dict:
        return {
            "repository_id": session["repository_id"],
            "repository_url": session["repository_url"],
            "owner": session["owner"],
            "repository": session["repository"],
            "status": session["status"],
            "error": session["error"],
            "created_at": session["created_at"],
            "updated_at": session["updated_at"],
            "expires_at": session["expires_at"],
        }


repository_sessions = RepositorySessionStore()
