import secrets
import threading
import time
from typing import Any

from app.config import settings


SESSION_TTL_SECONDS = 2 * 60 * 60
MAX_ACTIVE_SESSIONS = 100
MAX_CONCURRENT_IMPORTS = 3

VALID_STATUSES = {
    "pending", "cloning", "analyzing", "indexing", "ready", "failed",
}
IMPORT_STATUSES = {"pending", "cloning", "analyzing", "indexing"}
ALLOWED_UPDATE_FIELDS = {
    "local_path", "commit_sha", "metadata", "analysis", "embedding_count", "status", "error",
}


class RepositorySessionStore:
    """Repository session storage with memory and PostgreSQL backends."""

    def __init__(self):
        self._sessions: dict[str, dict[str, Any]] = {}
        self._lock = threading.RLock()
        self._active_imports = 0

    @property
    def _uses_database(self) -> bool:
        return settings.session_store_provider == "supabase"

    def _pool(self):
        from app.database import get_database_pool
        return get_database_pool()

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

    @staticmethod
    def _row_to_session(row: dict) -> dict:
        return {
            "repository_id": row["repository_id"],
            "repository_url": row["repository_url"],
            "owner": row["owner"],
            "repository": row["repository"],
            "local_path": row["local_path"],
            "commit_sha": row["commit_sha"],
            "metadata": row["metadata"],
            "analysis": row["analysis"],
            "embedding_count": row["embedding_count"],
            "status": row["status"],
            "error": row["error"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "expires_at": row["expires_at"],
        }

    def create_session(self, repository_url: str, owner: str, repository: str) -> dict:
        now = time.time()
        session_id = secrets.token_urlsafe(32)
        session = {
            "repository_id": session_id,
            "repository_url": repository_url,
            "owner": owner,
            "repository": repository,
            "local_path": None,
            "commit_sha": None,
            "metadata": None,
            "analysis": None,
            "embedding_count": 0,
            "status": "pending",
            "error": None,
            "created_at": now,
            "updated_at": now,
            "expires_at": now + SESSION_TTL_SECONDS,
        }

        if self._uses_database:
            try:
                from psycopg.rows import dict_row
                with self._pool().connection() as connection:
                    with connection.transaction():
                        with connection.cursor(row_factory=dict_row) as cursor:
                            cursor.execute(
                                "SELECT pg_advisory_xact_lock(hashtext('reposage_session_limits'))"
                            )
                            cursor.execute(
                                "SELECT COUNT(*) AS total, "
                                "COUNT(*) FILTER (WHERE status = ANY(%s)) AS importing "
                                "FROM public.repository_sessions WHERE expires_at > %s",
                                (list(IMPORT_STATUSES), now),
                            )
                            counts = cursor.fetchone()
                            if counts["total"] >= MAX_ACTIVE_SESSIONS:
                                raise RuntimeError("Maximum active repository sessions reached.")
                            if counts["importing"] >= MAX_CONCURRENT_IMPORTS:
                                raise RuntimeError(
                                    "RepoSage is currently processing the maximum "
                                    "number of imports. Please try again shortly."
                                )
                            cursor.execute(
                                """
                                INSERT INTO public.repository_sessions (
                                    repository_id, repository_url, owner, repository,
                                    local_path, commit_sha, metadata, analysis, embedding_count,
                                    status, error, created_at, updated_at, expires_at
                                ) VALUES (%s, %s, %s, %s, NULL, NULL, NULL, NULL, 0,
                                          'pending', NULL, %s, %s, %s)
                                """,
                                (session_id, repository_url, owner, repository,
                                 now, now, session["expires_at"]),
                            )
                return self._public_session(session)
            except RuntimeError:
                raise
            except Exception as error:
                raise RuntimeError("Unable to create a repository session in Supabase.") from error

        with self._lock:
            self._prune_expired_memory_sessions(now)
            if len(self._sessions) >= MAX_ACTIVE_SESSIONS:
                raise RuntimeError("Maximum active repository sessions reached.")
            if self._active_imports >= MAX_CONCURRENT_IMPORTS:
                raise RuntimeError(
                    "RepoSage is currently processing the maximum "
                    "number of imports. Please try again shortly."
                )
            self._sessions[session_id] = session
            self._active_imports += 1
        return self._public_session(session)

    def get_session(self, repository_id: str) -> dict | None:
        session = self.get_internal_session(repository_id)
        return self._public_session(session) if session else None

    def get_internal_session(self, repository_id: str) -> dict | None:
        now = time.time()
        if self._uses_database:
            try:
                from psycopg.rows import dict_row
                with self._pool().connection() as connection:
                    with connection.cursor(row_factory=dict_row) as cursor:
                        cursor.execute(
                            "SELECT * FROM public.repository_sessions "
                            "WHERE repository_id = %s AND expires_at > %s",
                            (repository_id, now),
                        )
                        row = cursor.fetchone()
                return self._row_to_session(row) if row else None
            except Exception as error:
                raise RuntimeError("Unable to retrieve the repository session.") from error

        with self._lock:
            session = self._sessions.get(repository_id)
            if session is None or session["expires_at"] <= now:
                return None
            return dict(session)

    def update_session(self, repository_id: str, **updates) -> dict | None:
        if not updates or not set(updates).issubset(ALLOWED_UPDATE_FIELDS):
            raise ValueError("Invalid session update fields.")
        if "status" in updates and updates["status"] not in VALID_STATUSES:
            raise ValueError("Invalid repository status.")

        now = time.time()
        if self._uses_database:
            try:
                from psycopg.rows import dict_row
                from psycopg.types.json import Jsonb
                with self._pool().connection() as connection:
                    with connection.transaction():
                        with connection.cursor(row_factory=dict_row) as cursor:
                            cursor.execute(
                                "SELECT * FROM public.repository_sessions "
                                "WHERE repository_id = %s AND expires_at > %s FOR UPDATE",
                                (repository_id, now),
                            )
                            row = cursor.fetchone()
                            if row is None:
                                return None
                            assignments = []
                            values = []
                            for field, value in updates.items():
                                assignments.append(f"{field} = %s")
                                values.append(Jsonb(value) if field in {"metadata", "analysis"} and value is not None else value)
                            assignments.append("updated_at = %s")
                            values.extend([now, repository_id])
                            cursor.execute(
                                f"UPDATE public.repository_sessions SET {', '.join(assignments)} "
                                "WHERE repository_id = %s RETURNING *",
                                values,
                            )
                            updated = cursor.fetchone()
                return self._public_session(self._row_to_session(updated))
            except Exception as error:
                raise RuntimeError("Unable to update the repository session.") from error

        with self._lock:
            session = self._sessions.get(repository_id)
            if session is None or session["expires_at"] <= now:
                return None
            previous_status = session["status"]
            new_status = updates.get("status", previous_status)
            if previous_status not in IMPORT_STATUSES and new_status in IMPORT_STATUSES:
                if self._active_imports >= MAX_CONCURRENT_IMPORTS:
                    raise RuntimeError("Maximum concurrent imports reached.")
                self._active_imports += 1
            elif previous_status in IMPORT_STATUSES and new_status not in IMPORT_STATUSES:
                self._active_imports = max(0, self._active_imports - 1)
            session.update(updates)
            session["updated_at"] = now
            return self._public_session(session)

    def delete_session(self, repository_id: str) -> dict | None:
        if self._uses_database:
            try:
                from psycopg.rows import dict_row
                with self._pool().connection() as connection:
                    with connection.cursor(row_factory=dict_row) as cursor:
                        cursor.execute(
                            "DELETE FROM public.repository_sessions "
                            "WHERE repository_id = %s RETURNING *",
                            (repository_id,),
                        )
                        row = cursor.fetchone()
                return self._row_to_session(row) if row else None
            except Exception as error:
                raise RuntimeError("Unable to delete the repository session.") from error

        with self._lock:
            session = self._sessions.pop(repository_id, None)
            if session and session["status"] in IMPORT_STATUSES:
                self._active_imports = max(0, self._active_imports - 1)
            return session

    def cleanup_expired_sessions(self) -> list[dict]:
        now = time.time()
        if self._uses_database:
            try:
                from psycopg.rows import dict_row
                with self._pool().connection() as connection:
                    with connection.cursor(row_factory=dict_row) as cursor:
                        cursor.execute(
                            "SELECT * FROM public.repository_sessions WHERE expires_at <= %s",
                            (now,),
                        )
                        rows = cursor.fetchall()
                return [self._row_to_session(row) for row in rows]
            except Exception as error:
                raise RuntimeError("Unable to find expired repository sessions.") from error

        with self._lock:
            return [
                dict(session) for session in self._sessions.values()
                if session["expires_at"] <= now
            ]

    def finalize_expired_session(self, repository_id: str) -> bool:
        now = time.time()
        if self._uses_database:
            try:
                with self._pool().connection() as connection:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "DELETE FROM public.repository_sessions "
                            "WHERE repository_id = %s AND expires_at <= %s",
                            (repository_id, now),
                        )
                        return cursor.rowcount > 0
            except Exception as error:
                raise RuntimeError("Unable to finalize the expired repository session.") from error

        with self._lock:
            session = self._sessions.get(repository_id)
            if session is None or session["expires_at"] > now:
                return False
            self._sessions.pop(repository_id)
            if session["status"] in IMPORT_STATUSES:
                self._active_imports = max(0, self._active_imports - 1)
            return True

    def _prune_expired_memory_sessions(self, now: float) -> None:
        expired = [
            key for key, value in self._sessions.items()
            if value["expires_at"] <= now
        ]
        for key in expired:
            session = self._sessions.pop(key)
            if session["status"] in IMPORT_STATUSES:
                self._active_imports = max(0, self._active_imports - 1)


repository_sessions = RepositorySessionStore()
