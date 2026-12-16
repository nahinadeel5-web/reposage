import httpx

from app.config import settings


OLLAMA_TIMEOUT = 120.0
GROQ_TIMEOUT = 90.0
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


def check_ollama_connection() -> dict:
    """Check whether the local Ollama server and chat model are available."""
    try:
        response = httpx.get(
            f"{settings.ollama_base_url}/api/tags",
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()

        installed_models = [
            model["name"]
            for model in data.get("models", [])
            if isinstance(model, dict) and isinstance(model.get("name"), str)
        ]

        model_available = any(
            name == settings.ollama_chat_model
            or name.startswith(settings.ollama_chat_model + "-")
            for name in installed_models
        )

        return {
            "connected": True,
            "provider": "ollama",
            "chat_model": settings.ollama_chat_model,
            "model_available": model_available,
            "installed_models": installed_models,
        }
    except httpx.RequestError as error:
        raise RuntimeError(
            "Cannot connect to Ollama. Make sure it is running."
        ) from error
    except httpx.HTTPStatusError as error:
        raise RuntimeError(
            "Ollama returned an unsuccessful response."
        ) from error


def _generate_ollama_response(prompt: str, system_prompt: str) -> str:
    payload = {
        "model": settings.ollama_chat_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "options": {"temperature": 0.2},
    }

    try:
        response = httpx.post(
            f"{settings.ollama_base_url}/api/chat",
            json=payload,
            timeout=OLLAMA_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        content = data["message"]["content"]

        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Ollama returned an empty response.")

        return content.strip()
    except httpx.TimeoutException as error:
        raise RuntimeError(
            "Ollama took too long to generate a response."
        ) from error
    except httpx.HTTPError as error:
        raise RuntimeError(
            "Unable to communicate with Ollama."
        ) from error
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError(
            "Ollama returned an unexpected response."
        ) from error


def _generate_groq_response(prompt: str, system_prompt: str) -> str:
    if not settings.groq_api_key:
        raise RuntimeError(
            "Groq API key is missing. Configure GROQ_API_KEY."
        )

    payload = {
        "model": settings.groq_chat_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }

    try:
        response = httpx.post(
            GROQ_API_URL,
            headers=headers,
            json=payload,
            timeout=GROQ_TIMEOUT,
        )

        if response.status_code == 401:
            raise RuntimeError(
                "Groq authentication failed. Check your API key."
            )
        if response.status_code == 429:
            raise RuntimeError(
                "Groq API rate limit or usage quota reached. "
                "Please try again later."
            )
        if response.status_code >= 500:
            raise RuntimeError(
                "Groq is temporarily unavailable. Please try again."
            )

        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]

        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Groq returned an empty response.")

        return content.strip()
    except httpx.TimeoutException as error:
        raise RuntimeError(
            "The Groq AI service took too long to respond."
        ) from error
    except httpx.HTTPStatusError as error:
        raise RuntimeError(
            "Groq rejected the request. Check the model configuration."
        ) from error
    except httpx.RequestError as error:
        raise RuntimeError(
            "Unable to connect to the Groq AI service."
        ) from error
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise RuntimeError(
            "Groq returned an unexpected response."
        ) from error


def generate_chat_response(
    prompt: str,
    system_prompt: str = "You are RepoSage, an AI codebase analyst.",
) -> str:
    """Generate an AI response using the configured chat provider."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")
    if not isinstance(system_prompt, str) or not system_prompt.strip():
        raise ValueError("System prompt cannot be empty.")

    if settings.chat_provider == "ollama":
        return _generate_ollama_response(prompt, system_prompt)
    if settings.chat_provider == "groq":
        return _generate_groq_response(prompt, system_prompt)

    raise RuntimeError(
        f"Unsupported chat provider: {settings.chat_provider}."
    )
