# Findings

Model: `qwen2.5-coder:7b` via Ollama (local, zero cost)
Benchmark split: tune (tasks 016–023, 7 tasks)
Repeats: 1 per task per stage

---

## Summary — pass rate progression

| Stage | Pass rate | Key addition | New passes |
|-------|-----------|--------------|------------|
| Stage 1 | 0/7 (0%) | Baseline single-agent loop | — |
| Stage 2 | 1/7 (14%) | Pre-explored repo map | 017 |
| Stage 3 | 2/7 (29%) | Auto run_tests after every edit | 022 |
| Stage 4 | 1/7 (14%) | Auto re-read after failed edit | none (regression, timeout on 021) |
| Stage 4b | 1/7 (14%) | Diff injection instead of re-read | none (no timeout, still regression) |
| Stage 5 | 1/7 (14%) | Multi-agent: Diagnoser + Fixer | 016 (new); 017 regression |

---

## Per-task breakdown

| Task | Bug | S1 | S2 | S3 | S4b | S5 |
|------|-----|----|----|----|----|-----|
| 016-binary-search-boundary | `<` → `<=` in loop condition | FAIL | FAIL | FAIL | FAIL | **PASS** |
| 017-flatten-missing-extend | `append` → `extend` in recursion | FAIL | PASS | PASS | PASS | **FAIL** |
| 018-counter-shared-state | class-level `history=[]` shared across instances | FAIL | FAIL (crash) | FAIL (wrong fix) | FAIL | FAIL (NameError) |
| 019-top-words-wrong-sort | sorts by word instead of frequency | FAIL | FAIL (crash) | FAIL (1/3) | FAIL (1/3) | FAIL (1/3) |
| 021-anagram-groups | `sorted(set(word))` strips duplicate letters | FAIL | FAIL | FAIL | FAIL | FAIL (non-det) |
| 022-min-stack-pop | `<` → `<=` when tracking min | FAIL | FAIL | PASS | FAIL | FAIL |
| 023-csv-quote-stripping | quote chars appended to field content | FAIL | FAIL | FAIL | FAIL | FAIL |

---

## Failure taxonomy

### Stage 1 failure: Path confusion
Model calls `list_dir(".")`, sees `min_stack.py`, tries `read_file("tests/min_stack.py")` → error → gives up. Zero edits made across all 7 tasks.
**Fixed in Stage 2** by pre-injecting the repo map.

### Stage 2 failure: Wrong edit / no edit attempt
Path confusion gone. Two new modes:
- **Wrong edit** (018, 019): edit made but introduces new bug or syntax error
- **No edit attempt** (021, 022, 023): model reads file, visible tests pass, model thinks nothing is wrong

**Wrong edit** fixed in Stage 3 by auto-testing after every edit.
**No edit attempt** still open.

### Stage 3 failure: Stale mental model on retry
After a failed edit, model retries based on its memory of the original code — not the current state after the edit. Gets the fix wrong a second time.
**Target of Stage 4**: force a re-read of the edited file before retrying.

### Stage 4 / 4b failure: Context growth and model knowledge gaps
Forcing re-reads (Stage 4) or injecting diffs (Stage 4b) after failed edits does not help because:
- **018 (class scope), 019 (sort logic)**: The model lacks the Python knowledge to fix these regardless of feedback format. More context doesn't help when the model doesn't understand `self.history = []` at class level vs `__init__`.
- **Context overhead causes regressions**: Stage 4's forced re-read made 021 hit the 600s budget limit (708s actual). Stage 4b's diff injection solved the timeout but gained nothing.
- **Non-determinism**: 022 passed in Stage 3 (model chose the right first edit), failed in Stage 4/4b (different first edit). Pass/fail on `<` vs `<=` is luck-dependent at this model size.

**Conclusion**: Single-agent ceiling is Stage 3 (2/7). Remaining failures split into model knowledge gaps (018, 019) and no-edit-attempt bugs (016, 021, 023).

### Stage 5 failure: Diagnoser dependency and cross-run non-determinism
Multi-agent (Diagnoser + Fixer) solved the "no edit attempt" class for 016 (new PASS) but introduced a new failure mode:
- **017 regression (742s)**: Diagnoser gave fixer an incorrect diagnosis. Single-agent loop would have self-corrected via auto-test; fixer had no exploration context to recover from a bad diagnosis.
- **021 non-determinism**: Smoke test passed (diagnoser correctly identified `sorted(set(word))` → `sorted(word)`). Bench run produced a different wrong diagnosis. qwen2.5-coder:7b gives different outputs for the same prompt across runs at temperature > 0.
- **018 NameError**: Diagnoser told fixer to add `self.history = []` at class body level (outside any method). Same knowledge gap as Stage 2, now propagated as a confident wrong diagnosis.

**Net result**: Stage 5 gains 016, loses 017 — still 1/7 (14%), no improvement over Stage 4b.
**Best result remains Stage 3 (2/7, 29%).**

---

## Timing (approximate, local hardware)

| Stage | Avg wall time / task |
|-------|---------------------|
| Stage 1 | ~20s (fails fast — 1-2 steps) |
| Stage 2 | ~45s (reads correct file, more steps) |
| Stage 3 | ~55s (edit + auto test + retry) |
| Stage 4b | ~41s (compact diff, no timeout issue) |
| Stage 5 | ~174s avg (diagnoser pass adds ~30-40s; 017 outlier at 742s) |

---

## Held-out split

Not yet run. Best agent is Stage 3 (2/7 on tune split).

```
patchcrew bench --split heldout --agent stage3 --repeats 1 --json-out results/final-heldout.json
```
