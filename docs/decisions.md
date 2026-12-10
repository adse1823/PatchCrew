# Decision Log

Each entry records a decision made, the reasoning behind it, and any alternatives rejected.

---

## 2026-12-06 — Session 1 (Stage 0 + Stage 1)

### D-01: Benchmark uses visible + hidden test split
**Decision:** Each task has `tests/` (visible, run during the agent loop) and `hidden_tests/` (injected only at scoring time).
**Reasoning:** Forces the agent to fix the actual bug rather than overfit to test cases. The agent can run `pytest tests/` but never sees the hidden tests.
**Alternative rejected:** Single test suite — would let the agent just make all tests pass without understanding the bug.

### D-02: Sandbox copies `repo/` into a temp dir per run
**Decision:** `task_sandbox()` copies `task_dir/repo/` into a fresh `tempfile.TemporaryDirectory`, git-inits it, and deletes it on exit.
**Reasoning:** Guarantees isolation between runs — a failed or partial fix can never bleed into the next run.
**Alternative rejected:** Running the agent in-place on the task directory — would corrupt the benchmark on failure.

### D-03: Per-stage agent modules in `agents/`
**Decision:** Each stage lives in `src/patchcrew/agents/stageN.py`. `agent.py` is a thin redirect to `stage1`. CLI has an `--agent` flag backed by an `_AGENTS` registry.
**Reasoning:** Keeps stage implementations isolated and comparable. Plugging in a new stage doesn't touch existing code.
**Alternative rejected:** Flags/modes inside a single agent file — would make comparison messy and history hard to read.

### D-04: Budget has three axes: steps, cost, seconds
**Decision:** `Budget` enforces `max_steps` (LLM calls), `max_cost_usd`, and `max_seconds`. Exceeding any raises `BudgetExceeded`.
**Reasoning:** Steps catches infinite loops; cost prevents runaway spend; seconds prevents hangs on tool calls.

### D-05: JSONL tracing written outside the sandbox
**Decision:** Trace files are written to `results/traces/` in the project root, not inside the temp sandbox.
**Reasoning:** The sandbox is deleted on exit — anything written inside it is lost. Traces must survive cleanup.

### D-06: `guard_path` blocks path traversal
**Decision:** Every file tool call runs `guard_path()` which resolves the path and checks `relative_to(work_dir)`.
**Reasoning:** The agent constructs tool arguments from LLM output — must prevent `../../` escaping the sandbox.

---

## 2026-12-07 — Session 2 (Benchmark tuning)

### D-07: Added 5 harder tasks (016–020) to original 15
**Decision:** Extended benchmark from 15 to 20 tasks with harder bugs: off-by-one loop condition, missing `extend` in recursion, class-level shared state, wrong sort key (multi-file), wrong exception type.
**Reasoning:** Original 15 tasks were all solved 100% by Claude Sonnet 4.6 — no failures to analyze.
**Outcome:** Still 100% pass rate with Sonnet. Issue descriptions were still too diagnostic.

### D-08: Rewrote issue descriptions for tasks 016–020 to be symptom-only
**Decision:** Removed hints that pointed directly at the fix location (e.g., "raised in the except block", "word_freq.py works correctly").
**Reasoning:** Real bug reports describe symptoms, not root causes. The agent should have to diagnose, not just execute an instruction.
**Rule:** Descriptions should say what goes wrong, never where in the code or which file is innocent.

### D-09: Switched model to `claude-haiku-4-5-20251001` via `PATCHCREW_MODEL` env var
**Decision:** Set `PATCHCREW_MODEL=claude-haiku-4-5-20251001` in `.env` to use a weaker/cheaper model.
**Reasoning:** Sonnet passes everything trivially. Haiku is weaker and should produce genuine failures needed to motivate Stage 2 orchestration variants.
**Outcome:** Still 100% pass rate with Haiku on 20 tasks. Root cause identified — see D-10.

### D-10: Root cause of 100% pass rate — task complexity, not description quality
**Decision (diagnosis):** All existing bugs are single one-line fixes in files under ~30 lines. The agent loop is effectively: read file → spot bug → patch → done. Even Haiku can do this in one shot. Vague descriptions don't help because once the code is visible the bug is obvious.
**Implication:** Need bugs that require iteration — where the first read doesn't reveal the fix, or where a naive fix is wrong.

### D-11: Added 5 genuinely hard tasks (021–025) targeting iteration-resistant bugs
**Decision:** Designed 5 new tasks where reading the code once is not enough to find the correct fix:

| Task | Bug | Why it's hard |
|------|-----|---------------|
| 021-anagram-groups | `sorted(set(word))` strips duplicate letters | Visible tests use only unique-letter words; set semantics non-obvious |
| 022-min-stack-pop | `val < min_stack[-1]` should be `<=` | Only breaks when pushing the same minimum twice; `<` vs `<=` looks correct |
| 023-csv-quote-stripping | Parser appends `"` chars to field content | Visible tests never use quoted fields; easy to miss the `current.append(char)` line |
| 024-sort-mutates-input | `.sort()` mutates caller's list | Visible tests only check return value, not side-effect on input |
| 025-tax-wrong-precision | `round(..., 0)` in `calculator.py` (multi-file) | Agent may look at `formatter.py` first; visible tests use round numbers only |

**splits:** 021–023 are `tune`, 024–025 are `heldout`.

### D-12: Task directory structure requires `repo/` subdirectory
**Decision:** Source files and `tests/` must live inside `task_dir/repo/`. The sandbox copies only `repo/` into the temp work dir.
**Reasoning:** Keeps hidden tests, solution, and metadata outside the agent's reach. The agent only ever sees what's in `repo/`.
**Required files in repo/:** source `.py` files, `tests/`, `conftest.py` (adds repo root to `sys.path`).

### D-13: Benchmark blocked by empty API credits — not yet run on tasks 021–025
**Decision:** Tasks 021–025 are built and verified locally (visible tests pass with buggy code, hidden tests fail). Full benchmark run is pending API credit top-up.
**Next step:** Add credits at `console.anthropic.com`, then run:
```
patchcrew bench --repeats 1 --json-out results/haiku-hard-tasks.json
```
Expected outcome: some failures on tasks 021–025, which will populate `docs/failure-taxonomy.md` and motivate Stage 2 design.

---

## Open questions / next session

- [ ] Run benchmark on all 25 tasks with Haiku after topping up credits
- [ ] Identify which tasks fail and classify failure modes into `failure-taxonomy.md`
- [ ] Design Stage 2 agent targeting the most common failure class
- [ ] Build `src/patchcrew/agents/stage2.py` and register it in `cli.py`
- [ ] Run head-to-head: `patchcrew bench --agent stage1` vs `patchcrew bench --agent stage2`
- [ ] Fill `docs/findings.md` with real numbers
