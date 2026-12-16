import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"

load_dotenv(ENV_FILE)


def get_int_env(name: str, default: int) -> int:
    """Read an integer environment variable safely."""
    value = os.getenv(name)

    if value is None or not value.strip():
        return default

    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be a valid integer.") from error


def get_csv_env(name: str, default: str) -> tuple[str, ...]:
    """Read a comma-separated environment variable."""
    value = os.getenv(name, default)
    return tuple(
        item.strip().rstrip("/")
        for item in value.split(",")
        if item.strip()
    )


@dataclass(frozen=True)
class Settings:
    """Central configuration for local and cloud environments."""

    app_env: str = os.getenv("APP_ENV", "development").lower()
    chat_provider: str = os.getenv("CHAT_PROVIDER", "ollama").lower()
    embedding_provider: str = os.getenv("EMBEDDING_PROVIDER", "ollama").lower()
    vector_store_provider: str = os.getenv("VECTOR_STORE_PROVIDER", "chroma").lower()
    session_store_provider: str = os.getenv("SESSION_STORE_PROVIDER", "memory").lower()

    ollama_base_url: str = os.getenv(
        "OLLAMA_BASE_URL", "http://127.0.0.1:11434"
    ).rstrip("/")
    ollama_chat_model: str = os.getenv("OLLAMA_CHAT_MODEL", "qwen2.5:3b")
    ollama_embedding_model: str = os.getenv(
        "OLLAMA_EMBEDDING_MODEL", "nomic-embed-text"
    )

    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_chat_model: str = os.getenv(
        "GROQ_CHAT_MODEL", "openai/gpt-oss-20b"
    )

    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_embedding_model: str = os.getenv(
        "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"
    )
    gemini_embedding_dimension: int = get_int_env(
        "GEMINI_EMBEDDING_DIMENSION", 768
    )

    database_url: str = os.getenv("DATABASE_URL", "")

    frontend_origins: tuple[str, ...] = get_csv_env(
        "REPOSAGE_FRONTEND_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )


settings = Settings()
