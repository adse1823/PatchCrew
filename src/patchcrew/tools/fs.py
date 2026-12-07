import re
from pathlib import Path

from .base import guard_path


def list_dir(raw_path: str, work_dir: Path) -> str:
    path = guard_path(raw_path, work_dir)
    if not path.exists():
        return f"ERROR: {raw_path!r} does not exist"
    if path.is_file():
        return f"ERROR: {raw_path!r} is a file, not a directory"
    entries = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name))
    lines = [f"  {'  ' if p.is_file() else ''}{p.name}{'/' if p.is_dir() else ''}" for p in entries]
    return "\n".join(lines) if lines else "(empty directory)"


def read_file(
    raw_path: str,
    work_dir: Path,
    start_line: int | None = None,
    end_line: int | None = None,
) -> str:
    path = guard_path(raw_path, work_dir)
    if not path.exists():
        return f"ERROR: {raw_path!r} does not exist"
    if path.is_dir():
        return f"ERROR: {raw_path!r} is a directory"
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return f"ERROR: {raw_path!r} is not a text file"

    all_lines = content.splitlines()
    if start_line is not None or end_line is not None:
        s = (start_line or 1) - 1
        e = end_line if end_line is not None else len(all_lines)
        slice_ = all_lines[s:e]
        numbered = [f"{s + i + 1}: {line}" for i, line in enumerate(slice_)]
    else:
        numbered = [f"{i + 1}: {line}" for i, line in enumerate(all_lines)]
    return "\n".join(numbered)


def grep(pattern: str, raw_path: str, work_dir: Path) -> str:
    path = guard_path(raw_path, work_dir)
    if not path.exists():
        return f"ERROR: {raw_path!r} does not exist"
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        return f"ERROR: invalid regex {pattern!r}: {exc}"

    files = [path] if path.is_file() else sorted(path.rglob("*.py"))
    results = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            if regex.search(line):
                rel = f.relative_to(work_dir)
                results.append(f"{rel}:{lineno}: {line}")
    return "\n".join(results) if results else "(no matches)"


def str_replace_edit(raw_path: str, old_str: str, new_str: str, work_dir: Path) -> str:
    path = guard_path(raw_path, work_dir)
    if not path.exists():
        return f"ERROR: {raw_path!r} does not exist"
    if path.is_dir():
        return f"ERROR: {raw_path!r} is a directory"
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return f"ERROR: {raw_path!r} is not a text file"

    count = content.count(old_str)
    if count == 0:
        return f"ERROR: old_str not found in {raw_path!r}"
    if count > 1:
        return f"ERROR: old_str appears {count} times — provide more context to make it unique"

    path.write_text(content.replace(old_str, new_str, 1), encoding="utf-8")
    return f"OK: replaced 1 occurrence in {raw_path!r}"
