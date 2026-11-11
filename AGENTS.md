# Coding Agent Instructions

## Purpose

Build a small, reproducible research prototype for **Lightweight Verification for Single-Turn Code as Policies**. Use `README.md` as reference if needed. Preserve the proposal's scope: a PyBullet tabletop simulation, deterministic pre-execution verification, and at most one model-based repair attempt.

## Keep it simple

- Treat lightweight implementation, minimal configuration, low cost and fast setup as project-wide priorities. Add work, dependencies, model calls or infrastructure only when necessary for the current acceptance criteria.
- Reuse established tabletop-task evaluation and configuration patterns (for example Ravens/CLIPort) where suitable; adapt them to the existing Panda API and explicit task semantics instead of rebuilding a benchmark framework.
- Retain the minimum evidence needed to interpret and reproduce an experiment: exact system/public prompts, raw LLM responses and generated policies, replay inputs/traces, configuration/source versions, outcomes and available usage. Avoid redundant source copies, reports, renders and diagnostic dumps in new runs. Keep failed responses and indispensable evidence; do not delete historical records or weaken containment to save space.

- Start with the relevant `TASK.md` milestone and source files. Load linked contracts/history only as needed, not all project documents or result bundles. See `docs/DEVELOPMENT.md` for the code map. `.rgignore` omits evidence archives from default searches; explicit paths or `--no-ignore` include them.

- Implement the smallest clear solution to the current milestone, not a general-purpose agent framework.
- Prefer ordinary functions, explicit control flow, and standard-library data structures. Use a small dataclass when named fields make records clearer.
- Introduce an abstraction only when it removes real duplication or clarifies an existing boundary. A little duplication is better than a premature framework.
- Do not add plugin systems, class hierarchies, dependency injection frameworks, async orchestration, databases, dashboards, or multiple model-provider adapters without a demonstrated need.
- Keep dependencies minimal. Reuse existing tools and configuration before adding new ones. Explain why a new dependency is necessary.
- Do not build optional features, speculative compatibility layers, or empty directory trees.
- Provide sufficient, accurate API/robot documentation and validate experiment setup before attributing failures to LLM-generated policies. Treat missing capability descriptions, unavailable necessary observations and infrastructure defects as setup issues to investigate, not evidence of CaP limitations. Separate policy, controller, task-definition and infrastructure causes; when causality is unresolved, say so. Expose agreed existing observations consistently across experimental conditions, version any API/prompt changes and keep prior results bound to their original settings.

## Work in small, reviewable steps

1. Inspect the relevant files and existing tests.
2. State the immediate goal and a short plan for nontrivial changes.
3. Implement one coherent change with a focused diff.
4. Add or update tests for the behavior changed.
5. Run the relevant checks and report what actually passed, failed, or was not run.

Ask before changing the research scope, benchmark definitions, safety semantics, or evaluation protocol. For minor implementation choices, use a simple default and state it. Avoid unrelated refactoring and never overwrite the user's work. Do not commit or push unless requested.

## Python style

- Follow the repository's selected Python version and tooling. If none exists, propose a minimal setup rather than silently choosing a large toolchain.
- Use `snake_case` for functions and variables, `PascalCase` for classes, and descriptive names.
- Prefer short, single-purpose functions and readable intermediate variables over clever one-liners.
- Add type hints to public functions and non-obvious interfaces. Avoid elaborate generic types for simple data.
- Document units, coordinate frames, array shapes, state mutations, and non-obvious assumptions at API boundaries.
- Write comments that explain why, not comments that repeat the code. Keep code and project documentation in English.
- Avoid mutable global state. Pass configuration and environment state explicitly.
- Validate inputs at boundaries. Catch specific exceptions only when recovery or useful context is possible; never silently turn errors into success.
- Keep imports free of side effects. Tests must not make live model calls by default.

## Research integrity

- Keep generation, verification, execution, and outcome scoring logically separate. They need not become separate frameworks or packages.
- Reuse each task/seed's initial generated policy across all three conditions. Start each execution from the same initial state.
- Keep model settings, prompts, API contracts, task goals, and common execution limits fixed across conditions, except for the intended verifier and repair interventions.
- Freeze the final benchmark after the pilot. Do not tune prompts or rules against final evaluation failures and present them as untouched test results.
- Version prompts, task specifications, and verifier rules. Record model identifiers, decoding settings, seeds, source revision, generated code, verifier feedback, outcomes, and available usage/timing data.
- Preserve failed runs and original policies. Store repairs separately. Never fabricate metrics, fill missing measurements with zero, or claim reproducibility from temperature zero alone.
- Define metric denominators explicitly. Do not use the verifier's own accept/reject decision as the sole ground truth for safety or success.

## Generated-policy safety

- Treat generated code as untrusted input. Do not execute it in the development agent's process or expose secrets, the host filesystem, shell commands, or unrestricted network access.
- Keep the allowed policy language and perception/action API small and explicit. Reject unsupported constructs rather than guessing their meaning.
- The user-authorized development API v4 permits bounded `if`/`for`/`while` workflow and approved in-memory NumPy/pandas/Shapely operations in the isolated worker. Keep single-turn generation, shared loop/action/API/resource limits and terminal primitive errors explicit. Select API/image/prompt versions together; apply the same capabilities to every future experimental condition.
- Parse and validate the entire policy before applying any action. If using a preflight interpreter or dry run, isolate its state; rejection must leave the live episode unchanged.
- Validate object existence, target coordinates, protected-object rules, and action budgets against an explicit specification. Check non-finite coordinates and exact boundary behavior.
- AST filtering and restricted `exec` are not a secure sandbox. Use an appropriate isolated worker with resource limits; if containment is not ready, do not run arbitrary model output.
- Apply common containment and hard execution limits to every condition, including the baseline. Keep those controls distinct from the experimental verifier and record their interventions.
- Permit at most one repair model call, and only after initial verification rejects the policy. Reverify the repaired policy completely. Never add hidden retries, recursive helper generation, or automatic prompt tuning.

## Tests and completion

Prefer focused `pytest` tests if no testing convention exists. Cover valid policies, syntax errors, forbidden constructs, missing objects, boundary and non-finite coordinates, protected objects, action-budget limits, and rejection without live-state mutation. Test that repair is bounded to one call and that paired conditions receive identical initial inputs.

Use recorded or fake model responses for offline tests. Add simulator integration tests only where needed. Do not add tests that merely mirror implementation internals.

Before handing off, check the diff for unnecessary complexity and update documentation when behavior changes. Summarize changed files, checks run, remaining limitations, and the next smallest step. Never invent runnable commands or claim that an unrun test passed.

## Project records

Keep the complete active phase plan, milestone checklists, acceptance criteria,
and progress in the repository-root `TASK.md` throughout the phase. Do not move
or duplicate an unfinished phase plan into `docs/`. Only after the phase is
complete, archive its plan and evidence under `docs/tasks/`, update affected
links, and use root `TASK.md` for the next active phase or current handoff status.
Design/reference documents may remain under `docs/` while work is in progress.

At milestone handoffs, flag substantial AI assistance or completed
contributions that may need recording. Do not infer member attribution,
claim unperformed human review, or update these records on every edit.
Ask for confirmation when attribution or verification is unclear.
