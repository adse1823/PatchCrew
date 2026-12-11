"""
CLI entry point for PatchCrew.

  patchcrew run <task-id>              — run agent on one task
  patchcrew bench [--split] [--repeats] — run agent on all (or split) tasks
"""
import argparse
import json
import sys
from pathlib import Path

# Walk up from this file until we find the project root (contains bench/).
# This works for both editable installs and direct script runs regardless
# of how many directory levels deep __file__ resolves.
def _find_project_root() -> Path:
    for p in [Path(__file__).resolve(), *Path(__file__).resolve().parents]:
        if (p / "bench").is_dir():
            return p
    raise RuntimeError(f"Could not find project root above {Path(__file__).resolve()}")

_PROJECT_ROOT = _find_project_root()
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import yaml
from dotenv import load_dotenv

load_dotenv()  # loads .env from cwd (or any parent), no-op if absent

from bench.harness.runner import run_task, RunResult
from patchcrew.budget import Budget, BudgetExceeded
from patchcrew.tracing import NullTracer, Tracer

_AGENTS = {
    "stage1": "patchcrew.agents.stage1",
    "stage2": "patchcrew.agents.stage2",
    "stage3": "patchcrew.agents.stage3",
    "stage4": "patchcrew.agents.stage4",
    "stage4b": "patchcrew.agents.stage4b",
    "stage5": "patchcrew.agents.stage5",
}

def _load_agent_run(name: str):
    import importlib
    if name not in _AGENTS:
        raise SystemExit(f"Unknown agent {name!r}. Available: {list(_AGENTS)}")
    return importlib.import_module(_AGENTS[name]).run

TASKS_DIR = _PROJECT_ROOT / "bench" / "tasks"
TRACES_DIR = Path("traces")


def _load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _make_agent(agent_name: str, trace_path: Path | None = None):
    """
    Returns an AgentFn that runs the chosen agent implementation.
    trace_path is written outside the sandbox so it survives sandbox cleanup.
    """
    import os
    agent_run = _load_agent_run(agent_name)
    provider = os.environ.get("PATCHCREW_PROVIDER", "anthropic")

    def agent(work_dir: Path, issue: str) -> None:
        if provider == "ollama":
            budget = Budget(max_steps=20, max_cost_usd=999.0, max_seconds=600.0)
        else:
            budget = Budget(max_steps=20, max_cost_usd=1.00, max_seconds=180.0)
        if trace_path:
            with Tracer(trace_path) as tracer:
                agent_run(work_dir, issue, budget=budget, tracer=tracer)
        else:
            agent_run(work_dir, issue, budget=budget)
    return agent


def cmd_run(args: argparse.Namespace) -> int:
    task_id = args.task
    task_dir = TASKS_DIR / task_id
    if not task_dir.exists():
        print(f"ERROR: task {task_id!r} not found")
        print(f"       looked in: {TASKS_DIR}")
        available = sorted(d.name for d in TASKS_DIR.iterdir() if d.is_dir()) if TASKS_DIR.exists() else []
        if available:
            print(f"       available: {', '.join(available[:5])}{'...' if len(available) > 5 else ''}")
        return 1

    meta = _load_yaml(task_dir / "task.yaml")
    issue = meta["issue"]

    print(f"{'=' * 60}")
    print(f"Task  : {task_id}")
    print(f"Issue : {issue}")
    print(f"{'=' * 60}")

    trace_path = TRACES_DIR / f"{task_id}-run00.jsonl" if not args.no_trace else None
    agent = _make_agent(args.agent, trace_path)

    result = run_task(task_dir, agent)

    print(f"{'=' * 60}")
    print(f"Scoring with hidden tests...")
    sym = "PASS" if result.passed else "FAIL"
    print(f"[{sym}]  {result.n_passed}/{result.total_tests} hidden tests passed  "
          f"({result.wall_seconds}s wall)")
    if result.agent_error:
        print(f"Agent error: {result.agent_error}")
    if trace_path and trace_path.exists():
        print(f"Trace: {trace_path}")
    if args.verbose:
        print("\n--- hidden test output ---")
        print(result.score_output)

    return 0 if result.passed else 1


def cmd_bench(args: argparse.Namespace) -> int:
    split = args.split or None
    n_repeats = args.repeats

    task_dirs = sorted(
        d for d in TASKS_DIR.iterdir()
        if d.is_dir() and (d / "task.yaml").exists()
    )
    if split:
        task_dirs = [
            d for d in task_dirs
            if _load_yaml(d / "task.yaml").get("split") == split
        ]

    if not task_dirs:
        print("No tasks found.")
        return 1

    total_tasks = len(task_dirs) * n_repeats
    print(f"{'=' * 60}")
    print(f"Benchmark  split={split or 'all'}  tasks={len(task_dirs)}  "
          f"repeats={n_repeats}  total={total_tasks} runs")
    print(f"{'=' * 60}\n")

    results: list[RunResult] = []
    for task_dir in task_dirs:
        for i in range(n_repeats):
            task_id = task_dir.name
            trace_path = (
                TRACES_DIR / f"{task_id}-run{i:02d}.jsonl"
                if not args.no_trace else None
            )
            agent = _make_agent(args.agent, trace_path)
            print(f"\n--- {task_id}  (run {i})  [{args.agent}] ---")
            result = run_task(task_dir, agent, run_index=i)
            results.append(result)

            sym = "PASS" if result.passed else "FAIL"
            err = f"  error: {result.agent_error}" if result.agent_error else ""
            print(f"  [{sym}] {result.n_passed}/{result.total_tests} tests  "
                  f"{result.wall_seconds}s{err}")

    n_passed = sum(1 for r in results if r.passed)
    n_total = len(results)
    pct = 100 * n_passed // n_total if n_total else 0
    print(f"\n{'=' * 60}")
    print(f"TOTAL: {n_passed}/{n_total} passed ({pct}%)")

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps([r.as_dict() for r in results], indent=2), encoding="utf-8")
        print(f"Results saved to {out}")

    return 0 if n_passed == n_total else 1


def main() -> None:
    parser = argparse.ArgumentParser(prog="patchcrew")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Run agent on a single task")
    p_run.add_argument("task", help="Task ID, e.g. 001-top-n-off-by-one")
    p_run.add_argument("-v", "--verbose", action="store_true", help="Print hidden test output")
    p_run.add_argument("--agent", choices=list(_AGENTS), default="stage5",
                       help="Agent implementation to use (default: stage2)")
    p_run.add_argument("--no-trace", action="store_true", help="Disable trace file")

    p_bench = sub.add_parser("bench", help="Run agent on all (or split) tasks")
    p_bench.add_argument("--split", choices=["tune", "heldout"], default=None)
    p_bench.add_argument("--repeats", type=int, default=1)
    p_bench.add_argument("--agent", choices=list(_AGENTS), default="stage5",
                         help="Agent implementation to use (default: stage2)")
    p_bench.add_argument("--json-out", metavar="FILE", help="Save results as JSON")
    p_bench.add_argument("--no-trace", action="store_true")

    args = parser.parse_args()
    if args.cmd == "run":
        sys.exit(cmd_run(args))
    elif args.cmd == "bench":
        sys.exit(cmd_bench(args))


if __name__ == "__main__":
    main()
