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

### D-13: ~~Benchmark blocked by empty API credits~~ — superseded by D-14
**Original decision:** Tasks 021–025 built and verified locally; full benchmark pending API credit top-up.
**Superseded:** Instead of topping up credits, switched to Ollama local inference (D-14). The Haiku cloud benchmark was never run; Ollama baseline on hard tasks (D-17) replaced it as the Stage 2 motivation.

---

---

## 2026-12-09 — Session 3 (Ollama integration + Stage 1 baseline)

### D-14: Added Ollama provider to llm.py
**Decision:** Added `PATCHCREW_PROVIDER=ollama` path using the `openai` package against Ollama's local API (`localhost:11434/v1`). Anthropic path unchanged.
**Reasoning:** User wants cost-free local inference for learning multi-agent orchestration and model experimentation.
**Hardware:** 15GB RAM, Intel Iris Xe — limits practical model size to 7B Q4 (~6GB).
**Model chosen:** `qwen2.5-coder:7b` — coding-specific, supports tool calling.

### D-15: JSON tool call fallback parser
**Decision:** `qwen2.5-coder:7b` does not use the OpenAI tool_calls API — it emits tool calls as JSON objects in plain text content. Added `_extract_json_tool_call()` with a brace-depth scanner to detect and parse these.
**Reasoning:** The model outputs `{"name": "...", "arguments": {...}}` as prose. Without the fallback, every step exits immediately with 0 tool calls.

### D-16: Reassigned tasks 001–015 to heldout split
**Decision:** Tasks 001–015 are now `split: heldout`. `--split tune` now runs only tasks 016–025 (10 hard tasks).
**Reasoning:** Tasks 001–015 are trivially easy — zero signal for Stage 2. Hard tasks (016–025) are where the local model fails.

### D-17: Stage 1 Ollama baseline — 0/7 passed on hard tasks
**Result:** `qwen2.5-coder:7b` fails all 7 tune-split tasks (016–023).
**Dominant failure mode:** Path confusion + no recovery. The model sees source files in the root from `list_dir(".")` but tries `tests/<file>.py`, gets an error, and exits instead of retrying. 0 edits made across all 7 tasks.
**Stage 2 target:** Add a structured two-step exploration (list root + list tests/) before any file reads, so the model has a complete map and can't confuse source vs test paths.

---

---

## 2026-12-09 — Session 3 continued (Stage 2 build + results)

### D-18: Stage 2 — pre-explored repo map injected into initial message
**Decision:** `stage2.py` runs `list_dir(".")` and `list_dir("tests/")` before the LLM loop starts and prepends both listings to the user message as a `=== REPO MAP ===` block. System prompt updated with explicit PATH RULES: source files are in root, test files are in `tests/`, never confuse them.
**Reasoning:** Stage 1 dominant failure was path confusion: model calls `list_dir(".")`, sees `min_stack.py`, then tries `read_file("tests/min_stack.py")` → error → gives up. Pre-exploration removes the need for the model to infer paths at all.
**Result:** Stage 2 scores 1/7 (14%) vs Stage 1 0/7 (0%). Edit attempts unlocked on 2 more tasks.

### D-20: CLI default agent changed from stage1 to stage2
**Decision:** `--agent` default in both `run` and `bench` subcommands changed from `stage1` to `stage2`.
**Reasoning:** Stage 2 strictly dominates stage 1 (1/7 vs 0/7, same budget). No reason to default to the weaker agent. Explicit `--agent stage1` still available for head-to-head comparison runs.

### D-19: Stage 2 failure taxonomy — three new failure modes
**After stage2 benchmark (tune split, qwen2.5-coder:7b, 1 repeat):**

