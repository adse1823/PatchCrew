"""
Stage 5 agent: multi-agent Diagnoser + Fixer.

Two agents coordinated by a single orchestrator:

  Diagnoser — read-only tools (read_file, grep, list_dir).
    Mandate: find the bug and output a structured diagnosis. Never edits.
    Output: structured text with FILE, BUG, FIX, OLD_STR, NEW_STR.

  Fixer — edit tools (str_replace_edit, run_tests, read_file).
    Mandate: apply the diagnosis. Includes Stage 3 auto-test loop.
    Input: the Diagnoser's structured diagnosis as the initial message.

Both agents share the same budget. The diagnoser typically uses 2-4 steps,
leaving the rest for the fixer.

Why this helps:
  - No-edit-attempt tasks (016, 021, 023): diagnoser has an explicit mandate to
    find the bug — it cannot stop just because visible tests pass.
  - Wrong-fix tasks (018, 019): a focused diagnoser reasoning only about diagnosis
    (not also juggling execution) should produce more accurate old_str/new_str.
"""
from pathlib import Path
from typing import Any

from ..budget import Budget, BudgetExceeded
from ..llm import LLM
from ..tools.base import PathGuardError
from ..tools import fs, testing
from ..tracing import NullTracer

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

DIAGNOSER_SYSTEM = """\
You are the Diagnoser, the first agent in a two-agent bug-fixing pipeline.

Your ONLY job is to read the code, find the bug described in the issue, and output \
a structured diagnosis.  You do NOT fix the code — a separate Fixer agent will do that.

IMPORTANT — PATH RULES
  Source files live directly in the repo root: e.g. "anagram.py", "counter.py".
  Test files live under tests/: e.g. "tests/test_anagram.py".
  NEVER try to read a source file from tests/ — they are not there.
  The repo map in the issue shows exact filenames — use those names exactly.

TOOLS AVAILABLE (read-only — you cannot edit)
  list_dir(path)                       — list directory contents
  read_file(path, start_line, end_line) — read a file
  grep(pattern, path)                  — regex search in file or directory

STRATEGY
  1. The repo map is already shown in the issue — read the source file listed there.
     Source files are in the root (e.g. "anagram.py"), NOT in tests/.
  2. Read the file carefully and identify the exact line(s) causing the bug.
  3. Use grep if you need to find a definition or trace a value.
  4. Once you are confident, output your diagnosis in EXACTLY this format and stop:

FILE: <filename>
BUG: <one sentence explaining what is wrong and why>
FIX: <one sentence explaining what the correct fix is>
OLD_STR: <the exact substring to replace — must appear exactly once in the file>
NEW_STR: <the replacement string>

RULES
  - Do NOT call str_replace_edit — you do not have that tool.
  - Do NOT run tests — you do not have that tool.
  - Output the structured diagnosis in plain text, not in a code block.
  - OLD_STR must be an exact copy of text from the file — no paraphrasing.
  - If the fix requires adding code (e.g. a new __init__ method), OLD_STR should
    include enough surrounding context to be unique.
"""

FIXER_SYSTEM = """\
You are the Fixer, the second agent in a two-agent bug-fixing pipeline.

A Diagnoser has already read the code and identified the bug.  Your job is to \
apply the fix and verify it.

TOOLS AVAILABLE
  read_file(path, start_line, end_line) — read a file (use if you need to verify)
  grep(pattern, path)                  — regex search
  str_replace_edit(path, old_str, new_str) — replace an exact substring (must be unique)
  run_tests()                          — run pytest on tests/

STRATEGY
  1. Read the diagnosis carefully — it tells you FILE, BUG, FIX, OLD_STR, NEW_STR.
  2. ALWAYS call read_file on the FILE listed in the diagnosis before editing.
     Verify that OLD_STR appears exactly in the file content you read.
     If it differs, use the exact text from the file for your str_replace_edit.
  3. Apply str_replace_edit using the verified OLD_STR and the NEW_STR from the diagnosis.
  3. run_tests is called automatically after every edit.
  4. If tests pass — stop immediately and return a one-line summary.
  5. If tests fail — the diagnosis may have been slightly off.  read_file the source,
     understand what is still wrong, and apply a corrected str_replace_edit.

STOPPING RULE
  Once run_tests shows all tests passing, do NOT call any more tools.  Return a brief \
plain-text summary of the fix and stop.
"""

