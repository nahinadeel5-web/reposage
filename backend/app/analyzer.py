
from app.scanner import scan_repository
from app.language_detector import detect_languages
from app.file_tree import build_repository_tree
from app.source_reader import read_repository_files


def analyze_repository(repository_path: str) -> dict:
    """
    Run the complete repository analysis pipeline.

    Steps:
    1. Scan eligible repository files.
    2. Detect languages and file types.
    3. Build the repository file tree.
    4. Read safe source files.
    5. Calculate repository statistics.
    """

    scan_result = scan_repository(repository_path)
    scanned_files = scan_result["files"]

    language_result = detect_languages(scanned_files)
    tree_result = build_repository_tree(scanned_files)

    source_files = read_repository_files(
        repository_path,
        scanned_files,
    )

    scanned_file_count = scan_result["file_count"]
    scanned_size = scan_result["total_size_bytes"]
    source_line_count = sum(
        file_info["line_count"]
        for file_info in source_files
    )

    statistics = {
        # Canonical statistics
        "total_scanned_files": scanned_file_count,
        "total_scanned_size_bytes": scanned_size,
        "successfully_read_files": len(source_files),
        "total_source_lines": source_line_count,

        # Compatibility aliases for frontend components
        "total_files": scanned_file_count,
        "file_count": scanned_file_count,
        "total_size_bytes": scanned_size,
    }

    return {
        "repository_path": repository_path,
        "statistics": statistics,
        "languages": language_result,
        "file_tree": tree_result,
        "source_files": source_files,
    }
