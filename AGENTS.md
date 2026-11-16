# Coding Agent Instructions

Build **Lightweight Verification for Single-Turn Code as Policies**: a small PyBullet tabletop prototype, deterministic pre-execution verification, and at most one model-based repair.

## Load context selectively

- Do not search, list, open or indirectly load any `runs` directory by default,
  including through tests/scripts. Access requires explicit user authorization
  for the specific run/scope. A requested new experiment permits inspection of
  its own new outputs only, not other historical runs. Use current source and
  synthetic fixtures instead; do not request run access merely for extra context.
- Never search, list, open or indirectly load contents under any directory named `archived`, at any depth, unless the user explicitly authorizes that scope. This includes subagents, explicit paths, `--no-ignore`, source snapshots and tests/scripts that read archives. Do not request archive access merely for extra context; continue with current files whenever possible.
- Default: read only `TASK.md`'s **Current handoff** (`sed -n '1,30p' TASK.md`), then the relevant source/tests. For a small edit unrelated to the phase, start directly with its files.
- Locate further sections with `rg -n '^##|^###' TASK.md docs/DEVELOPMENT.md`; read only the matching milestone or code-map section. Open contracts when the changed behavior depends on them. Links are references, not a required reading list; do not recursively expand them.
- Do not routinely load README, the full TASK log, design/history/review documents or run bundles. `.rgignore` excludes evidence archives; explicit paths or `--no-ignore` are only for needed, authorized records and never override the archived-directory rule. Avoid broad searches that return whole documents, traces or copied source trees.

## Implementation

- Prefer the smallest change meeting current acceptance criteria: ordinary functions, explicit control flow, standard-library data and small dataclasses. Reuse tabletop evaluation/configuration patterns where suitable, adapted to Panda and explicit task semantics.
- For small edits, inspect only directly relevant files and run one focused basic
  check by default. Expand review/tests only for a concrete failure or dependency;
  honor requests for basic verification without extra historical/compatibility work.
- Keep setup, configuration, dependencies, model calls and artifacts minimal. Reuse existing tools; explain necessary additions. Add abstractions only for real duplication/boundaries; avoid speculative features, frameworks, providers, infrastructure and unrelated refactoring.
- Inspect relevant files/tests; state a short plan for nontrivial work; make one coherent diff; update behavioral tests; run focused checks. Never overwrite user work or commit/push without instruction.
- Ask before changing research scope, benchmark definitions, safety semantics or evaluation protocol. Use and state simple defaults for minor choices.
- Every new actual/paid experiment must use the latest approved contract, rules, prompt, setup and primary scorer together. On revision, archive superseded resources and update the run entry, tests, reports and TASK handoff together. Never silently fall back to legacy settings; retain historical replay and raw run bindings.
- Follow repository Python/tooling. Use descriptive snake_case/PascalCase names, short functions, public/non-obvious type hints and English documentation. Document units, frames, shapes, mutations and assumptions at API boundaries. Explain why in comments.
- Pass state/configuration explicitly; avoid mutable globals and import side effects. Validate inputs; catch specific exceptions only for useful context/recovery, never to disguise failure. Tests must not call live models by default.

## Research integrity

- Separate generation, verification, execution and independent scoring. Reuse each task/seed's initial policy and initial state across A/B/C. Fix model settings, prompts, API/image versions, goals and common limits except for the intended verifier/repair interventions; version adopted changes and preserve historical bindings.
- Validate setup and document necessary robot capabilities/observations before attributing failures to policies. Distinguish policy, controller, task-definition and infrastructure causes; unresolved causality stays unresolved. Expose agreed observations/capabilities equally across conditions.
- Freeze the final benchmark after the pilot. Never tune prompts/rules against final failures and present the results as untouched evaluation. Define metric denominators; verifier decisions alone are not safety/success ground truth.
- Retain exact system/public prompts, raw responses, original policies, separate repairs, replay inputs/traces, configuration/source/rule versions, model/settings/seeds, feedback, outcomes and available usage/timing. Preserve failures; do not delete historical records or weaken containment to save space. Avoid redundant new copies/reports/renders/dumps. Never fabricate metrics, replace missing measurements with zero or infer reproducibility from temperature zero.

## Generated-policy safety

- Generated code is untrusted: never execute it in the development agent's process or expose secrets, host filesystem, shell or unrestricted network. Use a resource-limited isolated worker; AST filtering/restricted exec are not a sandbox. Do not run arbitrary output without containment.
- Keep the policy language/API explicit; reject unsupported constructs. The authorized API v4 development baseline permits bounded if/for/while and approved in-memory NumPy/pandas/Shapely operations in isolation. Select API/image/prompt versions together; keep single-turn generation, shared loop/action/API/resource limits and terminal primitive errors explicit across conditions.
- Parse/validate the whole policy before any action. Isolate preflight/dry-run state; rejection must leave the live episode unchanged. Check object existence, coordinate shape/finiteness/exact boundaries, protected-object rules and action budgets against the explicit specification.
- Apply identical common containment/hard limits to every condition, including A. Record their interventions separately from the experimental verifier.
- Permit one repair call at most, only after initial verifier rejection; reverify the entire repair. No hidden retries, recursive helper generation or automatic prompt tuning.

## Checks and project records

- Use focused pytest tests and fake/recorded responses. Cover valid/invalid syntax, forbidden constructs, missing/protected objects, boundary/non-finite coordinates, budgets, rejection without live mutation, one-call repair and identical paired inputs. Add simulator checks only when needed; avoid tests mirroring internals.
- Review the diff for complexity and update changed behavior's documentation. Report changed files, actual checks/results, limitations and next smallest step; never invent runnable commands or claim unrun checks passed.
- Keep the complete active phase plan, checklists, acceptance criteria and progress in root `TASK.md`, with a short current handoff at its top. Do not move/duplicate an unfinished phase into docs. Only after completion archive it under `docs/tasks/`, update links and use root TASK for the next phase/handoff; design references may remain in docs.
- At milestone handoffs flag substantial AI assistance/contributions for recording. Do not infer member attribution or human review, or update attribution records on every edit; ask when attribution/verification is unclear.
