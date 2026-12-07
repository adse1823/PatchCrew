from pathlib import Path


class PathGuardError(Exception):
    pass


def guard_path(raw: str, work_dir: Path) -> Path:
    """
    Resolve raw path relative to work_dir and verify it stays inside the sandbox.
    Raises PathGuardError if the resolved path escapes work_dir.
    """
    target = (work_dir / raw).resolve()
    try:
        target.relative_to(work_dir.resolve())
    except ValueError:
        raise PathGuardError(f"path {raw!r} escapes sandbox {work_dir}")
    return target
