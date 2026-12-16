
from pathlib import PurePosixPath


def generate_file_tree(files: list) -> dict:
    """Generate a nested directory tree from scanned file paths."""

    tree = {}

    for file_info in files:
        if not isinstance(file_info, dict):
            continue

        file_path = file_info.get("path", "")

        if not isinstance(file_path, str) or not file_path:
            continue

        # Scanner-generated paths always use POSIX separators.
        if "\\" in file_path or "\x00" in file_path:
            continue

        path = PurePosixPath(file_path)

        if path.is_absolute() or ".." in path.parts:
            continue

        current_level = tree

        for part in path.parts:
            if part in ("", "."):
                continue

            if part not in current_level:
                current_level[part] = {}

            current_level = current_level[part]

    return tree


def format_file_tree(tree: dict, indent: int = 0) -> str:
    """Convert a nested file tree into readable text."""

    lines = []

    items = sorted(
        tree.items(),
        key=lambda item: (
            not bool(item[1]),
            item[0].lower(),
        ),
    )

    for name, children in items:
        prefix = "    " * indent

        if children:
            lines.append(f"{prefix}{name}/")
            child_text = format_file_tree(children, indent + 1)

            if child_text:
                lines.append(child_text)
        else:
            lines.append(f"{prefix}{name}")

    return "\n".join(lines)


def build_repository_tree(files: list) -> dict:
    """Return structured and formatted versions of the file tree."""

    tree = generate_file_tree(files)

    return {
        "tree": tree,
        "formatted_tree": format_file_tree(tree),
    }
