
import chromadb
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
CHROMA_DIR = BACKEND_DIR / "chroma_data"

COLLECTION_NAME = "reposage_code"

client = chromadb.PersistentClient(
    path=str(CHROMA_DIR)
)

collection = client.get_or_create_collection(
    name=COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"},
)


def store_code_embeddings(
    embedded_chunks: list,
    repository_id: str,
) -> int:
    """Store code chunks belonging to one repository."""

    if not repository_id or not repository_id.strip():
        raise ValueError("Repository ID cannot be empty.")

    if not embedded_chunks:
        return 0

    ids = []
    documents = []
    embeddings = []
    metadatas = []

    for chunk in embedded_chunks:
        embedding = chunk.get("embedding")
        content = chunk.get("content", "")
        file_path = chunk.get("file_path", "")

        if (
            not embedding
            or not content.strip()
            or not file_path
        ):
            continue

        chunk_id = chunk.get("chunk_id")

        if not chunk_id:
            continue

        # Prefix IDs to prevent collisions between repositories.
        unique_id = f"{repository_id}:{chunk_id}"

        ids.append(unique_id)
        documents.append(content)
        embeddings.append(embedding)

        metadatas.append({
            "repository_id": repository_id,
            "file_path": file_path,
            "start_line": int(chunk["start_line"]),
            "end_line": int(chunk["end_line"]),
        })

    if not ids:
        return 0

    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    return len(ids)


def search_code_embeddings(
    query_embedding: list[float],
    repository_id: str,
    top_k: int = 5,
) -> list:
    """Search only code belonging to the requested repository."""

    if not query_embedding:
        raise ValueError("Query embedding cannot be empty.")

    if not repository_id or not repository_id.strip():
        raise ValueError("Repository ID cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    repository_filter = {
        "repository_id": repository_id
    }

    repository_count = collection.count(
        where=repository_filter
    )

    if repository_count == 0:
        return []

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, repository_count),
        where=repository_filter,
        include=[
            "documents",
            "metadatas",
            "distances",
        ],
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


def delete_repository_embeddings(repository_id: str) -> int:
    """Delete all stored code chunks for one repository."""

    if not repository_id or not repository_id.strip():
        raise ValueError("Repository ID cannot be empty.")

    repository_filter = {
        "repository_id": repository_id
    }

    existing_count = collection.count(
        where=repository_filter
    )

    if existing_count == 0:
        return 0

    collection.delete(
        where=repository_filter
    )

    return existing_count
