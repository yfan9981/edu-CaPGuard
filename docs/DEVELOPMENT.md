# Development guide

Read [TASK.md's current handoff](../TASK.md#current-handoff), then the relevant code/tests.

## Code map

| Path | Responsibility |
| --- | --- |
| `prompts/render_candidate_v17.py` | Dynamic system prompt assembly and offline materialization |
| `softwares/primitives/registry.api19.json` | Public primitive signatures and descriptions |
| `softwares/verifier/policy_v2.py` | Current common rules, generation messages and version bindings |
| `softwares/verifier/code_checks_v2.py` | Whole-source, argument and bounded planning verification |
| `softwares/verifier/rehearsal.py` | Isolated pre-execution physical rehearsal |
| `softwares/verifier/runner_v2.py` | Paired A/B/C routing and one reject-only repair |
| `softwares/verifier/scoring_v3.py` | Independent system intent, safety and goal scoring |
| `softwares/verifier/replay_v2.py` | Saved evidence and historical binding validation |
| `experiments/run_robot_all_tasks.py` | Reviewed official30 batch, frozen sources and call ledger |
| `experiments/run_qwen_api_tasks.py` | Qwen Flash API entry using the same current batch |
| `experiments/runtime.py` | Shared project root and pinned-worker preflight |
| `experiments/run_a_only.py` | One reviewed-task A diagnostic; one generation/execution, no B/C or repair |
| `experiments/run_paired_trials.py`, `run_formal_trials_new.py` | Paired repetitions and two-provider comparison |
| `cap_agents/`, `containers/workflow/` | Common contained execution and model transport |
| `simulate_lab/`, `hardwares/`, `softwares/primitives/` | Observations, scenes and trusted robot control |

## Current experiment versions

Approved 2026-11-16: select generation v17/API19 with one-attempt geometry-aware
`grasp(id)` and retained primitive-owned libraries/color conversion, with contract
v18 / repair v10 / feedback v7 and tabletop-v10 (10 mm spacing /
5 mm position tolerance).
The prior v7 controller retains 3 mm spacing for historical replay.
Paid experiments require explicit user authorization; the selected repair probes
below were authorized separately and do not authorize additional full batches.

Superseded resources and old contract/repair redirects are under `archived/`.
Both DeepSeek and Qwen API batches use this current stack; API18 and earlier generation
is disabled by default, and runtime source capture prunes archive directories.

The current selection and retired-entry-point guards pass focused basic checks.
Default maintenance uses current source and synthetic fixtures, without reading
prior tasks or run data. Larger regression/replay work requires a concrete need.

| Component | Current selection |
| --- | --- |
| Contract | [v18](../softwares/verifier/CONTRACT_V18.md) |
| Generation | [v17](../prompts/candidate_lightweight_v17.txt), numeric 31, API19 |
| Primitive descriptions | [Registry API19 v1](../softwares/primitives/registry.api19.json) |
| Repair | [v10](../softwares/verifier/repair_prompt.v10.txt), one after initial reject |
| Repair feedback / requirements | source-diagnostics-v7 / evidence-directed-repair-v3 |
| Verifier / rules | `lightweight-verifier-v8` / `lightweight-rules-v5` |
| Setup / geometry / controller | `lightweight-setup-v4` / `lightweight-geometry-v3` / tabletop-v10 |
| Primary scoring / runner / batch | task-checks-v3 / runner-v8 / batch-v8 |
| Protocol / task pack | initial-reject-only-v1 / reviewed pack v5, 14 action + 16 abstain |
| DeepSeek sampling | deepseek-flash / temperature 0.7 / 2048 output tokens / 60 s timeout |

Safety definitions, deterministic checking logic, containment, physical goals
and repair eligibility are unchanged. Controller changes can change observed
trajectories and physical verdicts; do not transfer old outcomes to v10. No A
execution result, private label or standing human hint enters repair.
Reverify the full repair; only accept permits B/C dispatch. Missing evidence
stays unmeasured. See [primitive API review](PRIMITIVE_API.md) for signatures,
library ownership, budget accounting and remaining physical limitations.
Current remote calls pass no model seed.

Verifier v8 checks a narrow class of contradicted zero-action refusals after the
isolated root policy exits normally. Complete missing/ambiguous/color-mismatch
claim templates are matched only to explicit public IDs with unique observed
matches and no unresolved request conflict. Other refusals remain outside this
check. Feedback v6 places failure_focus before source and public geometry. It retains
bounded failed-helper arguments/errors, labelled static access candidates, and the
earliest safety witness's action, phase, contact link and measured limits. Components
and orientation come from existing public observations. Feedback v5's repair_brief
is preserved for saved replay. Direct object-in-region
lookup patterns and literal refusal sites are labelled source diagnostics; copied
preflight call matches are candidate sites, not measured runtime locations. The one
repair must pass the full check again. Neither request resolution nor a refusal
contradiction proves physical feasibility. Saved v11/v6/v2 and v12/v7/v3 bindings
are retained, as is v13's repair-v7/feedback-v4/requirements-v2 binding. The optional "found" suffix and "not found or invalid color" are
covered; protected-object compound claims remain excluded.

Repair v10 targets the first reachable error and all affected call sites. An
unchanged failing grasp expansion is not fixed by later transport edits. It does
not prescribe lowering after no contact or invent a TCP-to-pad calibration.
Check actual approach/close/lift arguments, not merely computed variables.
The registered-task primary denominator is unchanged. New overviews report
secondary repair acceptance, recovery among repaired B failures, and preservation
among repaired B successes, each with explicit numerator/denominator and unknown
rate when the denominator is zero. Acceptance is not physical recovery.

The authorized eight-case DeepSeek development probe accepted 2/8 repairs and
recovered 1/7 original B failures; the already correct ambiguity stop was preserved.
This is selected, failure-informed evidence. Original 30-task results are unchanged.
Bottle grasp and full-body forbidden-column cases remain unresolved. A fixed neck
grasp/lift succeeded, but its subsequent original transfer exceeded 5-degree tilt;
the repair revision did not change the grasp/controller. The subsequent motion revision below is separate. Evidence stays under the authorized
`runs/all_tasks_trial/20261116_api19_single30/repair_diagnosis/` scope.

Past Qwen repair/refusal probes and the local-model entry are archived. Historical
source-bound replay remains supported; current entry points use the API providers above.

Generation compares dynamic rendering with the materialized system text. After
an approved template/registry edit, regenerate using
`uv run --frozen python -m prompts.render_candidate_v17 --write`.
Freeze the rendered prompt, template, registry, renderer, repair, contract, rules,
scorer, setup and pinned worker together; do not edit them during a run.

## One official30 paired development batch

Use `experiments.run_robot_all_tasks` only after separate experiment authorization.
It validates reviewed inputs before spending and records exact messages, policies,
repairs, sources, observations, independent outcomes, usage and timing. Historical
runs keep their original settings and are not relabelled as contract-v11 trials.

The [README commands](../README.md#current-experiment-commands) run DeepSeek or
Qwen Flash once over official30 using the current stack. Repetition/comparison
tools remain available for explicitly requested repeat studies; they are not the
single-round default. Common setup lives in `experiments/runtime.py`.

## Focused checks

The default suite excludes `archived/`. Legacy-only tests are archived; current
checks retain language/safety boundaries, rejection without live mutation, paired
inputs, one repair and evidence integrity. Tests use fake responses by default;
contained-policy checks remain opt-in.

```sh
uv run --frozen python -m pytest -q tests/test_prompt_v17.py tests/test_runtime_archive_boundary.py softwares/verifier/test_runner_v2.py softwares/verifier/test_replay_v2.py tests/test_robot_all_tasks.py
```

## Historical versions and evidence

Superseded standalone batch/router implementations, human-review diagnostics,
local Qwen and one-off repair probes are archived. The latest cleanup preserved
25 known active files under each component's `archived/cleanup_api19_20261116/`;
these modules are no longer available as active CLI entry points. Shared retired
function guards still reject before inputs or model calls. Old generation selection
is disabled by default; current entry points select API19 only. Shared modules still imported
by the current implementation remain active regardless of their filename version.

Old documents, prompts, contracts and tests live under their respective
`archived/` directories. The previous guide is
[DEVELOPMENT_V13_V8.md](archived/DEVELOPMENT_V13_V8.md). Existing run records were
not moved or rewritten in this cleanup. Historical replay retains saved hashes,
source bytes, old scores and repair protocols; it does not substitute new defaults.
Archive access still requires explicit scope authorization. Root TASK retains
the complete unfinished phase plan and current acceptance checklist.

## Lightweight common motion revision

API19/tabletop-v10 use one upper-cylinder bottle grasp attempt and quintic held-bottle timing.
All-link and carried-proxy forbidden-column checks run in a separate shadow, trying the direct
route and at most four workspace-edge detours. Checks are sampled, not continuous certificates;
failed bounded search does not prove task infeasibility. Controller stops are recorded as common
interventions for A/B/C, separate from experimental verifier/repair effects. No new dependencies.
Original API18/v9 records retain their versions. Passive O03/O05 sample telemetry remains
available when in-episode scoring is disabled, for independent outcome measurement.

Feedback v7 also retains measured release gap, observed AABB bottom, derived support
height and the preceding commanded move (not measured TCP). The release ceiling is
not a placement target. A one-call O05 development repair passed full verification
and independent primary checks; the earlier two-case smoke remains a separate failure
record. Fixed-code O05 max tilt was about 0.76 degrees; RB01 remained blocked by the
bounded path search. No broad model performance or task-impossibility claim is made.
