import subprocess
import sys
from pathlib import Path


def run_tests(work_dir: Path) -> str:
    tests_dir = work_dir / "tests"
    if not tests_dir.exists():
        return "ERROR: tests/ directory not found"

    result = subprocess.run(
        [
            sys.executable, "-m", "pytest", "tests/",
            "-v", "--tb=short", "-q",
            "-p", "no:asyncio",
        ],
        cwd=work_dir,
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = result.stdout + result.stderr
    return output.strip() if output.strip() else "(no output)"
