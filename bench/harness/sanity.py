"""
Sanity checks for the benchmark.

Two invariants must hold before any agent tuning begins:

  1. No-op agent scores 0 % — every task has a real, testable bug.
  2. Oracle agent scores 100 % — every solution file + hidden test is correct.

Run from the project root::

    python -m bench.harness.sanity
    # or
    python bench/harness/sanity.py
"""
import shutil
import sys
from pathlib import Path

from bench.harness.runner import RunResult

TASKS_DIR = Path(__file__).parent.parent / "tasks"


# ---------------------------------------------------------------------------
# Agent stubs
# ---------------------------------------------------------------------------

def noop_agent(work_dir: Path, issue: str) -> None:
    """Does nothing — baseline that must score 0 %."""


def _make_oracle(task_dir: Path):
    """
    Returns an agent that overwrites buggy files with the known-good versions
    from task_dir/solution/.

    Using file copies (not git apply) so the oracle is robust to patch format
    issues and can be validated independently of the diff tooling.
    """
    solution_dir = task_dir / "solution"

    def oracle_agent(work_dir: Path, issue: str) -> None:
        for src in solution_dir.iterdir():
            shutil.copy2(src, work_dir / src.name)

    return oracle_agent


# ---------------------------------------------------------------------------
# Sanity runner
# ---------------------------------------------------------------------------

def run_sanity_checks(tasks_dir: Path = TASKS_DIR) -> bool:
    """
    Run no-op and oracle checks on every task.

    Returns True iff all checks pass.
    """
    task_dirs = sorted(
        d for d in tasks_dir.iterdir()
        if d.is_dir() and (d / "task.yaml").exists()
    )

    if not task_dirs:
        print("No tasks found — nothing to check.")
        return False

    print(f"{'=' * 60}")
    print(f"SANITY CHECKS  ({len(task_dirs)} tasks)")
    print(f"{'=' * 60}\n")

    noop_ok_count = 0
    oracle_ok_count = 0
    failures: list[str] = []

    from bench.harness.runner import run_task
    for task_dir in task_dirs:
        task_id = task_dir.name
        noop_r = run_task(task_dir, noop_agent)
        oracle_r = run_task(task_dir, _make_oracle(task_dir))

        noop_ok = not noop_r.passed   # bug must exist → no-op should FAIL
        oracle_ok = oracle_r.passed   # patch must fix it → oracle should PASS

        if noop_ok:
            noop_ok_count += 1
        else:
            failures.append(f"  {task_id}: no-op PASSED (bug not detected by hidden tests)")

        if oracle_ok:
            oracle_ok_count += 1
        else:
            failures.append(f"  {task_id}: oracle FAILED (patch or hidden tests broken)")
            if oracle_r.agent_error:
                failures.append(f"    agent error: {oracle_r.agent_error}")
            failures.append(f"    output:\n{_indent(oracle_r.score_output[:1200])}")

        noop_sym = "OK" if noop_ok else "!!"
        oracle_sym = "OK" if oracle_ok else "!!"
        print(f"  {task_id}")
        print(f"    no-op  [{noop_sym}]  {'correctly fails' if noop_ok else 'wrongly passes - hidden tests miss the bug'}")
        print(f"    oracle [{oracle_sym}]  {'correctly passes' if oracle_ok else 'wrongly fails - patch or test broken'}")
        print()

    print(f"{'=' * 60}")
    print(f"No-op  correctly fails : {noop_ok_count}/{len(task_dirs)}")
    print(f"Oracle correctly passes: {oracle_ok_count}/{len(task_dirs)}")

    all_ok = (noop_ok_count == len(task_dirs)) and (oracle_ok_count == len(task_dirs))
    if all_ok:
        print("\n[PASS] All sanity checks passed - benchmark is valid.")
    else:
        print(f"\n[FAIL] {len(failures)} issue(s) found:\n")
        for line in failures:
            print(line)

    return all_ok


def _indent(text: str, prefix: str = "    ") -> str:
    return "\n".join(prefix + line for line in text.splitlines())


if __name__ == "__main__":
    ok = run_sanity_checks()
    sys.exit(0 if ok else 1)
