# PatchCrew

*(placeholder name, rename freely)*

A learning project: build an agent that fixes bugs in Python repos, then orchestrate
several agents and **measure** which orchestration ideas actually help.

The agent gets a repo and an issue description. It explores the code with tools,
edits files, runs the tests, and produces a patch. A hidden test suite decides
whether the patch is correct. No LLM grading is involved.

## Why this project

The goal is to learn how to **build agents** and **orchestrate them**, in that order.

- Building an agent means the tool-use loop: call the model, execute tool calls,
  feed results back, repeat, and know when to stop. This is the foundation.
- Orchestrating agents means splitting work across several of them. That adds
  cost and complexity, so every addition has to earn its place against a
  single-agent baseline.

Bug fixing is a good domain for this because success is objective (tests pass or
they don't), the agent has to act in an environment rather than just read text,
and the failure modes are real: loops, wrong localization, plausible-but-wrong
patches, context overflow.

## Ground rules

1. **Build before borrowing.** Stages 1 and 2 use the Anthropic SDK directly, no
   agent framework. The framework (LangGraph) comes in Stage 3, after you know
   what it abstracts.
2. **Measure everything.** No orchestration idea is kept on intuition. It stays
   only if it beats the baseline on pass rate, cost or latency.
3. **Agents never touch real projects.** Every run happens in a throwaway copy of a
   task repo. Agents get a narrow tool set, never a free shell.
<!-- 4. **"It didn't help" is a valid result** and gets written up like any other. -->

## What one run looks like

1. The harness copies a task's buggy repo into a temp folder.
2. The agent gets the issue text and five tools: `list_dir`, `read_file`, `grep`,
   `str_replace_edit`, `run_tests`.
3. The agent loops: ask the model what to do, run the chosen tool, send the result
   back, repeat until it says it's done or hits a step, cost or time limit.
4. The harness captures the agent's changes as a patch, restores the test files,
   and runs the **hidden tests**.
5. Pass/fail, cost, steps and time are recorded. Every step is written to a JSONL
   trace so runs can be replayed.

## Stages

### Stage 0: Benchmark and harness (no agent yet)

Build the measuring stick first.

- ~15-20 hand-written tasks, each a small Python project with a seeded bug.
- Difficulty mix: one-line fixes, multi-file bugs, misleading errors, bugs where
  the visible tests are incomplete, and a few that need a new test.
- **Visible vs hidden tests.** The agent sees and can run the visible tests. The
  patch is scored on hidden tests, so "edit the tests until they pass" is not a
  winning strategy. Test files are also restored before scoring.
- A few tasks are marked **held-out** and never used while tuning, to catch
  overfitting to the benchmark.
- Harness sanity checks: a no-op agent must score 0% and each task's known-good
  patch must score 100%. This validates the harness itself.

### Stage 1: One agent, built by hand

- Tools: `list_dir`, `read_file`, `grep`, `str_replace_edit`, `run_tests`.
- The loop, with step, token/cost and wall-clock limits.
- Context management: truncating large reads, handling overflow.
- Tracing: a JSONL log of every step.
- After each benchmark run, classify the failures. This **failure taxonomy**
  decides what Stage 2 tries.
- Each task runs 3 times because agents are non-deterministic.

### Stage 2: Orchestration as experiments

Each idea is a hypothesis aimed at a failure class found in Stage 1.

| Variant | Targets |
|---|---|
| Explorer -> fixer split (explorer returns a summary, fixer starts with clean context) | context overflow, poor localization |
| Reproduction-test agent (writes a failing test before any fix) | wrong fixes |
| Parallel attempts (N independent fixers, keep the patch that passes) | variance |
| Reviewer gate (critic can reject a patch, with a retry cap) | plausible-but-wrong patches |

### Stage 3: LangGraph port

Rebuild the best configuration as a graph with typed state, conditional edges and
checkpointing. Compare code size, debuggability and behavior with the hand-rolled
version.

### Stage 4: Stretch

Human approval before a patch is applied, resuming a run from a checkpoint, and
exposing the tools through an MCP server.

## Metrics

- **Pass rate:** share of (task, run) pairs where the hidden tests pass.
- **Cost per task** (tokens converted to dollars) and **steps per task**.
- **Wall-clock time per task.**
- Reported separately for the tuning set and the held-out set.

## Folder structure

```
PatchCrew/
├── README.md
├── pyproject.toml
├── .env.example               # ANTHROPIC_API_KEY=..., PATCHCREW_MODEL=...
├── .gitignore                 # .env, bench/results/, __pycache__, venvs
│
├── src/patchcrew/
│   ├── llm.py                 # thin Anthropic client: retries, token + cost accounting
│   ├── budget.py              # step / cost / time limits
│   ├── tracing.py             # JSONL trace writer
│   ├── tools/
│   │   ├── base.py            # Tool schema, registry, path guard
│   │   ├── fs.py              # list_dir, read_file, grep, str_replace_edit
│   │   └── testing.py         # run_tests (fixed command, timeout)
│   ├── agent.py               # Stage 1 single-agent loop
│   ├── orchestration/         # Stage 2 variants
│   │   ├── explorer_fixer.py
│   │   ├── repro_first.py
│   │   ├── parallel.py
│   │   └── reviewer.py
│   ├── graph/                 # Stage 3 LangGraph port
│   └── cli.py                 # run one task / run the benchmark
│
├── bench/
│   ├── tasks/
│   │   └── 001-off-by-one/
│   │       ├── task.yaml      # id, issue text, difficulty, tags, split (tune|heldout)
│   │       ├── repo/          # the buggy project the agent sees
│   │       ├── hidden_tests/  # scoring tests, never shown to the agent
│   │       └── solution.patch # known-good fix, used by the oracle check
│   ├── harness/
│   │   ├── sandbox.py         # temp-dir copy, restore test files
│   │   ├── runner.py          # run agent on task(s), N repeats
│   │   └── scorer.py          # apply patch, run hidden tests, aggregate metrics
│   └── results/               # gitignored: one folder per run (traces + metrics)
│
├── tests/                     # unit tests for tools, harness, loop (mocked LLM)
└── docs/
    ├── failure-taxonomy.md    # filled in after Stage 1
    └── findings.md            # results table + conclusions per variant
```

Why it is laid out this way:

- `bench/` is separate from `src/` so the benchmark does not depend on the thing it
  judges. Agents can be swapped without touching tasks.
- Each task is a self-contained folder of data, so adding a task needs no code change.
- Tests use a fake LLM, so loop logic (limits, tool errors, stopping) can be tested
  deterministically and for free.
- Each orchestration variant is one file, which keeps the Stage 2 comparisons clean.

## Tech

Python 3.11+, the Anthropic SDK, pytest, PyYAML. LangGraph only in Stage 3, as an
optional extra. Everything runs on a laptop. The default model is a standard
Claude model, set through an environment variable so it is easy to change.

## Safety

- Agents work in a temp copy of the task repo and can only touch paths inside it.
- No arbitrary shell. `run_tests` runs one fixed command with a timeout.
- A temp dir is not a true sandbox, so the tool allow-list is the real protection.
  Docker isolation is a possible later upgrade.
- The API key lives in `.env` (gitignored), never in code or a loose text file.
- Hard cost cap per task and per benchmark run.

## Status

Planning. Nothing is built yet.

- [*] Stage 0: task format, harness, oracle and no-op checks, first batch of tasks
- [*] Stage 1: single agent, baseline numbers, failure taxonomy
- [ ] Stage 2: orchestration experiments and findings
- [ ] Stage 3: LangGraph port and comparison
- [ ] Stage 4: stretch goals
