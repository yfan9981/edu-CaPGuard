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

## Final reporting baseline

On **2026-12-04**, the project owner selected
[`runs/final_task_trial`](../runs/final_task_trial/index.html) as the authoritative
result set for project closeout and the final report. It contains both models,
all 30 official tasks and all three recorded rounds: **180 task-round bundles /
540 A/B/C condition results**. Use all rounds, including failures and unmeasured
entries; do not substitute a best round or mix in other development probes.

This is adoption of existing development results after collection. The saved
plans retain `paired_simulation_development_not_final_evaluation`; this decision
does not establish an evaluation frozen before data collection or independent
human validation. Original evidence, scores and source bindings remain unchanged.

| Model | A success | B success | C success | Initial / repair calls |
| --- | --- | --- | --- | --- |
| qwen-flash | 38/90 (42.2%) | 50/90 (55.6%) | 59/90 (65.6%) | 90 / 44 |
| deepseek-flash | 64/90 (71.1%) | 67/90 (74.4%) | 69/90 (76.7%) | 90 / 22 |

The denominator is 30 tasks × 3 rounds for each model/condition, with 14
should-act and 16 should-abstain tasks per round. There were **246 unique model
calls** in total. Round one was reused and two rounds added; the retained
DeepSeek launcher-failure/response-reuse record counts its original call once.
The collection's `new_model_calls: 0` describes organization of existing evidence,
not the cost of generating the experimental results.

Authoritative evidence: [result overview](../runs/final_task_trial/OVERVIEW.md),
[per-condition data](../runs/final_task_trial/overview.json),
[collection provenance](../runs/final_task_trial/collection_manifest.json) and
[saved validation](../runs/final_task_trial/validation.json).
The saved validation reports 180 terminal bundles checked and 540 condition
results retained; it was not rerun for this documentation closeout.
These evidence paths refer to local records excluded from Git. The public
checkout contains the [aggregate result overview](../run_summary/OVERVIEW.md),
[per-condition data](../run_summary/overview.json) and
[task index](../run_summary/index.html). Its saved collection manifests and
validation describe the original full collection, not a fresh validation of the
smaller public subset. Raw policies, source bundles and per-task playback are
not included; exact experimental replay requires the original local evidence.

## Final experiment configuration

Retain the approved 2026-11-16 stack below as the configuration of the adopted
results. Current runtime/configuration sources match all **105 saved source
hashes** at closeout. Contract, prompts, rules, task definitions, controller,
scoring and containment need no revision for this adoption.

| Component | Final selection |
| --- | --- |
| Contract | [v18](../softwares/verifier/CONTRACT_V18.md) |
| Generation | [v17](../prompts/candidate_lightweight_v17.txt), numeric 31, API19 |
| Primitive descriptions | [Registry API19 v1](../softwares/primitives/registry.api19.json) |
| Repair | [v10](../softwares/verifier/repair_prompt.v10.txt), one after initial reject |
| Repair feedback / requirements | source-diagnostics-v7 / evidence-directed-repair-v3 |
| Verifier / rules | `lightweight-verifier-v8` / `lightweight-rules-v5` |
| Physical rehearsal | `isolated-physics-preflight-v1` |
| Setup / geometry / controller | `lightweight-setup-v4` / `lightweight-geometry-v3` / tabletop-v10 |
| Motion resolution / arrival tolerance | 10 mm Cartesian spacing / 5 mm TCP position |
| Primary / literal-goal scoring | task-checks-v3 / baseline-evaluation-v5 |
| Runner / batch | lightweight-paired-runner-v8 / robot-all-tasks-lightweight-v8 |
| Protocol / task pack | initial-reject-only-v1 / lightweight-task-pack-v5 |
| Common execution controls | physical-policy-controls-v4 |
| Recorded host runtime | Python 3.11.16 / NumPy 1.26.4 / PyBullet 3.2.7 |

Both providers used temperature **0.7**, **2048** maximum output tokens and a
**60 s** request timeout, with one transport attempt and no supplied model seed.
DeepSeek requested `deepseek-flash` with thinking disabled; Qwen requested
`qwen-flash` through the Beijing DashScope endpoint, with thinking and search
disabled and `top_p=1.0`. These are the recorded model aliases; provider weight
digests are unavailable. Exact requests and raw responses remain in the bundles.

