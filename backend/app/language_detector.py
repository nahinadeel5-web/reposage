
from collections import Counter


LANGUAGE_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
    ".c": "C",
    ".cpp": "C++",
    ".h": "C/C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".go": "Go",
    ".rs": "Rust",
    ".php": "PHP",
    ".rb": "Ruby",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".dart": "Dart",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".md": "Markdown",
    ".txt": "Text",
    ".sql": "SQL",
    ".sh": "Shell",
    ".xml": "XML",
    ".vue": "Vue",
    ".svelte": "Svelte",
}


def detect_languages(files: list) -> dict:
    """
    Detect languages and supported file types using file extensions.

    Counts represent scanned files, not necessarily files successfully
    read or indexed by the AI pipeline.
    """

    language_counts = Counter()

    for file_info in files:
        if not isinstance(file_info, dict):
            continue

        extension = file_info.get("extension", "")

        if not isinstance(extension, str):
            continue

        language = LANGUAGE_MAP.get(extension.lower())

        if language:
            language_counts[language] += 1

    total_files = sum(language_counts.values())

    results = []

    for language, count in language_counts.most_common():
        percentage = (
            round(count / total_files * 100, 2)
            if total_files
            else 0
        )

        results.append({
            "language": language,
            "file_count": count,
            "percentage": percentage,
        })

    return {
        "total_language_files": total_files,
        "languages": results,
        "primary_language": (
            results[0]["language"] if results else None
        ),
    }
