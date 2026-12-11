"""
Stage 2 agent: structured two-step exploration before the LLM loop.

Runs list_dir(".") and list_dir("tests/") automatically and injects both
maps into the initial user message so the model always has exact filenames
for both source and test files before it makes its first decision.

Fixes the dominant Stage 1 failure mode: model calls list_dir("."), sees
"min_stack.py", then tries read_file("tests/min_stack.py") — wrong path,
error, gives up.
"""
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

STRATEGY
  1. The repo map is already shown below — do NOT call list_dir again.
  2. read_file the relevant source file (use the exact name from the map).
  3. Use grep if you need to find a definition or usage.
  4. Apply exactly one str_replace_edit with the minimal targeted fix.
  5. run_tests to verify — if all pass, stop immediately.
  6. If tests still fail, re-read the error output and try again.

STOPPING RULE
  Once run_tests shows all tests passing, do NOT call any more tools.  Return \
a brief plain-text summary of the fix and stop.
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
    """Run the two exploration calls and format them as a repo map block."""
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


def run(
    work_dir: Path,
    issue: str,
    budget: Budget | None = None,
    tracer=None,
) -> None:
    """
    Run the Stage 2 bug-fixing agent in work_dir.

    Pre-explores the repo layout (root + tests/) before the LLM loop so the
    model always has exact filenames and cannot confuse source vs test paths.
    """
    if budget is None:
        budget = Budget()
    if tracer is None:
        tracer = NullTracer()

    llm = LLM()

    # Pre-exploration: run both list_dir calls and inject into the initial message.
    repo_map = _build_repo_map(work_dir)
    tracer.event("pre_explore", repo_map=repo_map[:500])
    print(f"[stage2] pre-explored repo map injected ({len(repo_map)} chars)")

    augmented_issue = f"{repo_map}\n{issue}"
    messages: list[dict] = [{"role": "user", "content": augmented_issue}]

    tracer.event("agent_start", issue=issue[:200], model=llm.model)
    print(f"[agent] model={llm.model}  max_steps={budget.max_steps}  "
          f"max_cost=${budget.max_cost_usd:.2f}  max_time={budget.max_seconds:.0f}s")

    last_resp = None
    while True:
        budget.check()

        print(f"[step {budget.steps + 1}/{budget.max_steps}] ", end="", flush=True)
        resp = llm.chat(messages, system=SYSTEM_PROMPT, tools=_TOOL_SCHEMAS)
        last_resp = resp
        budget.record_step()
        budget.record_cost(resp.cost_usd)

        print(f"{resp.input_tokens}+{resp.output_tokens} tok  "
              f"${resp.cost_usd:.4f}  (total ${budget.cost_usd:.4f})")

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

        # Execute tool calls and gather results
        tool_results: list[dict] = []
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

        messages.append({"role": "user", "content": tool_results})

    # Print agent's final summary text if any
    if last_resp:
        for block in last_resp.message.content:
            if block.type == "text" and block.text.strip():
                print(f"\n[agent says] {block.text.strip()[:400]}")
                break

    print(f"[done] {budget.steps} steps  ${budget.cost_usd:.4f}  {budget.elapsed_seconds:.1f}s\n")
