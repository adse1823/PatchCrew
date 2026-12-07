"""
Runs an agent against a single task (or a batch of tasks) and records metrics.

An agent is any callable with the signature::

    def agent(work_dir: Path, issue: str) -> None: ...

It receives the sandbox directory and the issue description.  It should
modify files in work_dir to fix the bug.  Any return value is ignored.
"""
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Optional

import yaml

from bench.harness.sandbox import task_sandbox
from bench.harness.scorer import ScoreResult, score

AgentFn = Callable[[Path, str], None]


@dataclass
class RunResult:
    task_id: str
    run_index: int
    passed: bool
    total_tests: int
    n_failed: int
    n_passed: int
    wall_seconds: float
    agent_error: Optional[str]
    score_output: str

    def as_dict(self) -> dict:
        return asdict(self)


def run_task(
    task_dir: Path,
    agent_fn: AgentFn,
    run_index: int = 0,
) -> RunResult:
    """
    Run one agent attempt on one task.

    Creates a sandbox, calls agent_fn, scores the result, returns metrics.
    The sandbox is always cleaned up regardless of errors.
    """
    task_id = task_dir.name
    meta = _load_yaml(task_dir / "task.yaml")
    issue: str = meta["issue"]

    t0 = time.perf_counter()
    agent_error: Optional[str] = None
    result: Optional[ScoreResult] = None

    with task_sandbox(task_dir) as work_dir:
        try:
            agent_fn(work_dir, issue)
        except Exception as exc:
            agent_error = f"{type(exc).__name__}: {exc}"

        result = score(work_dir, task_dir / "hidden_tests")

    elapsed = time.perf_counter() - t0

    return RunResult(
        task_id=task_id,
        run_index=run_index,
        passed=result.passed,
        total_tests=result.total,
        n_failed=result.n_failed,
        n_passed=result.n_passed,
        wall_seconds=round(elapsed, 2),
        agent_error=agent_error,
        score_output=result.output,
    )


def run_benchmark(
    tasks_dir: Path,
    agent_fn: AgentFn,
    n_repeats: int = 1,
    split: Optional[str] = None,
) -> list[RunResult]:
    """
    Run agent_fn on every task in tasks_dir, n_repeats times each.

    Args:
        split: if set ("tune" or "heldout"), only runs tasks with that split.
    """
    task_dirs = sorted(
        d for d in tasks_dir.iterdir()
        if d.is_dir() and (d / "task.yaml").exists()
    )
    if split:
        task_dirs = [
            d for d in task_dirs
            if _load_yaml(d / "task.yaml").get("split") == split
        ]

    results: list[RunResult] = []
    for task_dir in task_dirs:
        for i in range(n_repeats):
            results.append(run_task(task_dir, agent_fn, run_index=i))

    return results


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))
