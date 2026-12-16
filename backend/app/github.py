
import httpx
import re
from urllib.parse import urlparse

from fastapi import HTTPException


GITHUB_OWNER_PATTERN = re.compile(r"^[A-Za-z0-9-]{1,39}$")
GITHUB_REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")


def parse_github_url(url: str) -> dict:
    """Validate a public GitHub repository URL and extract its details."""

    url = url.strip()

    if not url:
        raise HTTPException(
            status_code=400,
            detail="GitHub URL cannot be empty."
        )

    parsed = urlparse(url)

    if parsed.scheme not in ("https", "http"):
        raise HTTPException(
            status_code=400,
            detail="URL must start with https:// or http://"
        )

    if parsed.netloc.lower() not in ("github.com", "www.github.com"):
        raise HTTPException(
            status_code=400,
            detail="Please provide a GitHub repository URL."
        )

    if parsed.query or parsed.fragment:
        raise HTTPException(
            status_code=400,
            detail="Query parameters and fragments are not allowed."
        )

    parts = parsed.path.strip("/").split("/")

    if len(parts) != 2 or not all(parts):
        raise HTTPException(
            status_code=400,
            detail="URL must contain only an owner and repository name."
        )

    owner = parts[0]
    repository = parts[1]

    if repository.endswith(".git"):
        repository = repository[:-4]

    if not GITHUB_OWNER_PATTERN.fullmatch(owner):
        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub owner name."
        )

    if not GITHUB_REPO_PATTERN.fullmatch(repository):
        raise HTTPException(
            status_code=400,
            detail="Invalid repository name."
        )

    return {
        "owner": owner,
        "repository": repository,
        "platform": "GitHub"
    }
def get_repository_metadata(owner: str, repository: str) -> dict:
    """Fetch public GitHub repository metadata."""

    api_url = f"https://api.github.com/repos/{owner}/{repository}"

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    try:
        response = httpx.get(
            api_url,
            headers=headers,
            timeout=10.0
        )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="GitHub API request timed out. Please try again."
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Unable to connect to GitHub. Please try again later."
        )

    if response.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail="Repository not found or is not publicly accessible."
        )

    if response.status_code in (403, 429):
        raise HTTPException(
            status_code=429,
            detail="GitHub API rate limit reached. Please try again later."
        )

    if response.status_code >= 500:
        raise HTTPException(
            status_code=502,
            detail="GitHub is temporarily unavailable."
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail="GitHub returned an unexpected response."
        )

    data = response.json()

    return {
        "name": data["name"],
        "owner": data["owner"]["login"],
        "description": data["description"],
        "language": data["language"],
        "stars": data["stargazers_count"],
        "forks": data["forks_count"],
        "open_issues": data["open_issues_count"],
        "default_branch": data["default_branch"],
        "size_kb": data["size"],
        "url": data["html_url"],
        "created_at": data["created_at"],
        "updated_at": data["updated_at"]
    }