"""Shared PostgreSQL connection pool for RepoSage services."""

from threading import Lock

from app.config import settings

_pool = None
_pool_lock = Lock()


def get_database_pool():
    """Return the lazily initialized PostgreSQL connection pool."""
    global _pool

    if _pool is not None:
        return _pool
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is missing. Configure the Supabase connection string.")

    with _pool_lock:
        if _pool is not None:
            return _pool
        try:
            from psycopg.conninfo import make_conninfo
            from psycopg_pool import ConnectionPool

            conninfo = make_conninfo(settings.database_url, sslmode="require")
            _pool = ConnectionPool(
                conninfo=conninfo,
                min_size=1,
                max_size=4,
                timeout=15,
                open=False,
            )
            _pool.open(wait=True)
            return _pool
        except Exception as error:
            _pool = None
            raise RuntimeError("Unable to connect to the Supabase PostgreSQL database.") from error


def close_database_pool() -> None:
    """Close the shared pool during application shutdown."""
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None
