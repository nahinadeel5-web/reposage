
import re
from pathlib import Path


MAX_FILE_SIZE = 1 * 1024 * 1024


# Common credential patterns. Files matching these patterns are
# excluded from AI processing rather than partially redacted.
SECRET_PATTERNS = [
    re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
    ),
    re.compile(
        r"(?i)\bapi[_-]?key\s*[:=]\s*['\"][^'\"]{12,}['\"]"
    ),
    re.compile(
        r"(?i)\bsecret[_-]?key\s*[:=]\s*['\"][^'\"]{12,}['\"]"
    ),
    re.compile(
        r"(?i)\bpassword\s*[:=]\s*['\"][^'\"]{6,}['\"]"
    ),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z\-_]{30,}\b"),
    re.compile(
        r"(?i)\bclient_secret\s*[:=]\s*['\"][^'\"]{8,}['\"]"
    ),
    re.compile(
        r"(?i)\baccess_token\s*[:=]\s*['\"][^'\"]{12,}['\"]"
    ),
]


def contains_secrets(content: str) -> bool:
    """Return True if content contains a recognized secret pattern."""

    return any(pattern.search(content) for pattern in SECRET_PATTERNS)


def read_source_file(file_path: Path) -> dict | None:
    """Read a source file while applying basic safety checks."""

    try:
        if file_path.is_symlink() or not file_path.is_file():
            return None

        if file_path.stat().st_size > MAX_FILE_SIZE:
            return None

        content = file_path.read_text(
            encoding="utf-8",
            errors="strict",
        )

    except (OSError, UnicodeDecodeError):
        return None

    if "\x00" in content:
        return None

    if contains_secrets(content):
        return None

    return {
        "content": content,
        "size_bytes": len(content.encode("utf-8")),
        "line_count": len(content.splitlines()),
    }


def read_repository_files(
    repository_path: str,
    scanned_files: list,
) -> list:
    """Read approved scanner results without leaving the repository root."""

    root_path = Path(repository_path).resolve()
    results = []

    for file_info in scanned_files:
        raw_path = file_info.get("path", "")

        if not isinstance(raw_path, str) or not raw_path:
            continue

        # Scanner paths use POSIX separators. Reject alternate separators
        # and unsafe path components before constructing a local path.
        if "\\" in raw_path or "\x00" in raw_path:
            continue

        relative_path = Path(raw_path)

        if relative_path.is_absolute() or ".." in relative_path.parts:
            continue

        candidate = root_path / relative_path

        # Reject symbolic links in any component of the requested path.
        current = root_path
        has_symlink = False

        for part in relative_path.parts:
            current = current / part
            if current.is_symlink():
                has_symlink = True
                break

        if has_symlink:
            continue

        try:
            file_path = candidate.resolve(strict=True)
            file_path.relative_to(root_path)
        except (OSError, ValueError):
            continue

        result = read_source_file(file_path)

        if result is None:
            continue

        results.append({
            "path": relative_path.as_posix(),
            **result,
        })

    return results
