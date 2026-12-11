"""
Stage 4b agent: pre-explored repo map + auto run_tests + diff injection on failure.

Improves on Stage 4's failed re-read approach. Instead of re-injecting the full file
(which bloats context and caused a timeout on task 021), injects a compact unified diff
showing exactly what the last edit changed, paired with the test failure.

The model sees:
  - What it changed (diff, ~5-10 lines)
  - Why it failed (test error message)

Rather than:
  - The entire file again (full re-read, 30+ lines each time)

Snapshots all source files at the start so the diff is always original → current,
not previous-edit → current.
"""
import difflib
from pathlib import Path
from typing import Any

from ..budget import Budget, BudgetExceeded
from ..llm import LLM
from ..tools.base import PathGuardError
from ..tools import fs, testing
from ..tracing import NullTracer

SYSTEM_PROMPT = """\
You are PatchCrew, an autonomous bug-fixing agent.

You are operating inside a sandboxed Python repository.  The repo already has a \
tests/ directory with passing visible tests.  Your job is to fix exactly the bug \
described in the issue — no refactoring, no unrelated changes.

IMPORTANT — PATH RULES
  Source files live directly in the repo root: e.g. "min_stack.py", "solution.py".
  Test files live under tests/: e.g. "tests/test_min_stack.py".
  NEVER try to read a source file from tests/ — they are not there.
  The repo map below shows exact filenames.  Use those names exactly.

TOOLS AVAILABLE
  list_dir(path)                       — list directory contents
  read_file(path, start_line, end_line) — read a file (line range optional)
  grep(pattern, path)                  — regex search in file or directory
  str_replace_edit(path, old_str, new_str) — replace an exact substring (must be unique)
  run_tests()                          — run pytest on tests/

MANDATORY STRATEGY — follow in order
  1. The repo map is already shown below — do NOT call list_dir again.
  2. read_file the relevant source file (use the exact name from the map).
  3. Identify the bug.  If unsure, use grep to search for the suspicious pattern.
  4. YOU MUST call str_replace_edit to apply the fix.  Writing the fix in plain text
     is NOT acceptable — you must actually call the tool.  If you are not 100% sure
     of the fix, make your best guess — run_tests will tell you immediately if it works.
  5. After your edit, run_tests is called automatically.  Read the output carefully.
  6. If tests still fail: a diff of your edit and the test failure will be shown.
     Study what changed and why it failed, then apply a corrected str_replace_edit.
     Repeat until all tests pass.
  7. Once all tests pass, stop — return a one-line summary and do NOT call more tools.

STOPPING RULE
  Once run_tests shows all tests passing, do NOT call any more tools.  Return a brief \
plain-text summary of the fix and stop.
"""

_TOOL_SCHEMAS: list[dict] = [
    {
        "name": "list_dir",
        "description": "List files and subdirectories in a directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path relative to the sandbox root (e.g. \".\" or \"src/\").",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a source file, optionally restricted to a line range.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative path to the file."},
                "start_line": {"type": "integer", "description": "First line to read (1-indexed, inclusive)."},
                "end_line": {"type": "integer", "description": "Last line to read (1-indexed, inclusive)."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "grep",
        "description": "Search for a Python regex pattern in a file or directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Python regex pattern."},
                "path": {"type": "string", "description": "File or directory to search."},
            },
            "required": ["pattern", "path"],
        },
    },
    {
        "name": "str_replace_edit",
        "description": (
            "Replace an exact substring in a file. "
            "old_str must appear exactly once — fails if 0 or 2+ occurrences."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative path to the file."},
                "old_str": {"type": "string", "description": "Exact text to replace (must be unique in file)."},
                "new_str": {"type": "string", "description": "Replacement text."},
            },
            "required": ["path", "old_str", "new_str"],
        },
    },
    {
        "name": "run_tests",
        "description": "Run the visible pytest test suite. No arguments needed.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
]


def _fmt_call(name: str, inp: dict) -> str:
    if name == "list_dir":
        return f'list_dir("{inp["path"]}")'
    if name == "read_file":
        s = f'read_file("{inp["path"]}"'
        if inp.get("start_line"):
            s += f', lines {inp["start_line"]}-{inp.get("end_line", "end")}'
        return s + ")"
    if name == "grep":
        return f'grep("{inp["pattern"][:40]}", "{inp["path"]}")'
    if name == "str_replace_edit":
        old = inp["old_str"][:50].replace("\n", "\\n")
        new = inp["new_str"][:50].replace("\n", "\\n")
        return f'str_replace_edit("{inp["path"]}", "{old}" -> "{new}")'
    if name == "run_tests":
        return "run_tests()"
    return f"{name}({inp})"