# ---------------------------------------------------------------------------
# Tool schemas
# ---------------------------------------------------------------------------

_READ_ONLY_TOOLS: list[dict] = [
    {
        "name": "list_dir",
        "description": "List files and subdirectories in a directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path relative to the sandbox root."},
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
]

_EDIT_TOOLS: list[dict] = [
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

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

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
        "=== REPO MAP ===\n"
        f"Root (.):\n{root_listing}\n\n"
        f"Tests (tests/):\n{tests_listing}\n"
        "=== END REPO MAP ===\n"
    )


def _read_sources(work_dir: Path) -> str:
    """Read all Python source files in the root and inline them as context."""
    parts = ["=== SOURCE FILES (read these carefully before diagnosing) ===\n"]
    for f in sorted(work_dir.glob("*.py")):
        try:
            content = f.read_text(encoding="utf-8")
            parts.append(f"--- {f.name} ---\n{content}\n")
        except Exception:
            pass
    parts.append("=== END SOURCE FILES ===\n")
    return "\n".join(parts)

# ---------------------------------------------------------------------------
# Diagnoser agent
# ---------------------------------------------------------------------------

def _run_diagnoser(
    work_dir: Path,
    repo_map: str,
    issue: str,
    llm: LLM,
    budget: Budget,
    tracer,
) -> str:
    """
    Run the read-only Diagnoser agent.
    Returns the diagnosis text from the agent's final message.
    """
    print("[diagnoser] starting")
    tracer.event("diagnoser_start")

    sources = _read_sources(work_dir)
    initial_message = f"{repo_map}\n{sources}\n{issue}"
    messages: list[dict] = [{"role": "user", "content": initial_message}]

    diagnosis = "(no diagnosis produced)"
    while True:
        budget.check()

        print(f"  [diag step {budget.steps + 1}] ", end="", flush=True)
        resp = llm.chat(messages, system=DIAGNOSER_SYSTEM, tools=_READ_ONLY_TOOLS)
        budget.record_step()
        budget.record_cost(resp.cost_usd)
        print(f"{resp.input_tokens}+{resp.output_tokens} tok")

        tracer.event("diagnoser_llm", stop_reason=resp.stop_reason,
                     input_tokens=resp.input_tokens, output_tokens=resp.output_tokens)

        assistant_content: list[dict] = []
        tool_uses = []
        final_text = ""

        for block in resp.message.content:
            if block.type == "text":
                assistant_content.append({"type": "text", "text": block.text})
                final_text = block.text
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
            if final_text.strip():
                diagnosis = final_text.strip()
            tracer.event("diagnoser_done", diagnosis=diagnosis[:300])
            break

        tool_results: list[dict] = []
        for tu in tool_uses:
            print(f"    -> {_fmt_call(tu.name, tu.input)}")
            tracer.event("tool_call", agent="diagnoser", name=tu.name, input=tu.input)
            result_text = _dispatch(tu.name, tu.input, work_dir)
            print(f"    <- {_fmt_result(result_text)}")
            tracer.event("tool_result", agent="diagnoser", name=tu.name, result=result_text[:800])
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tu.id,
                "content": result_text,
            })

        messages.append({"role": "user", "content": tool_results})

    print(f"[diagnoser] done — diagnosis:\n{diagnosis[:400]}\n")
    return diagnosis

# ---------------------------------------------------------------------------
# Fixer agent
# ---------------------------------------------------------------------------

