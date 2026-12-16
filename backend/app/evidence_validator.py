
import re


CITATION_PATTERN = re.compile(
    r"\[([^\[\]\n:]+):(\d+)-(\d+)\]"
)


def validate_citations(answer: str, sources: list) -> dict:
    """
    Validate citations against the source chunks retrieved
    for the current question.
    """

    if not isinstance(answer, str):
        raise ValueError("Answer must be a string.")

    if not isinstance(sources, list):
        raise ValueError("Sources must be a list.")

    available_sources = {}

    for source in sources:
        if not isinstance(source, dict):
            continue

        path = source.get("file_path")
        start = source.get("start_line")
        end = source.get("end_line")

        if (
            isinstance(path, str)
            and isinstance(start, int)
            and isinstance(end, int)
            and start > 0
            and end >= start
        ):
            available_sources.setdefault(path, []).append(
                (start, end)
            )

    citations = CITATION_PATTERN.findall(answer)

    valid_citations = []
    invalid_citations = []

    for path, start_text, end_text in citations:
        start = int(start_text)
        end = int(end_text)

        is_valid = (
            start > 0
            and end >= start
            and any(
                start >= source_start and end <= source_end
                for source_start, source_end
                in available_sources.get(path, [])
            )
        )

        citation = {
            "file_path": path,
            "start_line": start,
            "end_line": end,
        }

        if is_valid:
            valid_citations.append(citation)
        else:
            invalid_citations.append(citation)

    return {
        "valid_citations": valid_citations,
        "invalid_citations": invalid_citations,
        "has_citations": bool(citations),
        "all_citations_valid": (
            bool(citations) and not invalid_citations
        ),
    }


def validate_codebase_answer(answer: str, sources: list) -> dict:
    """Return an answer with citation-validation information."""

    validation = validate_citations(answer, sources)

    if validation["invalid_citations"]:
        status = "invalid_citations"
    elif not validation["has_citations"]:
        status = "no_citations"
    else:
        status = "citations_valid"

    return {
        "answer": answer,
        "citation_status": status,
        **validation,
    }
