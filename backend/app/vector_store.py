import threading
from typing import Any

from app.config import settings


COLLECTION_NAME = "reposage_code"
VECTOR_DIMENSION = 768

_chroma_collection = None
_chroma_lock = threading.Lock()
_supabase_pool = None
_supabase_lock = threading.Lock()


def _get_chroma_collection():
    """Create the local ChromaDB collection when needed."""
    global _chroma_collection

    if _chroma_collection is not None:
        return _chroma_collection

    with _chroma_lock:
        if _chroma_collection is not None:
            return _chroma_collection

        try:
            import chromadb
            from pathlib import Path

            backend_dir = Path(__file__).resolve().parents[1]
            chroma_dir = backend_dir / "chroma_data"
            client = chromadb.PersistentClient(path=str(chroma_dir))

            _chroma_collection = client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            return _chroma_collection
        except Exception as error:
            raise RuntimeError(
                "Unable to initialize the local ChromaDB database."
            ) from error


def _get_supabase_pool():
    """Create a reusable PostgreSQL connection pool."""
    global _supabase_pool

    if _supabase_pool is not None:
        return _supabase_pool
    if not settings.database_url:
        raise RuntimeError(
            "Supabase database URL is missing. Configure DATABASE_URL."
        )

    with _supabase_lock:
        if _supabase_pool is not None:
            return _supabase_pool

        try:
            from psycopg.conninfo import make_conninfo
            from psycopg_pool import ConnectionPool

            connection_string = make_conninfo(
                settings.database_url,
                sslmode="require",
            )
            pool = ConnectionPool(
                conninfo=connection_string,
                min_size=1,
                max_size=4,
                timeout=15,
                open=False,
            )
            pool.open(wait=True)
            _supabase_pool = pool
            return _supabase_pool
        except Exception as error:
            raise RuntimeError(
                "Unable to connect to the Supabase PostgreSQL database."
            ) from error


def _validate_repository_id(repository_id: str) -> None:
    if not isinstance(repository_id, str) or not repository_id.strip():
        raise ValueError("Repository ID cannot be empty.")


def _validate_vector(
    embedding: Any,
    expected_dimension: int = VECTOR_DIMENSION,
) -> list[float]:
    """Validate an embedding before storing or searching."""
    import math

    if not isinstance(embedding, (list, tuple)):
        raise ValueError("Embedding must be a list of numbers.")
    if len(embedding) != expected_dimension:
        raise ValueError(
            f"Embedding must contain exactly {expected_dimension} values."
        )

    vector = []
    for value in embedding:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError("Embedding contains an invalid numeric value.")
        vector.append(float(value))
    return vector


def _prepare_chunks(
    embedded_chunks: list,
    repository_id: str,
) -> list[dict]:
    """Validate and prepare chunks for database storage."""
    prepared = []

    for chunk in embedded_chunks:
        if not isinstance(chunk, dict):
            continue

        embedding = chunk.get("embedding")
        content = chunk.get("content")
        file_path = chunk.get("file_path")
        chunk_id = chunk.get("chunk_id")

        if (
            not isinstance(content, str)
            or not content.strip()
            or not isinstance(file_path, str)
            or not file_path.strip()
            or not isinstance(chunk_id, str)
            or not chunk_id.strip()
        ):
            continue

        try:
            start_line = int(chunk["start_line"])
            end_line = int(chunk["end_line"])
        except (KeyError, TypeError, ValueError):
            continue

        if start_line <= 0 or end_line < start_line:
            continue

        prepared.append({
            "id": f"{repository_id}:{chunk_id}",
            "repository_id": repository_id,
            "chunk_id": chunk_id,
            "content": content,
            "file_path": file_path,
            "start_line": start_line,
            "end_line": end_line,
            "embedding": _validate_vector(embedding),
        })

    return prepared


def _store_chroma(prepared: list[dict], repository_id: str) -> int:
    collection = _get_chroma_collection()
    collection.upsert(
        ids=[item["id"] for item in prepared],
        documents=[item["content"] for item in prepared],
        embeddings=[item["embedding"] for item in prepared],
        metadatas=[
            {
                "repository_id": repository_id,
                "file_path": item["file_path"],
                "start_line": item["start_line"],
                "end_line": item["end_line"],
            }
            for item in prepared
        ],
    )
    return len(prepared)


def _store_supabase(prepared: list[dict]) -> int:
    pool = _get_supabase_pool()
    query = """
        INSERT INTO public.code_embeddings (
            id, repository_id, chunk_id, content, file_path,
            start_line, end_line, embedding
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s::extensions.vector
        )
        ON CONFLICT (repository_id, chunk_id)
        DO UPDATE SET
            id = EXCLUDED.id,
            content = EXCLUDED.content,
            file_path = EXCLUDED.file_path,
            start_line = EXCLUDED.start_line,
            end_line = EXCLUDED.end_line,
            embedding = EXCLUDED.embedding,
            created_at = NOW()
    """
    records = [
        (
            item["id"], item["repository_id"], item["chunk_id"],
            item["content"], item["file_path"], item["start_line"],
            item["end_line"],
            "[" + ",".join(map(str, item["embedding"])) + "]",
        )
        for item in prepared
    ]

    try:
        with pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.executemany(query, records)
        return len(records)
    except Exception as error:
        raise RuntimeError(
            "Unable to store code embeddings in Supabase."
        ) from error


