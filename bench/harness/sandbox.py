"""
Creates a throwaway copy of a task repo for the agent to work in.

The sandbox initialises a git repo in the temp dir so that solution patches
(unified diffs) can be applied cleanly with `git apply`.
"""
import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path


_GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "harness",
    "GIT_AUTHOR_EMAIL": "harness@bench",
    "GIT_COMMITTER_NAME": "harness",
    "GIT_COMMITTER_EMAIL": "harness@bench",
}


@contextmanager
def task_sandbox(task_dir: Path):
    """
    Context manager that yields a fresh writable copy of task_dir/repo/.

    On entry:
      - Copies task_dir/repo/ into a temp directory.
      - Initialises a git repo and commits the initial state so that
        `git apply <patch>` works without extra flags.

    On exit:
      - Deletes the temp directory unconditionally.

    Usage::

        with task_sandbox(task_dir) as work_dir:
            agent(work_dir, issue_text)
            result = score(work_dir, task_dir / "hidden_tests")
    """
    repo_src = task_dir / "repo"
    if not repo_src.is_dir():
        raise FileNotFoundError(f"No repo/ directory in {task_dir}")

    with tempfile.TemporaryDirectory(prefix="patchcrew_") as tmp:
        work_dir = Path(tmp) / "work"
        shutil.copytree(repo_src, work_dir)

        _git(["init"], work_dir)
        _git(["add", "-A"], work_dir)
        _git(["commit", "-m", "initial"], work_dir)

        yield work_dir


def apply_patch(patch_path: Path, work_dir: Path) -> None:
    """Apply a unified-diff patch file to work_dir using `git apply`."""
    _git(["apply", "--whitespace=fix", str(patch_path)], work_dir)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=_GIT_ENV,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"`git {' '.join(args)}` failed in {cwd}:\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
    return result
