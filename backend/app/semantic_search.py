from app.embedding_client import generate_embeddings
from app.vector_store import search_code_embeddings


def semantic_code_search(
    question: str,
    repository_id: str,
    top_k: int = 5,
) -> list:
    """Search only the code belonging to a specific repository."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Search question cannot be empty.")
    if not isinstance(repository_id, str) or not repository_id.strip():
        raise ValueError("Repository ID cannot be empty.")
    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    query_embedding = generate_embeddings(
        [question.strip()],
        task_type="RETRIEVAL_QUERY",
    )[0]

    matches = search_code_embeddings(
        query_embedding=query_embedding,
        repository_id=repository_id,
        top_k=top_k,
    )

    return [
        {
            "file_path": match["metadata"]["file_path"],
            "start_line": match["metadata"]["start_line"],
            "end_line": match["metadata"]["end_line"],
            "content": match["content"],
            "distance": match["distance"],
        }
        for match in matches
    ]
