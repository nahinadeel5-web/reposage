
from pathlib import Path


MAX_CHUNK_LINES = 60
OVERLAP_LINES = 10


def chunk_source_file(
    file_info: dict,
    max_lines: int = MAX_CHUNK_LINES,
    overlap: int = OVERLAP_LINES,
) -> list:
    """
    Split source code into overlapping chunks.

    Each chunk retains its file path and line numbers.
    """

    if max_lines <= 0:
        raise ValueError("max_lines must be greater than zero.")

    if overlap < 0 or overlap >= max_lines:
        raise ValueError(
            "overlap must be non-negative and smaller than max_lines."
        )

    content = file_info.get("content", "")
    file_path = file_info.get("path", "unknown")

    if not content.strip():
        return []

    lines = content.splitlines()
    chunks = []

    start = 0

    while start < len(lines):
        end = min(start + max_lines, len(lines))

        chunk_content = "\n".join(lines[start:end])

        chunks.append({
            "file_path": file_path,
            "start_line": start + 1,
            "end_line": end,
            "content": chunk_content,
        })

        if end == len(lines):
            break

        start = end - overlap

    return chunks


def chunk_repository_files(source_files: list) -> list:
    """Create chunks for all successfully read source files."""

    all_chunks = []

    for file_info in source_files:
        chunks = chunk_source_file(file_info)
        all_chunks.extend(chunks)

    for index, chunk in enumerate(all_chunks):
        chunk["chunk_id"] = (
            f"{Path(chunk['file_path']).as_posix()}:{chunk['start_line']}"
        )

    return all_chunks