def _run_fixer(
    work_dir: Path,
    repo_map: str,
    diagnosis: str,
    llm: LLM,
    budget: Budget,
    tracer,
) -> None:
    """
    Run the Fixer agent using the Diagnoser's output as the starting context.
    Includes Stage 3's auto run_tests loop.
    """
    print("[fixer] starting")
    tracer.event("fixer_start", diagnosis=diagnosis[:300])

    initial_message = (
        f"{repo_map}\n"
        f"=== DIAGNOSIS FROM DIAGNOSER ===\n{diagnosis}\n=== END DIAGNOSIS ===\n\n"
        "Apply the fix described above."
    )
    messages: list[dict] = [{"role": "user", "content": initial_message}]

    _auto_counter = 0
    last_resp = None

    while True:
        budget.check()

        print(f"  [fixer step {budget.steps + 1}] ", end="", flush=True)
        resp = llm.chat(messages, system=FIXER_SYSTEM, tools=_EDIT_TOOLS)
        last_resp = resp
        budget.record_step()
        budget.record_cost(resp.cost_usd)
        print(f"{resp.input_tokens}+{resp.output_tokens} tok")

        tracer.event("fixer_llm", stop_reason=resp.stop_reason,
                     input_tokens=resp.input_tokens, output_tokens=resp.output_tokens)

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
            tracer.event("fixer_done", reason=resp.stop_reason or "no_tool_calls")
            break

        tool_results: list[dict] = []
        made_edit = False
        already_ran_tests = False

        for tu in tool_uses:
            print(f"    -> {_fmt_call(tu.name, tu.input)}")
            tracer.event("tool_call", agent="fixer", name=tu.name, input=tu.input)
            result_text = _dispatch(tu.name, tu.input, work_dir)
            print(f"    <- {_fmt_result(result_text)}")
            tracer.event("tool_result", agent="fixer", name=tu.name, result=result_text[:800])
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tu.id,
                "content": result_text,
            })
            if tu.name == "str_replace_edit":
                made_edit = True
            if tu.name == "run_tests":
                already_ran_tests = True

        messages.append({"role": "user", "content": tool_results})

        # Auto run_tests after every edit (Stage 3 behaviour)
        if made_edit and not already_ran_tests:
            _auto_counter += 1
            auto_id = f"auto_run_tests_{_auto_counter}"
            print(f"    [auto] run_tests()")
            tracer.event("tool_call", agent="fixer", name="run_tests", input={}, auto=True)
            test_result = _dispatch("run_tests", {}, work_dir)
            print(f"    <- {_fmt_result(test_result)}")
            tracer.event("tool_result", agent="fixer", name="run_tests",
                         result=test_result[:800], auto=True)

            messages.append({
                "role": "assistant",
                "content": [{"type": "tool_use", "id": auto_id, "name": "run_tests", "input": {}}],
            })
            messages.append({
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": auto_id, "content": test_result}],
            })

    if last_resp:
        for block in last_resp.message.content:
            if block.type == "text" and block.text.strip():
                print(f"\n[fixer says] {block.text.strip()[:400]}")
                break

# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def run(
    work_dir: Path,
    issue: str,
    budget: Budget | None = None,
    tracer=None,
) -> None:
    """
    Run the Stage 5 multi-agent bug-fixing pipeline.

    Phase 1 — Diagnoser: read-only exploration, produces structured diagnosis.
    Phase 2 — Fixer: applies the fix from the diagnosis, verifies with tests.
    Both agents share the same LLM instance and Budget.
    """
    if budget is None:
        budget = Budget()
    if tracer is None:
        tracer = NullTracer()

    llm = LLM()
    repo_map = _build_repo_map(work_dir)

    tracer.event("agent_start", issue=issue[:200], model=llm.model, stage="stage5")
    print(f"[stage5] model={llm.model}  max_steps={budget.max_steps}  "
          f"max_cost=${budget.max_cost_usd:.2f}  max_time={budget.max_seconds:.0f}s")
    print(f"[stage5] repo map: {len(repo_map)} chars")

    # Phase 1: Diagnosis
    diagnosis = _run_diagnoser(work_dir, repo_map, issue, llm, budget, tracer)

    # Phase 2: Fix
    _run_fixer(work_dir, repo_map, diagnosis, llm, budget, tracer)

    print(f"[done] {budget.steps} steps  ${budget.cost_usd:.4f}  {budget.elapsed_seconds:.1f}s\n")