def _fmt_result(text: str) -> str:
    lines = text.splitlines()
    first = lines[0][:120] if lines else "(empty)"
    if len(lines) > 1:
        return f"{first}  ... ({len(lines)} lines)"
    return first


def _tests_failed(result: str) -> bool:
    low = result.lower()
    return "failed" in low or ("error" in low and "passed" not in low)


def _dispatch(name: str, inp: dict[str, Any], work_dir: Path) -> str:
    try:
        if name == "list_dir":
            return fs.list_dir(inp["path"], work_dir)
        if name == "read_file":
            return fs.read_file(inp["path"], work_dir, inp.get("start_line"), inp.get("end_line"))
        if name == "grep":
            return fs.grep(inp["pattern"], inp["path"], work_dir)
        if name == "str_replace_edit":
            return fs.str_replace_edit(inp["path"], inp["old_str"], inp["new_str"], work_dir)
        if name == "run_tests":
            return testing.run_tests(work_dir)
        return f"ERROR: unknown tool {name!r}"
    except PathGuardError as exc:
        return f"ERROR: {exc}"
    except Exception as exc:
        return f"ERROR: {type(exc).__name__}: {exc}"


def _build_repo_map(work_dir: Path) -> str:
    root_listing = fs.list_dir(".", work_dir)
    try:
        tests_listing = fs.list_dir("tests", work_dir)
    except Exception as exc:
        tests_listing = f"(could not list tests/: {exc})"
    return (
        "=== REPO MAP (pre-explored — do NOT call list_dir) ===\n"
        f"Root (.):\n{root_listing}\n\n"
        f"Tests (tests/):\n{tests_listing}\n"
        "=== END REPO MAP ===\n"
    )


def _snapshot_sources(work_dir: Path) -> dict[str, str]:
    """Read all .py source files in the repo root (not tests/) at start of run."""
    snapshot = {}
    for f in work_dir.glob("*.py"):
        try:
            snapshot[f.name] = f.read_text(encoding="utf-8")
        except Exception:
            pass
    return snapshot


def _make_diff(original: str, current: str, path: str) -> str:
    """Produce a compact unified diff between original and current file content."""
    orig_lines = original.splitlines(keepends=True)
    curr_lines = current.splitlines(keepends=True)
    diff = list(difflib.unified_diff(
        orig_lines, curr_lines,
        fromfile=f"{path} (original)",
        tofile=f"{path} (after your edit)",
        n=2,
    ))
    if not diff:
        return f"(no change detected in {path})"
    return "".join(diff)


