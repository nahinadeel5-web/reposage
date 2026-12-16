import math
import time

import httpx

from app.config import settings


OLLAMA_TIMEOUT = 120.0
GEMINI_TIMEOUT = 90.0
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_BATCH_SIZE = 32
MAX_RETRIES = 3

VALID_TASK_TYPES = {"RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"}


def _validate_embeddings(embeddings: list, expected_count: int) -> list[list[float]]:
    if not isinstance(embeddings, list) or len(embeddings) != expected_count:
        raise RuntimeError(
            "Embedding count does not match the number of input texts."
        )

    validated = []
    expected_dimension = None

    for embedding in embeddings:
        if not isinstance(embedding, (list, tuple)) or not embedding:
            raise RuntimeError("Embedding provider returned an invalid vector.")

        if expected_dimension is None:
            expected_dimension = len(embedding)
        if len(embedding) != expected_dimension:
            raise RuntimeError("Embedding dimensions are inconsistent.")

        vector = []
        for value in embedding:
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise RuntimeError(
                    "Embedding contains an invalid numeric value."
                )
            vector.append(float(value))
        validated.append(vector)

    return validated


def _generate_ollama_embeddings(texts: list[str]) -> list[list[float]]:
    payload = {
        "model": settings.ollama_embedding_model,
        "input": texts,
    }

    try:
        response = httpx.post(
            f"{settings.ollama_base_url}/api/embed",
            json=payload,
            timeout=OLLAMA_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        return _validate_embeddings(data["embeddings"], len(texts))
    except httpx.TimeoutException as error:
        raise RuntimeError(
            "Local embedding generation timed out."
        ) from error
    except httpx.HTTPError as error:
        raise RuntimeError(
            "Unable to communicate with the local embedding service."
        ) from error
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError(
            "Local embedding provider returned an unexpected response."
        ) from error


def _generate_gemini_batch(
    texts: list[str],
    task_type: str,
) -> list[list[float]]:
    if not settings.gemini_api_key:
        raise RuntimeError(
            "Gemini API key is missing. Configure GEMINI_API_KEY."
        )
    if settings.gemini_embedding_dimension <= 0:
        raise RuntimeError(
            "Gemini embedding dimension must be greater than zero."
        )

    model = settings.gemini_embedding_model
    requests = [
        {
            "model": f"models/{model}",
            "content": {"parts": [{"text": text}]},
            "taskType": task_type,
            "outputDimensionality": settings.gemini_embedding_dimension,
        }
        for text in texts
    ]

    headers = {
        "x-goog-api-key": settings.gemini_api_key,
        "Content-Type": "application/json",
    }
    url = f"{GEMINI_API_URL}/{model}:batchEmbedContents"

    for attempt in range(MAX_RETRIES):
        try:
            response = httpx.post(
                url,
                headers=headers,
                json={"requests": requests},
                timeout=GEMINI_TIMEOUT,
            )

            if response.status_code in (429, 500, 502, 503, 504):
                if attempt < MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)
                    continue
                if response.status_code == 429:
                    raise RuntimeError(
                        "Gemini embedding quota or rate limit reached. "
                        "Please try again later."
                    )
                raise RuntimeError(
                    "Gemini embedding service is temporarily unavailable."
                )

            if response.status_code == 400:
                raise RuntimeError(
                    "Gemini rejected the embedding request. "
                    "Check the model and embedding configuration."
                )
            if response.status_code == 403:
                raise RuntimeError(
                    "Gemini API access denied. Check API key and project access."
                )

            response.raise_for_status()
            data = response.json()
            embeddings = [
                item["values"] for item in data["embeddings"]
            ]
            validated = _validate_embeddings(embeddings, len(texts))

            if any(
                len(vector) != settings.gemini_embedding_dimension
                for vector in validated
            ):
                raise RuntimeError(
                    "Gemini returned embeddings with an unexpected dimension."
                )
            return validated

        except httpx.TimeoutException as error:
            if attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(
                "Gemini embedding generation timed out."
            ) from error
        except httpx.HTTPStatusError as error:
            raise RuntimeError(
                "Gemini returned an unsuccessful embedding response."
            ) from error
        except httpx.RequestError as error:
            if attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(
                "Unable to connect to the Gemini embedding service."
            ) from error
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise RuntimeError(
                "Gemini returned an unexpected embedding response."
            ) from error

    raise RuntimeError("Gemini embedding generation failed.")


def _generate_gemini_embeddings(
    texts: list[str],
    task_type: str,
) -> list[list[float]]:
    results = []
    for start in range(0, len(texts), GEMINI_BATCH_SIZE):
        batch = texts[start:start + GEMINI_BATCH_SIZE]
        results.extend(_generate_gemini_batch(batch, task_type))
    return results


def generate_embeddings(
    texts: list[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> list[list[float]]:
    """Generate embeddings using Ollama locally or Gemini in the cloud."""
    if not isinstance(texts, list):
        raise ValueError("Texts must be provided as a list.")
    if not texts:
        return []
    if not all(
        isinstance(text, str) and text.strip()
        for text in texts
    ):
        raise ValueError("All input texts must be non-empty strings.")
    if task_type not in VALID_TASK_TYPES:
        raise ValueError("Unsupported embedding task type.")

    if settings.embedding_provider == "ollama":
        return _generate_ollama_embeddings(texts)
    if settings.embedding_provider == "gemini":
        return _generate_gemini_embeddings(texts, task_type)

    raise RuntimeError(
        f"Unsupported embedding provider: {settings.embedding_provider}."
    )
