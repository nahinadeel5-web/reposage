
import os
import httpx


# Ollama configuration
OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://127.0.0.1:11434"
)

OLLAMA_CHAT_MODEL = os.getenv(
    "OLLAMA_CHAT_MODEL",
    "qwen2.5:3b"
)

TIMEOUT = 120.0


def check_ollama_connection() -> dict:
    """Check whether Ollama is running and the chat model is available."""

    try:
        response = httpx.get(
            f"{OLLAMA_BASE_URL}/api/tags",
            timeout=10.0
        )

        response.raise_for_status()

        data = response.json()

        installed_models = [
            model["name"]
            for model in data.get("models", [])
        ]

        model_available = any(
            name == OLLAMA_CHAT_MODEL
            or name.startswith(OLLAMA_CHAT_MODEL + "-")
            for name in installed_models
        )

        return {
            "connected": True,
            "chat_model": OLLAMA_CHAT_MODEL,
            "model_available": model_available,
            "installed_models": installed_models,
        }

    except httpx.RequestError as error:
        raise RuntimeError(
            "Cannot connect to Ollama. Make sure Ollama is running."
        ) from error

    except httpx.HTTPStatusError as error:
        raise RuntimeError(
            "Ollama returned an unsuccessful response."
        ) from error


def generate_chat_response(
    prompt: str,
    system_prompt: str = "You are RepoSage, an AI codebase analyst."
) -> str:
    """Generate an AI response using the local Ollama chat model."""

    if not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    payload = {
        "model": OLLAMA_CHAT_MODEL,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "stream": False,
        "options": {
            "temperature": 0.2
        }
    }

    try:
        response = httpx.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        return data["message"]["content"]

    except httpx.TimeoutException as error:
        raise RuntimeError(
            "Ollama took too long to generate a response."
        ) from error

    except httpx.HTTPError as error:
        raise RuntimeError(
            "Unable to generate a response from Ollama."
        ) from error

    except (KeyError, TypeError) as error:
        raise RuntimeError(
            "Ollama returned an unexpected response."
        ) from error