| Task | Stage 1 | Stage 2 | Failure mode |
|------|---------|---------|--------------|
| 016-binary-search-boundary | FAIL, 0 edits | FAIL, 0 edits | No edit attempt — bug not diagnosed |
| 017-flatten-missing-extend | FAIL, 0 edits | **PASS** | Fixed correctly (`append` → `extend`) |
| 018-counter-shared-state | FAIL, 0 edits | FAIL, wrong edit | Edit placed `self.history = []` at class body level, not inside `__init__` |
| 019-top-words-wrong-sort | FAIL, 0 edits | FAIL, wrong edit | Edit broke `freq` into a list; `AttributeError: 'list'.items()` |
| 021-anagram-groups | FAIL, 0 edits | FAIL, 0 edits | No edit attempt — `sorted(set(word))` subtlety not caught |
| 022-min-stack-pop | FAIL, 0 edits | FAIL, 0 edits | No edit attempt — `<` vs `<=` not caught |
| 023-csv-quote-stripping | FAIL, 0 edits | FAIL, 0 edits | No edit attempt — quote stripping bug not diagnosed |

**Three failure modes for Stage 3 to target:**
1. **Wrong edit placement** (018): model identifies the right variable but places the fix at the wrong scope (class body vs `__init__`). Needs: verify by running tests after each edit attempt and iterating.
2. **Wrong edit logic** (019): model attempts a fix but introduces a new bug. Needs: same test-and-iterate loop.
3. **No edit attempt on subtle bugs** (021, 022, 023): model reads the file, produces commentary, but never calls `str_replace_edit`. Needs: stronger prompting to force a concrete edit attempt, or a re-read + retry loop.

### D-21: Stage 3 — automatic run_tests injection after every str_replace_edit
**Decision:** After any `str_replace_edit` in a turn where the model didn't also call `run_tests`, stage3 dispatches `run_tests` and injects the result as a synthetic assistant/user turn pair. This keeps the Anthropic message format valid (every tool_result has a matching tool_use id) while ensuring the model always sees whether its edit worked.
**Result:** Stage 3 scores 2/7 (29%) vs Stage 2 1/7 (14%). Task 022 (min-stack `< vs <=`) newly passed — the model iterated through the test failure to find the correct fix.

### D-22: Stage 3 failure taxonomy — two remaining failure classes
**After stage3 benchmark (tune split, qwen2.5-coder:7b, 1 repeat):**

| Task | Stage 1 | Stage 2 | Stage 3 | Failure class |
|------|---------|---------|---------|---------------|
| 016-binary-search | FAIL 0 edits | FAIL 0 edits | FAIL 0 edits | No edit attempt |
| 017-flatten | FAIL | PASS | PASS | — |
| 018-counter-shared-state | FAIL 0 edits | FAIL (crash) | FAIL (wrong fix, runs) | Wrong fix |
| 019-top-words | FAIL 0 edits | FAIL (crash) | FAIL (1/3 pass) | Wrong fix (partial) |
| 021-anagram | FAIL 0 edits | FAIL 0 edits | FAIL 0 edits | No edit attempt |
| 022-min-stack | FAIL 0 edits | FAIL 0 edits | PASS | Fixed via iteration |
| 023-csv-quotes | FAIL 0 edits | FAIL 0 edits | FAIL 0 edits | No edit attempt |

**Remaining failure classes:**
1. **No edit attempt** (016, 021, 023): model reads the file and stops without calling `str_replace_edit`. Root cause: visible tests pass with the buggy code, so the model sees no signal that anything is wrong. Needs: a prompt mechanism that forces the model to attempt a fix even when visible tests pass.
2. **Wrong fix** (018, 019): model attempts an edit but gets the logic wrong. Stage 3 catches crashes (018 no longer crashes) and partial fixes improve (019 goes from 0/3 to 1/3). Needs: deeper reasoning or more targeted hints.

### D-25: Auto re-read on failure — context growth tradeoff
**Decision:** Accept the context growth from auto re-read injections.
**Tradeoff:** Every failed edit adds two synthetic turns (test output + full file read). On multiple wrong attempts, context grows linearly. For a 7B model with limited context, later steps risk truncation or the model losing track of earlier turns.
**Why accepted:** Budget is 20 steps on small files (~30 lines). Context growth is bounded and acceptable at this scale. If we scale to larger repos or longer sessions, we'd cap retries or summarize earlier turns rather than keeping full history.

