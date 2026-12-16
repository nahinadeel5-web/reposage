
import os
from pathlib import Path


# Directories excluded from repository scanning.
EXCLUDED_DIRECTORIES = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "coverage",
    ".idea",
    ".vscode",
    "vendor",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}


# Files excluded because they may contain secrets or unnecessary
# dependency-lock information.
EXCLUDED_FILES = {
    ".env",
    ".env.local",
    ".env.development",
    ".env.production",
    "credentials.json",
    "secrets.json",
    "id_rsa",
    "id_ed25519",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "pipfile.lock",
}


SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".java", ".c", ".cpp", ".h", ".hpp",
    ".cs", ".go", ".rs", ".php", ".rb",
    ".swift", ".kt", ".kts", ".dart",
    ".html", ".css", ".scss",
    ".json", ".yaml", ".yml", ".toml",
    ".md", ".txt", ".sql", ".sh",
    ".xml", ".vue", ".svelte",
}


MAX_FILE_SIZE = 1 * 1024 * 1024
MAX_FILES = 5000
MAX_TOTAL_SOURCE_SIZE = 50 * 1024 * 1024


def should_scan_file(file_path: Path) -> bool:
    """Determine whether a file is suitable for source analysis."""

    try:
        if file_path.is_symlink() or not file_path.is_file():
            return False

        filename = file_path.name.lower()

        if filename in EXCLUDED_FILES:
            return False

        if filename.startswith(".env"):
            return False

        if filename.endswith((
            ".pem",
            ".key",
            ".p12",
            ".pfx",
            ".crt",
            ".cer",
            ".keystore",
        )):
            return False

        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return False

        if file_path.stat().st_size > MAX_FILE_SIZE:
            return False

        return True

    except OSError:
        return False


def scan_repository(repository_path: str) -> dict:
    """Scan a repository while enforcing file and size limits."""

    root_path = Path(repository_path).resolve()

    if not root_path.exists() or not root_path.is_dir():
        raise ValueError("Repository directory does not exist.")

    scanned_files = []
    total_size = 0

    for current_root, directories, filenames in os.walk(
        root_path,
        followlinks=False,
    ):
        current_path = Path(current_root)

        directories[:] = [
            directory
            for directory in directories
            if directory not in EXCLUDED_DIRECTORIES
            and not (current_path / directory).is_symlink()
        ]

        for filename in filenames:
            file_path = current_path / filename

            if not should_scan_file(file_path):
                continue

            try:
                relative_path = file_path.relative_to(root_path)
                file_size = file_path.stat().st_size
            except (OSError, ValueError):
                continue

            if len(scanned_files) >= MAX_FILES:
                raise ValueError(
                    f"Repository exceeds the maximum of {MAX_FILES} "
                    "scannable files."
                )

            if total_size + file_size > MAX_TOTAL_SOURCE_SIZE:
                raise ValueError(
                    "Repository exceeds the maximum total source size."
                )

            scanned_files.append({
                "path": relative_path.as_posix(),
                "size_bytes": file_size,
                "extension": file_path.suffix.lower(),
            })

            total_size += file_size

    return {
        "repository_path": str(root_path),
        "file_count": len(scanned_files),
        "total_size_bytes": total_size,
        "files": scanned_files,
    }