def run(
    work_dir: Path,
    issue: str,
    budget: Budget | None = None,
    tracer=None,
) -> None:
    """
    Run the Stage 4b bug-fixing agent in work_dir.

    Builds on Stage 3 (pre-explored repo map + auto run_tests) and replaces
    Stage 4's full re-read with a compact diff injection: when tests fail after
    an edit, the model sees a unified diff (original → current) and the failure
    message — not the entire file again.
    """
    if budget is None:
        budget = Budget()
    if tracer is None:
        tracer = NullTracer()

    llm = LLM()

    repo_map = _build_repo_map(work_dir)
    tracer.event("pre_explore", repo_map=repo_map[:500])
    print(f"[stage4b] pre-explored repo map injected ({len(repo_map)} chars)")

    # Snapshot all source files before any edits
    source_snapshot = _snapshot_sources(work_dir)
    print(f"[stage4b] snapshotted {len(source_snapshot)} source file(s)")

    augmented_issue = f"{repo_map}\n{issue}"
    messages: list[dict] = [{"role": "user", "content": augmented_issue}]

    tracer.event("agent_start", issue=issue[:200], model=llm.model)
    print(f"[agent] model={llm.model}  max_steps={budget.max_steps}  "
          f"max_cost=${budget.max_cost_usd:.2f}  max_time={budget.max_seconds:.0f}s")

    _auto_counter = 0
    last_edited_path: str | None = None

    last_resp = None
    while True:
        budget.check()

        print(f"[step {budget.steps + 1}/{budget.max_steps}] ", end="", flush=True)
        resp = llm.chat(messages, system=SYSTEM_PROMPT, tools=_TOOL_SCHEMAS)
        last_resp = resp
        budget.record_step()
        budget.record_cost(resp.cost_usd)

        print(f"{resp.input_tokens}+{resp.output_tokens} tok  "
              f"${resp.cost_usd:.4f}  (total ${resp.cost_usd:.4f})")

        tracer.event(
            "llm_response",
            stop_reason=resp.stop_reason,
            input_tokens=resp.input_tokens,
            output_tokens=resp.output_tokens,
            cost_usd=resp.cost_usd,
            steps=budget.steps,
        )

        # Build assistant turn
        assistant_content: list[dict] = []
        tool_uses = []
        for block in resp.message.content:
            if block.type == "text":
                assistant_content.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })
                tool_uses.append(block)

        messages.append({"role": "assistant", "content": assistant_content})

        if resp.stop_reason in ("end_turn", "max_tokens") or not tool_uses:
            tracer.event("agent_done", reason=resp.stop_reason or "no_tool_calls")
            break

        # Execute tool calls
        tool_results: list[dict] = []
        made_edit = False
        already_ran_tests = False

        for tu in tool_uses:
            print(f"  -> {_fmt_call(tu.name, tu.input)}")
            tracer.event("tool_call", name=tu.name, input=tu.input)
            result_text = _dispatch(tu.name, tu.input, work_dir)
            print(f"  <- {_fmt_result(result_text)}")
            tracer.event("tool_result", name=tu.name, result=result_text[:800])
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tu.id,
                "content": result_text,
            })
            if tu.name == "str_replace_edit":
                made_edit = True
                last_edited_path = tu.input.get("path")
            if tu.name == "run_tests":
                already_ran_tests = True

        messages.append({"role": "user", "content": tool_results})

        # Auto run_tests after any edit (Stage 3 behaviour)
        if made_edit and not already_ran_tests:
            _auto_counter += 1
            auto_test_id = f"auto_run_tests_{_auto_counter}"
            print(f"  [auto] run_tests()")
            tracer.event("tool_call", name="run_tests", input={}, auto=True)
            test_result = _dispatch("run_tests", {}, work_dir)
            print(f"  <- {_fmt_result(test_result)}")
            tracer.event("tool_result", name="run_tests", result=test_result[:800], auto=True)

            messages.append({
                "role": "assistant",
                "content": [{"type": "tool_use", "id": auto_test_id, "name": "run_tests", "input": {}}],
            })
            messages.append({
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": auto_test_id, "content": test_result}],
            })

            # Stage 4b addition: if tests failed, inject a compact diff instead of
            # a full re-read. Much smaller context footprint; directly shows the model
            # what its edit changed vs the original.
            if _tests_failed(test_result) and last_edited_path:
                fname = Path(last_edited_path).name
                original = source_snapshot.get(fname)
                if original is not None:
                    try:
                        current = (work_dir / fname).read_text(encoding="utf-8")
                        diff_text = _make_diff(original, current, fname)
                    except Exception as exc:
                        diff_text = f"(could not compute diff: {exc})"

                    _auto_counter += 1
                    auto_diff_id = f"auto_diff_{_auto_counter}"
                    diff_summary = (
                        f"=== DIFF: what your edit changed in {fname} ===\n"
                        f"{diff_text}\n"
                        "=== Study the diff and the test failure above, then apply a corrected fix. ==="
                    )
                    print(f"  [auto] diff injected ({len(diff_text)} chars)")
                    tracer.event("auto_diff", path=fname, diff=diff_text[:400])

                    messages.append({
                        "role": "assistant",
                        "content": [{"type": "tool_use", "id": auto_diff_id,
                                     "name": "read_file", "input": {"path": last_edited_path}}],
                    })
                    messages.append({
                        "role": "user",
                        "content": [{"type": "tool_result",
                                     "tool_use_id": auto_diff_id,
                                     "content": diff_summary}],
                    })

    # Print agent's final summary text if any
    if last_resp:
        for block in last_resp.message.content:
            if block.type == "text" and block.text.strip():
                print(f"\n[agent says] {block.text.strip()[:400]}")
                break

    print(f"[done] {budget.steps} steps  ${budget.cost_usd:.4f}  {budget.elapsed_seconds:.1f}s\n")
