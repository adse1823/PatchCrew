# Findings

> Fill this in after each stage.

## Stage 1 — Single-agent baseline

| Metric | Tune set | Held-out set |
|--------|----------|--------------|
| Pass rate | — | — |
| Avg cost / task | — | — |
| Avg steps / task | — | — |
| Avg wall time / task | — | — |

## Stage 2 — Orchestration experiments

Each row is one variant vs. the Stage 1 baseline on the tune set.
A variant is kept only if it beats baseline on pass rate without
unacceptable cost or latency increase.

| Variant | Pass Δ | Cost Δ | Latency Δ | Keep? | Notes |
|---------|--------|--------|-----------|-------|-------|
| Explorer→fixer | — | — | — | — | — |
| Repro-first | — | — | — | — | — |
| Parallel (N=3) | — | — | — | — | — |
| Reviewer gate | — | — | — | — | — |

## Stage 3 — LangGraph port

| Dimension | Hand-rolled | LangGraph |
|-----------|-------------|-----------|
| Pass rate | — | — |
| LOC | — | — |
| Debuggability notes | — | — |
