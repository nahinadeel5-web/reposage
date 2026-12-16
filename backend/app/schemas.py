
from pydantic import BaseModel, Field, HttpUrl


class RepositoryImportRequest(BaseModel):
    """Request to import a public GitHub repository."""

    url: HttpUrl


class RepositoryImportResponse(BaseModel):
    """Safe response returned after creating an import session."""

    repository_id: str
    repository_url: str
    owner: str
    repository: str
    status: str


class RepositoryStatusResponse(BaseModel):
    """Public repository session status."""

    repository_id: str
    repository_url: str
    owner: str
    repository: str
    status: str
    error: str | None = None
    created_at: float
    updated_at: float
    expires_at: float


class RepositoryQuestionRequest(BaseModel):
    """Question submitted to the repository AI assistant."""

    question: str = Field(
        min_length=1,
        max_length=2000,
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
    )


class RepositorySearchRequest(BaseModel):
    """Semantic search request."""

    query: str = Field(
        min_length=1,
        max_length=1000,
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
    )

class RepositoryRequest(BaseModel):
    """Request containing a GitHub repository URL."""

    url: HttpUrl
