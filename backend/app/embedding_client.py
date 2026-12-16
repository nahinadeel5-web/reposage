
import os
import httpx


# Embedding model configuration
OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://127.0.0.1:11434"
)

EMBEDDING_MODEL = os.getenv(
    "OLLAMA_EMBEDDING_MODEL",
    "nomic-embed-text"
)

TIMEOUT = 120.0


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Convert text or source code into numerical embeddings.
    """

    if not texts:
        return []

    if not all(text.strip() for text in texts):
        raise ValueError("Input texts cannot be empty.")

    payload = {
        "model": EMBEDDING_MODEL,
        "input": texts,
    }

    try:
        response = httpx.post(
            f"{OLLAMA_BASE_URL}/api/embed",
            json=payload,
            timeout=TIMEOUT,
        )

        response.raise_for_status()

        data = response.json()
        embeddings = data["embeddings"]

        if len(embeddings) != len(texts):
            raise RuntimeError(
                "Embedding response count does not match input count."
            )

        return embeddings

    except httpx.TimeoutException as error:
        raise RuntimeError(
            "Embedding generation timed out."
        ) from error

    except httpx.HTTPError as error:
        raise RuntimeError(
            "Unable to communicate with the embedding model."
        ) from error

    except (KeyError, TypeError) as error:
        raise RuntimeError(
            "Unexpected response from Ollama embedding API."
        ) from error