### D-23: Stage 4 — forced re-read after a failed edit
**Decision:** After auto-injecting a failed `run_tests` result, inject one more synthetic turn: a forced `read_file` on the file that was just edited. The model sees the current state of the code (post-edit) before it retries, not its stale memory of the original.
**Reasoning:** Stage 3's retry loop works but the model retries from memory. The file has changed — the model's mental picture is stale. Forcing a re-read gives it accurate ground truth before the next attempt.
**Implementation:** Track the last edited file path. After a failed auto-test, inject a synthetic `read_file(last_edited_path)` turn before the next LLM call.
**Result: Stage 4 scores 1/7 (14%) — REGRESSION from Stage 3's 2/7 (29%). Stage 4 is not an improvement.**
Two root causes:
1. **022 regression:** Non-deterministic — model took a different first-edit path this run. Stage 3's 022 pass had luck involved; stage 4's extra context confused the retry rather than helping.
2. **021 time budget exceeded:** Auto re-read loop fired on every failed attempt. Conversation grew until `BudgetExceeded: 708s elapsed` (limit 600s). The context growth problem identified in D-25 materialized.
**Conclusion:** Forced re-read adds context overhead faster than it adds useful signal for a 7B model. Stage 5 will be built on Stage 3, not Stage 4.

### D-26: Stage 4b — compact diff injection instead of full re-read
**Decision:** Replace Stage 4's full `read_file` injection with a unified diff (original → current) after each failed edit. Snapshot all source files at run start; compute diff with `difflib.unified_diff` after each failed edit (~5-10 lines vs 30+ for full re-read).
**Result:** Stage 4b scores 1/7 (14%) — same regression as Stage 4 but fixes the timeout. Task 021 completes in 45s vs Stage 4's 709s (BudgetExceeded). No new passes gained.
**Conclusion:** Diff injection solves context growth but cannot fix model knowledge gaps. The wrong-fix failures (018, 019) require understanding Python class scope and sort semantics that qwen2.5-coder:7b lacks regardless of feedback format. Single-agent ceiling reached at Stage 3 (2/7).

### D-27: Single-agent ceiling — Stage 3 is the best single-agent result
**Decision:** Accept Stage 3 (2/7, 29%) as the best achievable single-agent result with qwen2.5-coder:7b. Stage 4 and 4b both regress to 1/7. The variance between stages (022 passes in stage3, fails in stage4/4b) is non-deterministic — the model makes different first-edit choices each run.
**Remaining failures are two types:**
1. **Model knowledge gaps** (018, 019): class scope, sort tie-breaking — no orchestration fix possible
2. **No edit attempt** (016, 021, 023): visible tests pass with the bug — model sees no signal
**Next step:** Stage 5 multi-agent. Separating diagnosis from execution addresses the second failure class and may help with the first by giving a focused diagnoser agent more context to reason carefully.

### D-24: Stage 5 — multi-agent: Diagnoser + Fixer
**Decision (planned):** Split the single agent into two:
- **Diagnoser agent**: reads the repo, produces a structured diagnosis — which file, which line, what the bug is. Never edits.
- **Fixer agent**: receives only the diagnosis, makes the edit, runs tests. Never reads broadly.
**Reasoning:** Each agent has a narrower context and a single responsibility. The diagnoser can reason carefully without being distracted by editing mechanics. The fixer can focus on applying the fix correctly without re-exploring the whole repo.
**Why after Stage 4:** Stage 4 fixes wrong-fix failures first. Multi-agent adds orchestration complexity — only worth it once the single-agent loop is as strong as it can be.

