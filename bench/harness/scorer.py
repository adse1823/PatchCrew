"""
Copies hidden tests into the work dir and runs them with pytest.

Hidden tests are never shown to the agent.  They are injected only here,
after the agent has finished, so "edit the visible tests until they pass"
is not a winning strategy.
"""
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ScoreResult:
    passed: bool       # True iff all hidden tests passed
    total: int         # number of test cases collected
    n_failed: int      # number that failed or errored
    n_passed: int      # number that passed
    output: str        # raw pytest stdout+stderr (for traces)


def score(work_dir: Path, hidden_tests_src: Path) -> ScoreResult:
    """
    Inject hidden tests into work_dir and run them.

    Args:
        work_dir:          the sandbox directory the agent worked in.
        hidden_tests_src:  bench/tasks/<id>/hidden_tests/

    Returns:
        ScoreResult with pass/fail summary.
    """
    dest = work_dir / "hidden_tests"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(hidden_tests_src, dest)

    result = subprocess.run(
        [
            sys.executable, "-m", "pytest", str(dest),
            "-v", "--tb=short", "-q",
            "-p", "no:asyncio",   # pytest-asyncio crashes on plain sync tests
        ],
        cwd=work_dir,
        capture_output=True,
        text=True,
        timeout=60,
    )

    output = result.stdout + result.stderr
    n_passed, n_failed, total = _parse_summary(output)

    return ScoreResult(
        passed=(result.returncode == 0 and total > 0),
        total=total,
        n_failed=n_failed,
        n_passed=n_passed,
        output=output,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _parse_summary(output: str) -> tuple[int, int, int]:
    """Return (passed, failed, total) from pytest -q output."""
    passed = sum(int(m) for m in re.findall(r"(\d+) passed", output))
    failed = sum(int(m) for m in re.findall(r"(\d+) failed", output))
    errors = sum(int(m) for m in re.findall(r"(\d+) error", output))
    total = passed + failed + errors
    return passed, failed + errors, total
