
import math

from app.code_chunker import chunk_repository_files
from app.embedding_client import generate_embeddings


def _validate_embedding(embedding, expected_dimension=None):
    """Validate one embedding vector before it reaches the vector store."""

    if not isinstance(embedding, (list, tuple)) or not embedding:
        raise RuntimeError("Embedding provider returned an invalid vector.")

    if expected_dimension is not None and len(embedding) != expected_dimension:
        raise RuntimeError(
            "Embedding dimensions are inconsistent across batches."
        )

    for value in embedding:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise RuntimeError(
                "Embedding contains an invalid numeric value."
            )

    return [float(value) for value in embedding]


def generate_repository_embeddings(
    source_files: list,
    batch_size: int = 32,
) -> list:
    """
    Chunk repository source files and generate validated embeddings.

    Original file paths and line ranges are preserved for citations.
    """

    if batch_size <= 0:
        raise ValueError("batch_size must be greater than zero.")

    chunks = chunk_repository_files(source_files)

    if not chunks:
        return []

    results = []
    expected_dimension = None

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]

        texts = [
            (
                f"File: {chunk['file_path']}\n"
                f"Lines: {chunk['start_line']}-{chunk['end_line']}\n"
                f"Code:\n{chunk['content']}"
            )
            for chunk in batch
        ]

        embeddings = generate_embeddings(texts)

        if not isinstance(embeddings, (list, tuple)):
            raise RuntimeError(
                "Embedding provider returned an invalid response."
            )

        if len(embeddings) != len(batch):
            raise RuntimeError(
                "Embedding count does not match chunk count."
            )

        for chunk, embedding in zip(batch, embeddings):
            validated = _validate_embedding(
                embedding,
                expected_dimension,
            )

            if expected_dimension is None:
                expected_dimension = len(validated)

            results.append({
                **chunk,
                "embedding": validated,
            })

    return results
