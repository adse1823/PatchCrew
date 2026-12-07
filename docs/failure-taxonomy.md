# Failure Taxonomy

> Fill this in after Stage 1 baseline runs.

For each failure class, record:
- **Name** — short label used in the Stage 2 hypothesis table
- **Frequency** — how often it appeared in baseline runs (N tasks × 3 runs)
- **Description** — what went wrong
- **Example task** — which task(s) showed this most clearly
- **Hypothesis** — what orchestration change might address it

---

## Classes (to be filled)

| Class | Freq | Description | Example | Hypothesis |
|-------|------|-------------|---------|------------|
| context-overflow | — | Agent ran out of context before finishing | — | Explorer→fixer split |
| wrong-localization | — | Agent found the wrong file/function | — | Explorer→fixer split |
| plausible-but-wrong | — | Patch compiled and ran but failed hidden tests | — | Reviewer gate |
| loop | — | Agent kept retrying the same (failing) edit | — | Step limit + reviewer |
| gave-up | — | Agent declared done before fixing anything | — | Reproduction-test agent |
| variance | — | Same task passed sometimes, failed others | — | Parallel attempts |