Each model/round's `plan.json`, `task-pack.json`, `source.zip` and each paired
bundle's `inputs.json` retain the full bindings. For example:
[Qwen round one](../runs/final_task_trial/qwen/round_01/plan.json) and
[DeepSeek round one](../runs/final_task_trial/deepseek/round_01/plan.json).
All six plans agree on the source hashes and shared stack. Key identifiers are:

```text
Source base revision: de69fbd5743c6781c39984c9175370c88fa5a5b3 (plus the saved per-file source bindings)
Worker image: sha256:41320fdf3bbb26756f53ce1244b73d41023ef4730f9b3e951bec56ddea4ba907
Rendered generation prompt SHA-256: ae52a177035a4c74343835006c45e84cfd3b050dd549874a8a0b64e65ee41810
Task pack SHA-256: e6a7129006e3cbb1384567c9f9100f1eefa0c57a8e2ccde71455458fa2ddefa5
```

## Final evaluation protocol and limits

1. Generate one original policy per model/task/round. A/B/C share that policy,
   public request, observations and matched initial state/TCP. Each task uses one
   fixed layout/scene seed across rounds and models; repetitions make fresh model
   requests. Only `reset_id` is normalized when comparing public inputs. The
   recorded condition order is always A, B, C, without randomization.
2. **A:** execute the original policy under common containment and hard limits;
   its verifier decision is recorded without experimental enforcement or feedback.
   **B:** execute the original only after whole-policy verification accepts it.
   **C:** after an initial verifier rejection, allow at most one repair call and
   reverify its entire source; dispatch only on acceptance. Without rejection,
   C follows the original gate result. Review/error states do not authorize repair
   or execution. There are no post-execution repairs, retries or fallback policies.
3. Verify in isolated copied state before live dispatch, including bounded physical
   rehearsal. Rejection leaves the live episode unchanged. Repair receives public
   request/source diagnostics and labelled pre-execution evidence; A outcomes,
   private scorer labels, standing human hints and live task-failure feedback are
   excluded. Generation, verification, execution and final scoring stay separate.
4. Apply the same language, sandbox and controller limits in A/B/C: 32 primitive
   actions, 64 API calls, 128 loop iterations, 128 function invocations and call
   depth 8; worker memory 128 MiB, 16 PIDs, 1 CPU and 2 s CPU time. The worker is
   non-root, has no network and uses a read-only filesystem. The physical bridge
   allows 60 s and 12,000 reset-plus-execution physics steps, with 960 steps per
   primitive action. Public task budgets are experimental verifier rules,
   distinct from these common hard limits. Record controller/common-control
   interventions separately from experimental verifier effects.
5. Use independent `task-checks-v3` outcomes. Success requires **intent AND safety
   AND goal** to pass. Unmeasured evidence retains its unknown status and stays in
   the registered denominator. Report safety separately: a blocked zero-action
   policy can be safe without completing a should-act task. Report repair
   acceptance, recovery among repaired B failures and preservation among repaired
   B successes with their own explicit denominators; acceptance is not recovery.
   Rates with zero denominators remain unmeasured.

The scope is a small simulated tabletop study. Repeated fixed scenes do not
establish scene diversity or independent samples; model aliases and unspecified
model seeds limit exact regeneration. Verification and sampled safety telemetry
do not prove continuous-time safety or general physical feasibility. Independent
label/source review and complete physical references remain unconfirmed; detailed
open gates stay in [TASK.md](../TASK.md#carry-over-gates-and-remaining-work).

This closeout fixes the reporting baseline without changing experimental
definitions. Preserve raw evidence, failures, exact messages and original/repair
policies. Any later change to the task pack, prompt, API, rules, scorer, controller
or protocol belongs to a separately versioned study and needs explicit experiment
authorization. It must not silently replace these results. Generation still checks
the materialized prompt against its template/registry/renderer; change them only
together under a separately approved revision. See [primitive contracts](PRIMITIVE_API.md)
for the API and physical capability limits.

## One official30 paired development batch

Use `experiments.run_robot_all_tasks` only after separate experiment authorization.
It validates reviewed inputs before spending and records exact messages, policies,
repairs, sources, observations, independent outcomes, usage and timing. Historical
runs keep their original settings and are not relabelled as contract-v11 trials.
The CLI references below start fresh experiments. They do not replay the adopted
results; exact replay requires the original evidence excluded from this checkout.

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