### D-28: Stage 5 build — Diagnoser + Fixer multi-agent
**Decision:** Built `stage5.py` with two agents sharing one LLM instance and one Budget:
- **Diagnoser**: read-only tools (list_dir, read_file, grep). Pre-injects all source files from root as `=== SOURCE FILES ===` block so it never needs to guess paths. Outputs structured `FILE / BUG / FIX / OLD_STR / NEW_STR` diagnosis.
- **Fixer**: edit tools (read_file, grep, str_replace_edit, run_tests). Receives the diagnosis as initial context. Forced to call `read_file` before every `str_replace_edit` to verify exact text. Includes Stage 3 auto-test loop.
**Reasoning:** Source pre-injection removes the hallucination failure seen in early smoke tests (diagnoser was producing OLD_STR from memory, not from actual file). Forcing fixer to read_file before editing removes the malformed-JSON failure (fixer was guessing old_str rather than copy-pasting from actual file content).

### D-29: Stage 5 results — 1/7 (14%), one new pass, one regression
**Result:** Stage 5 scores 1/7 (14%) — same number as Stage 4b, but different tasks.

| Task | Stage 3 | Stage 4b | Stage 5 | Change |
|------|---------|----------|---------|--------|
| 016-binary-search-boundary | FAIL | FAIL | **PASS** | +1 diagnoser mandate worked |
| 017-flatten-missing-extend | PASS | PASS | **FAIL** | -1 regression, 742s wall |
| 018-counter-shared-state | FAIL | FAIL | FAIL | — |
| 019-top-words-wrong-sort | FAIL | FAIL | FAIL | — |
| 021-anagram-groups | FAIL | FAIL | FAIL | — (smoke test PASS, bench FAIL — non-det) |
| 022-min-stack-pop | PASS | FAIL | FAIL | — |
| 023-csv-quote-stripping | FAIL | FAIL | FAIL | — |

**Analysis of outcomes:**
1. **016 newly passes**: The diagnoser's explicit mandate — "find the bug even if visible tests pass" — worked exactly as designed. The binary search `<` vs `<=` boundary bug was diagnosed correctly and the fixer applied it cleanly.
2. **017 regression**: The diagnoser gave the fixer an incorrect diagnosis for flatten. The fixer applied it, broke the base case check (integers became iterable), and spent 742s failing to recover. Previously the single-agent loop fixed this in one shot from pure pattern recognition.
3. **021 non-determinism**: Smoke test passed (diagnoser correctly identified `sorted(set(word))` → `sorted(word)`), but the bench run produced a different, wrong diagnosis. Confirms that qwen2.5-coder:7b produces different outputs for the same prompt across runs.

**Root cause of regression on 017:** Multi-agent introduces a new failure mode — the fixer is now dependent on the diagnoser's quality. If the diagnoser hallucinates or makes a subtle error, the fixer applies the wrong fix with no access to the original exploration context. The single-agent loop would have caught its own wrong edit via auto-test; the multi-agent fixer applied the wrong diagnosis confidently.

**Conclusion:** Stage 5 solves the "no edit attempt" class (016 passes) but creates diagnoser-dependency fragility. Net result is no improvement over Stage 3 (2/7). The 7B model is too weak to reliably produce consistent structured diagnoses. Stage 3 (2/7) remains the best result on the tune split.

## Open questions / next session

- [x] Build `src/patchcrew/agents/stage2.py` — structured exploration at start, register in CLI
- [x] Run head-to-head: `patchcrew bench --split tune --agent stage1` vs `--agent stage2`
- [x] Build `src/patchcrew/agents/stage3.py` — test-and-iterate loop
- [x] Run head-to-head: stage2 vs stage3 on tune split
- [x] Fill `docs/findings.md` with real numbers from all three stages
- [x] Build `src/patchcrew/agents/stage4.py` — forced re-read after failed edit (regression)
- [x] Build `src/patchcrew/agents/stage4b.py` — compact diff injection (regression, no timeout)
- [x] Build `src/patchcrew/agents/stage5.py` — Diagnoser + Fixer multi-agent
- [x] Run tune split benchmark for all stages
- [ ] Run heldout split as final evaluation with best stage (stage3)
