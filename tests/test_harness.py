"""
Unit tests for the harness components.

The LLM is never called here — a fake agent (a simple lambda) replaces it,
so these tests run fast and are entirely deterministic.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

TASKS_DIR = Path(__file__).parent.parent / "bench" / "tasks"
FIRST_TASK = TASKS_DIR / "001-top-n-off-by-one"


# ---------------------------------------------------------------------------
# Sandbox tests
# ---------------------------------------------------------------------------

class TestSandbox:
    def test_creates_work_dir(self):
        from bench.harness.sandbox import task_sandbox
        with task_sandbox(FIRST_TASK) as work_dir:
            assert work_dir.is_dir()

    def test_work_dir_deleted_on_exit(self):
        from bench.harness.sandbox import task_sandbox
        with task_sandbox(FIRST_TASK) as work_dir:
            captured = work_dir
        assert not captured.exists()

    def test_repo_files_are_copied(self):
        from bench.harness.sandbox import task_sandbox
        with task_sandbox(FIRST_TASK) as work_dir:
            assert (work_dir / "word_counter.py").exists()

    def test_is_a_git_repo(self):
        from bench.harness.sandbox import task_sandbox
        with task_sandbox(FIRST_TASK) as work_dir:
            result = subprocess.run(
                ["git", "rev-parse", "--git-dir"],
                cwd=work_dir,
                capture_output=True,
            )
            assert result.returncode == 0

    def test_agent_modifications_are_visible(self):
        from bench.harness.sandbox import task_sandbox
        marker = "# modified by test"

        def agent(work_dir, issue):
            target = work_dir / "word_counter.py"
            target.write_text(marker)

        with task_sandbox(FIRST_TASK) as work_dir:
            agent(work_dir, "")
            assert (work_dir / "word_counter.py").read_text() == marker


# ---------------------------------------------------------------------------
# Scorer tests
# ---------------------------------------------------------------------------

class TestScorer:
    def test_buggy_code_fails_hidden_tests(self):
        from bench.harness.sandbox import task_sandbox
        from bench.harness.scorer import score
        with task_sandbox(FIRST_TASK) as work_dir:
            result = score(work_dir, FIRST_TASK / "hidden_tests")
        assert not result.passed
        assert result.n_failed > 0

    def test_fixed_code_passes_hidden_tests(self):
        from bench.harness.sandbox import task_sandbox, apply_patch
        from bench.harness.scorer import score
        with task_sandbox(FIRST_TASK) as work_dir:
            apply_patch(FIRST_TASK / "solution.patch", work_dir)
            result = score(work_dir, FIRST_TASK / "hidden_tests")
        assert result.passed
        assert result.n_failed == 0

    def test_hidden_tests_injected_into_work_dir(self):
        from bench.harness.sandbox import task_sandbox
        from bench.harness.scorer import score
        with task_sandbox(FIRST_TASK) as work_dir:
            score(work_dir, FIRST_TASK / "hidden_tests")
            # hidden_tests dir is created during scoring
            assert (work_dir / "hidden_tests").is_dir()


# ---------------------------------------------------------------------------
# Runner tests
# ---------------------------------------------------------------------------

class TestRunner:
    def test_noop_agent_fails(self):
        from bench.harness.runner import run_task
        result = run_task(FIRST_TASK, lambda w, i: None)
        assert not result.passed
        assert result.task_id == "001-top-n-off-by-one"

    def test_oracle_agent_passes(self):
        from bench.harness.runner import run_task
        from bench.harness.sandbox import apply_patch

        def oracle(work_dir, issue):
            apply_patch(FIRST_TASK / "solution.patch", work_dir)

        result = run_task(FIRST_TASK, oracle)
        assert result.passed

    def test_run_index_recorded(self):
        from bench.harness.runner import run_task
        result = run_task(FIRST_TASK, lambda w, i: None, run_index=7)
        assert result.run_index == 7

    def test_agent_exception_recorded(self):
        from bench.harness.runner import run_task

        def bad_agent(work_dir, issue):
            raise RuntimeError("oops")

        result = run_task(FIRST_TASK, bad_agent)
        assert result.agent_error is not None
        assert "oops" in result.agent_error

    def test_wall_seconds_positive(self):
        from bench.harness.runner import run_task
        result = run_task(FIRST_TASK, lambda w, i: None)
        assert result.wall_seconds > 0

    def test_run_benchmark_returns_one_result_per_task_per_repeat(self):
        from bench.harness.runner import run_benchmark
        results = run_benchmark(TASKS_DIR, lambda w, i: None, n_repeats=1)
        assert len(results) == 15

    def test_run_benchmark_split_filter(self):
        from bench.harness.runner import run_benchmark
        tune = run_benchmark(TASKS_DIR, lambda w, i: None, n_repeats=1, split="tune")
        heldout = run_benchmark(TASKS_DIR, lambda w, i: None, n_repeats=1, split="heldout")
        assert len(tune) == 12
        assert len(heldout) == 3