def store_code_embeddings(
    embedded_chunks: list,
    repository_id: str,
) -> int:
    """Store code chunks using the configured vector database."""
    _validate_repository_id(repository_id)
    if not embedded_chunks:
        return 0

    prepared = _prepare_chunks(embedded_chunks, repository_id)
    if not prepared:
        return 0

    if settings.vector_store_provider == "chroma":
        return _store_chroma(prepared, repository_id)
    if settings.vector_store_provider == "supabase":
        return _store_supabase(prepared)

    raise RuntimeError(
        f"Unsupported vector database provider: {settings.vector_store_provider}."
    )


def _search_chroma(
    query_embedding: list[float],
    repository_id: str,
    top_k: int,
) -> list[dict]:
    collection = _get_chroma_collection()
    repository_filter = {"repository_id": repository_id}
    repository_count = collection.count(where=repository_filter)

    if repository_count == 0:
        return []

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, repository_count),
        where=repository_filter,
        include=["documents", "metadatas", "distances"],
    )

    matches = []
    if not results["ids"] or not results["ids"][0]:
        return matches

    for index, chunk_id in enumerate(results["ids"][0]):
        matches.append({
            "chunk_id": chunk_id,
            "content": results["documents"][0][index],
            "metadata": results["metadatas"][0][index],
            "distance": results["distances"][0][index],
        })
    return matches


def _search_supabase(
    query_embedding: list[float],
    repository_id: str,
    top_k: int,
) -> list[dict]:
    pool = _get_supabase_pool()
    vector_string = "[" + ",".join(map(str, query_embedding)) + "]"
    query = """
        SELECT
            id, content, repository_id, file_path,
            start_line, end_line,
            embedding OPERATOR(extensions.<=>)
                %s::extensions.vector AS distance
        FROM public.code_embeddings
        WHERE repository_id = %s
        ORDER BY embedding OPERATOR(extensions.<=>)
            %s::extensions.vector
        LIMIT %s
    """

    try:
        with pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    query,
                    (vector_string, repository_id, vector_string, top_k),
                )
                rows = cursor.fetchall()

        return [
            {
                "chunk_id": row[0],
                "content": row[1],
                "metadata": {
                    "repository_id": row[2],
                    "file_path": row[3],
                    "start_line": row[4],
                    "end_line": row[5],
                },
                "distance": float(row[6]),
            }
            for row in rows
        ]
    except Exception as error:
        raise RuntimeError(
            "Unable to search code embeddings in Supabase."
        ) from error


def search_code_embeddings(
    query_embedding: list[float],
    repository_id: str,
    top_k: int = 5,
) -> list[dict]:
    """Search code chunks belonging only to one repository."""
    _validate_repository_id(repository_id)
    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    query_vector = _validate_vector(query_embedding)

    if settings.vector_store_provider == "chroma":
        return _search_chroma(query_vector, repository_id, top_k)
    if settings.vector_store_provider == "supabase":
        return _search_supabase(query_vector, repository_id, top_k)

    raise RuntimeError(
        f"Unsupported vector database provider: {settings.vector_store_provider}."
    )


def _delete_chroma(repository_id: str) -> int:
    collection = _get_chroma_collection()
    repository_filter = {"repository_id": repository_id}
    existing_count = collection.count(where=repository_filter)

    if existing_count:
        collection.delete(where=repository_filter)
    return existing_count


def _delete_supabase(repository_id: str) -> int:
    pool = _get_supabase_pool()
    query = """
        DELETE FROM public.code_embeddings
        WHERE repository_id = %s
        RETURNING id
    """

    try:
        with pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, (repository_id,))
                deleted_rows = cursor.fetchall()
        return len(deleted_rows)
    except Exception as error:
        raise RuntimeError(
            "Unable to delete repository embeddings from Supabase."
        ) from error


def delete_repository_embeddings(repository_id: str) -> int:
    """Delete all embeddings associated with one repository."""
    _validate_repository_id(repository_id)

    if settings.vector_store_provider == "chroma":
        return _delete_chroma(repository_id)
    if settings.vector_store_provider == "supabase":
        return _delete_supabase(repository_id)

    raise RuntimeError(
        f"Unsupported vector database provider: {settings.vector_store_provider}."
    )


def get_repository_embedding_count(repository_id: str) -> int:
    """Return the number of stored chunks for one repository."""
    _validate_repository_id(repository_id)

    if settings.vector_store_provider == "chroma":
        return _get_chroma_collection().count(
            where={"repository_id": repository_id}
        )

    if settings.vector_store_provider == "supabase":
        pool = _get_supabase_pool()
        try:
            with pool.connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT COUNT(*)
                        FROM public.code_embeddings
                        WHERE repository_id = %s
                        """,
                        (repository_id,),
                    )
                    result = cursor.fetchone()
            return int(result[0])
        except Exception as error:
            raise RuntimeError(
                "Unable to count repository embeddings in Supabase."
            ) from error

    raise RuntimeError(
        f"Unsupported vector database provider: {settings.vector_store_provider}."
    )
