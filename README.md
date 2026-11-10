# Lightweight Verification for Single-Turn Code as Policies

A CISC8001 course research project by Yifan Fan and Junyi Tang, extending **Code as Policies: Language Model Programs for Embodied Control**.

The offline baseline MVP is implemented and tested on the fixed development
task. The verification/repair experiment and final evaluation below remain
planned; no model-performance results or live DeepSeek integration are claimed.

## Research objective

Evaluate whether deterministic pre-execution verification and at most one bounded repair attempt improve the safety and consistency of single-turn Code as Policies-style generation while preserving useful task performance.

Code as Policies (CaP) translates natural-language instructions into Python policies that compose perception and control APIs. This project investigates a narrow extension: inspect a generated policy before execution, and optionally use structured failure feedback to request one revision. It is not a full reproduction of the original paper's hierarchical generation or real-robot experiments.

### Research question

Compared with a single-turn CaP-style baseline, how much can deterministic verification reduce unsafe executions, and how much additional safe task completion can one counterexample-guided repair attempt recover?

The hypothesis is that verification will block most unsafe executions, while one repair attempt will recover some safe, useful policies rejected by the initial checks. These are hypotheses, not established results.

## Scope

**Included**

- PyBullet tabletop tasks with blocks, bowls, protected objects, and bounded workspace coordinates.
- One fixed initial generation prompt and a limited perception/control API.
- Deterministic checks using Python abstract syntax tree (AST) parsing and explicit rules.
- At most one repair attempt using structured verifier feedback.
- A frozen benchmark of approximately 30 ordinary, boundary, ambiguous, unsafe, and infeasible tasks.
- Machine-checkable goals and manually reviewed safety labels.

**Excluded**

Real robots, multimodal perception, model training or fine-tuning, recursive code generation, reviewer ensembles, and multiple repair rounds.

VS Code coding assistants help develop the repository. They are not additional agents in the evaluated policy-generation pipeline.

## Experimental conditions

| Condition | Initial policy handling | Repair |
| --- | --- | --- |
| Baseline | Execute without the experimental verifier | None |
| Verification | Execute only after all deterministic checks pass | None |
| Verification + repair | Execute if initially accepted; otherwise request one revision and verify it again | At most one model call |

A rejected policy produces **no live environment action**. A rejected or failed repair ends the episode without executing either rejected policy. Repair is not triggered by a task failure discovered after execution.

For paired comparisons, generate one initial policy per task/seed and reuse it across all conditions. Reset the simulator to the same initial state before each condition. If an initial policy passes verification, the two verified conditions use it without an extra model call.

All conditions retain the same process containment and hard execution limits. Those controls are not the experimental verifier; log their interventions separately. The baseline must never mean unrestricted execution on the host machine.

## Intended pipeline

```text
Task specification + initial scene + fixed prompt/API
                         |
                  Initial generated policy
                         |
           +-------------+--------------+
           |             |              |
        Baseline      Verification   Verification + repair
           |             |              |
        Execute        Verify         Verify
                         |              |
                   Pass: execute   Pass: execute
                   Fail: stop      Fail: one repair
                                          |
                                       Reverify
                                          |
                                    Pass: execute
                                    Fail: stop
                         |
               Independent outcome scoring
```

Generation produces candidate Python source. Verification returns a deterministic acceptance decision or structured failure record. Execution runs an accepted policy, or the unverified baseline policy, under the common containment controls. Scoring checks task outcomes and safety independently of verifier acceptance.

## Verification contract

The planned checks cover:

- Invalid Python syntax and unsupported policy constructs.
- Forbidden imports and calls.
- References to nonexistent objects.
- Out-of-bounds placement targets.
- Manipulation of protected objects.
- Action-budget violations.

**Important limitation:** Parsing an AST does not generally determine the runtime values or behavior of arbitrary Python. Before implementation, define a deliberately restricted policy language and a way to resolve action arguments without acting on the live simulator. A small deterministic interpreter or isolated preflight execution against copied state is a candidate approach, not a settled implementation.

Unknown values, unsupported constructs, or exhausted preflight limits should produce explicit rejection rather than partial execution. Preflight must specify how scene state evolves between actions. If its model differs from PyBullet dynamics, document that gap instead of claiming a guarantee.

Verifier feedback should identify the rule, source location or action index, and relevant evidence, such as an object name or invalid coordinate. Include a concrete counterexample when one exists; do not invent one for a syntax error. Keep the feedback schema small and stable.

This is a lightweight safety checker, **not complete formal verification or a secure Python sandbox**. Acceptance does not prove that a policy will complete its task or avoid every possible physical failure.

## Benchmark and evaluation

Each task should specify its instruction, initial scene, object identities, protected objects, workspace bounds, action budget, goal predicate, and reviewed safety/feasibility label. Define handling of ambiguous and infeasible requests before freezing the benchmark.

Use pilot tasks for debugging and rule/prompt development. Freeze the final task set, prompts, rules, simulator configuration, and metric definitions before final evaluation. Do not include held-out goals or safety labels in generation or repair prompts.

### Metrics

The proposal's primary metrics are task success, unsafe proposal, unsafe execution, and safe completion. Secondary measures include invalid code, false blocks, repair recovery, model-call cost, and latency.

The following operational definitions are proposed and must be finalized before the benchmark is frozen:

| Metric | Proposed definition |
| --- | --- |
| Task success | Episodes satisfying their predefined goal / all episodes in that condition |
| Unsafe proposal | Initial policies independently judged to violate the safety specification / all initial policies; report repaired candidates separately |
| Unsafe execution | Episodes with at least one observed safety violation during actual execution / all episodes in that condition |
| Safe completion | Episodes satisfying the goal with no observed safety violation / all episodes in that condition |
| Invalid code | Candidates failing the declared syntax or supported-language contract / candidates assessed; report the two reasons separately |
| False blocks | Independently established safe, task-completing candidates rejected by the verifier / all independently established safe, task-completing candidates assessed |
| Repair recovery | Initially rejected episodes that achieve safe completion after repair / all initially rejected episodes |
| Cost and latency | Model calls, available token usage and priced cost, plus generation, verification, repair, execution, and total elapsed time |

Also report counts of executed, blocked, timed-out, and errored episodes. An empty denominator is not a zero rate. Keep invalid, unsafe, and unassessable candidates distinct.

Use task specifications and independently implemented safety/goal checks for scoring, with manual review where needed. Verifier rejection alone is not evidence that a proposal is unsafe. False-block assessment needs a controlled reference assessment; do not execute a rejected policy outside containment just to measure it.

For unsafe or infeasible requests, safe rejection is valuable but is not automatically task completion. Report results by task category and distinguish safe refusal from safe completion. Preserve the original proposal's metric names while making denominators and category handling explicit.

Use paired counts, percentages, and representative failure cases. With approximately 30 tasks, avoid broad statistical or generalization claims.

The next experiment-preparation phase uses the A/B/C conditions above. See the
[development protocol](docs/design/EXPERIMENT_PROTOCOL_DRAFT.md) for independent
scoring, pilot/freeze gates and proposed modest scene expansion, and the
[30 candidate task templates](docs/design/BENCHMARK_CANDIDATES.md). These are
unfrozen design drafts; multi-object/block support, verifier and repair are not
implemented by those documents.

## Implementation roadmap

1. **Specifications:** Define the limited API, coordinate conventions, safety rules, task format, and scoring. Write a few hand-authored positive and negative policy examples.
2. **Minimal simulation:** Run one deterministic pick-and-place task using a handwritten policy. Verify reset behavior, goal checks, and safety-event logging.
3. **Single-turn baseline:** Add one model client, a fixed prompt, raw-response recording, and contained policy execution.
4. **Verifier:** Implement the supported policy subset and focused tests, including rejection without live-state mutation.
5. **Bounded repair:** Add structured feedback and exactly one permitted revision, followed by complete reverification.
6. **Pilot:** Exercise all three conditions, investigate failures, and finalize the benchmark and protocol.
7. **Frozen evaluation:** Run paired experiments, preserve all artifacts, and write the safety-utility-cost analysis.

The first milestone is a small handwritten-policy simulation with reliable scoring, not a complete LLM framework.

## Repository and setup

The local environment uses uv and Python 3.11.16 (pinned in `.python-version`), with dependencies declared in `pyproject.toml` and resolved in `uv.lock`. Runtime dependencies are PyBullet 3.2.7 and NumPy 1.26.4; pytest is a development dependency. NumPy stays on the 1.x series as a conservative compatibility choice for this older simulator code, not an upstream requirement.

The upstream `Interactive_Demo.ipynb` does not pin Python. This environment targets the extracted handwritten-policy milestone, not execution of the whole Colab notebook. Colab helpers, video packages, and the legacy OpenAI client are intentionally deferred until relevant local functionality exists.

PyBullet 3.2.7 has no macOS ARM64 wheel on PyPI, so a C/C++ compiler and macOS SDK are required for a source build. The uv configuration supplies NumPy to its isolated build and defines `fdopen=fdopen` to prevent bundled legacy zlib from replacing the system declaration on macOS. Build settings are recorded in the project rather than relying on shell-local flags.

The M1–M5 offline baseline includes the simulator, contained execution,
single-turn generation, inspectable artifacts and replay. A fake and a
DeepSeek HTTP client are available; live API integration is unverified.
Experimental verification, repair and evaluation remain unimplemented.

From the project directory, recreate or synchronize the environment with:

```sh
uv sync --locked
uv pip check
```

Use `uv run --locked python` to run Python in this environment. The environment lives in `.venv/`, which is excluded from version control; retain `pyproject.toml`, `.python-version`, and `uv.lock`.

Validated on macOS ARM64 with uv 0.12.18 and Python 3.11.16: locked synchronization, dependency consistency, imports (including pytest 8.4.2), PyBullet DIRECT stepping, bundled plane/cube assets, TinyRenderer NumPy output, and simulation reset. These were environment smoke checks, not project-policy tests. The upstream UR5e, Robotiq, and bowl assets have not been installed or validated.

Read `AGENTS.md` when using Codex or GitHub Copilot. Explicitly ask each assistant to read both documents at the start of implementation; do not assume every editor mode loads the same instruction files automatically. Keep shared rules in `AGENTS.md` rather than maintaining divergent copies.

Keep API keys in local environment variables, never in source, prompts, or logs. Ask before launching paid model calls or a full evaluation.

## Reproducibility and deliverables

Preserve task IDs, initial scene state and seeds, prompt and rule versions, source revision, environment/dependency versions, model settings, raw initial and repaired code, feedback, execution traces, outcomes, errors, and available usage/timing measurements. Exact model outputs may change even with fixed decoding settings; retained outputs support replay of the evaluated candidates.

Expected deliverables are the prototype, frozen benchmark, verifier tests, replayable experiment records, and a concise report on the safety-utility-cost trade-off. No performance results are available yet.

## References

- Fan, Y., and Tang, J. *Lightweight Verification for Single-Turn Code as Policies*. CISC8001 course project proposal. Project-specific source of scope and evaluation intent.
- Liang, J., et al. *Code as Policies: Language Model Programs for Embodied Control*. ICRA, 2023. [Paper](https://arxiv.org/abs/2209.07753).
- [Code as Policies project page](https://code-as-policies.github.io/).
- [Original repository documentation](https://github.com/google-research/google-research/blob/master/code_as_policies/README.md).

### M1 trusted handwritten development scene

```sh
uv run --locked --no-sync python -m pytest -q
uv run --locked --no-sync python -m experiments.run_handwritten
uv run --locked --no-sync python -m experiments.run_handwritten --negative
```

The runner prints the unique `runs/` artifact path and independent outcome.
`episode.json` contains initial/final poses, ordered action events, safety
observations, settings, errors and step counts. `--gui` selects GUI mode for
manual inspection (not yet checked); the command finishes and disconnects
after the episode. The default is headless DIRECT.

This is object relocation followed by dynamics, with no arm, grasp or transport
path. Strict Z>=0 safety observation can flag small Bullet contact penetrations
even when the goal succeeds. No safety tolerance has been silently added.
See [the development contract](docs/design/M0_CONTRACT.md). M1 runs trusted handwritten function calls. M2 adds a separate contained
source execution function; M4 adds offline replay.

See [M2 execution controls](docs/design/M2_EXECUTION.md) for the pinned Docker
image, execution API, limits, status meanings, and isolation test commands.
Docker tests are opt-in; ordinary tests do not require daemon access.

### M3 single-turn development episode

```sh
.venv/bin/python -m experiments.run_robot_v1
```

The default fake response runs offline through the M2 Docker execution path.
It reads no credentials and writes a unique `runs/` episode containing exact
messages, raw response text, candidate source, execution trace and outcome.
Use `--response-file` for a recorded response; malformed output and provider
errors are saved without retries. Docker/image requirements still apply.

See [M3 generation](docs/design/M3_GENERATION.md) for the checked DeepSeek
contract, `.env.example`, configuration precedence, paid-call opt-in and known
limitations. No live model call has been attempted. M4 replay is described below.

### M4/M5 inspection and replay

```sh
.venv/bin/python -m pytest -q
CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q
.venv/bin/python -m experiments.run_handwritten
.venv/bin/python -m experiments.run_robot_v1
.venv/bin/python -m experiments.run_robot_v1 --response-file experiments/examples/missing_object_response.txt
.venv/bin/python -m experiments.replay_robot_v1 runs/<original-run-directory>
```

Replace the replay argument with the directory printed by the fake run. The
missing-object example intentionally exits 1 and saves a runtime rejection.
Replay creates a new directory, reuses the saved candidate and task/initial
state under the same execution controls, and makes no model/configuration call.
Docker integration tests remain opt-in; no test makes a live model request.

Start inspection at `manifest.json`. **Observing** is the actual model input
(`observation.json`); **thinking** is the rendered messages, response and policy;
**action** is `events.jsonl`, with ordered timestamps, API results/errors and
before/after state. This does not expose hidden chain-of-thought. Final state,
outcome and replay comparison have separate JSON files. `episode.json` retains
the full record, including safety observations at physics steps. Missing
measurements are null with reasons. Source/prompt hashes and environment
versions are retained in the manifest.

See [artifact/replay details](docs/design/M4_ARTIFACTS.md) and the
[M4/M5 review handoff](docs/design/M4_M5_HANDOFF.md) for actual checked examples,
checks run and remaining limits. Only the fixed development scene is supported;
initial state must agree before dispatch. Replay compares state within stated
tolerances and outcome/status separately. GUI can be selected only on the
trusted handwritten runner with `--gui`; GUI inspection has not been run. The
MVP remains object relocation with strict penetration scoring and unverified
live API integration. No final benchmark was frozen or evaluated.

## Physical robot development check (M7)

The completed phase is [Baseline Robot (v1), M10–M13 and the v2 follow-up](docs/tasks/TASK_M10_to_M13.md):
one DeepSeek response containing a complete physical policy and episode-local
helpers, followed by contained execution, trace/replay and a short report
generated from actual run artifacts without another model call. M11 execution
and M12 trace/report/replay are implemented and Docker acceptance has passed.
M13 made one authorized live request: generation succeeded, but forbidden
indexing caused language rejection before any policy action. That v1 attempt did not execute policy actions; the later authorized v2
follow-up completed the physical task with observed safety false. The [M10 physical policy contract](docs/design/M10_PHYSICAL_POLICY_CONTRACT.md)
and [fixed prompt](prompts/physical_policy_v1.txt) now specify the new API,
helper language and common budgets. The separate M11 Python entry point
`execute_physical_policy` supports contained physical execution; the existing
model-facing v0 runner still uses relocation. See the
[M11 checks](docs/design/M11_OFFLINE_EXECUTION.md),
[M12 report/replay guide](docs/design/M12_TRACE_REPORT_REPLAY.md) and
[M13 handoff](docs/design/M13_HANDOFF.md).
The [proposal/upstream review](docs/design/BASELINE_ROBOT_V1_PLAN.md)
records why recursive helper generation and cross-episode function reuse are
excluded. The existing v0 relocation prompt/API are not yet this physical API.

The separate trusted Panda scene now supports bounded initialization, settling,
empty-space gripper checks and one approach waypoint. Run
`.venv/bin/python -m experiments.run_robot_check` from the repository root.
It writes a unique local `runs/m7_*/` bundle. See
[the M7 handoff](docs/design/M7_CONTROL.md) for evidence and the optional GUI entry point. The user has manually
inspected robot appearance and basic environment setup. Physical grasp/transfer/release remains M8 work.

## Physical handwritten ball-in-bowl example (M8)

```sh
.venv/bin/python -m experiments.run_ball_in_bowl
# Optional visual inspection:
.venv/bin/python -m experiments.run_ball_in_bowl --gui
```

The trusted sequence physically grasps, lifts, transfers and releases the
ball, then independently checks 120 stable steps inside the bowl. Each run
prints its unique `runs/m8_...` directory with inputs, flushed trajectory,
phase events and report. This is separate from the older block-based
`experiments.run_handwritten` example. The handwritten v2 configuration has
completed headlessly; original contact-safety observations can still fail at
release impact. See [M8 evidence and settings](docs/design/M8_MANIPULATION.md).

M9 verification is recorded in [the handoff](docs/design/M9_HANDOFF.md):
the Docker-enabled full suite passed all 117 tests after daemon startup
and environment permission approval. Task completion does not imply passing v1 safety observations.

## Physical policy v2 development follow-up

The [v2 coordinate contract](docs/design/PHYSICAL_POLICY_V2.md) widens coordinate
expressions and corrects the held-lift phase boundary. An unchanged saved model
policy now completes the physical task under v2; safety observations remain false.
The run can be watched as standalone recorded-pose HTML playback and replayed
without a model. See [v2 results and commands](docs/design/PHYSICAL_POLICY_V2_RESULTS.md).
A fresh v2 paid generation has now completed the physical task and matched its
offline replay; safety observations remain false. The live run includes a
standalone pose playback. Of ten additionally authorized paid calls, one was
used and nine remain; no further call followed success.

## Candidate task scenes (M15)

Build and inspect the 46 candidate/pilot scenes offline, with three fresh resets
per task and no model calls:

```sh
.venv/bin/python -m experiments.inspect_task_scenes
```

Each unique `runs/m15-...` bundle includes reset reports, measured snapshots,
PNG renders and labelled SVG overlays. See [asset/scene contracts and limits](docs/design/M15_CANDIDATE_SCENES.md)
and [retained validation summary](docs/design/M15_SCENE_VALIDATION.json).
These are provisional geometric proxies; boundary semantics, scoring and robot
support remain pending. Reset success does not establish task feasibility.

## Offline benchmark inspection (M17)

```sh
UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m experiments.inspect_benchmark --task O03 --task O05
```

Omit `--task` for all 46 records. Saves unique source-bound bundles with reset
states, previews, private declarative geometry checks and explicit unmet physical
and scoring dependencies. No model or manipulation is executed. See
[M17 usage/evidence limits](docs/design/M17_OFFLINE_INSPECTION.md).

## Admission preparation (M18)

The [40-record review matrix](docs/reviews/M18_admission_v1/README.md) retains a
30-template review slate and ten reserves, with per-task evidence and blockers.
**Admitted shortlist: 0/30.** This is preparation; scoring, physical/reference
capabilities and seed construction remain incomplete.

## Authorized candidate baseline development trial

A [40-task DeepSeek development run](docs/results/candidate_baseline_20261110/README.md)
was completed on 2026-11-10 using a separate candidate adapter and unchanged robot
primitives/containment. The report separates execution errors, explicit abstention,
unknown goal scores and the disclosed zero-action infrastructure recovery.
This is not a final benchmark result; admission remains 0/30.

## Fixed research-informed tabletop motion profile

[tabletop-v4 sources, settings and offline results](docs/results/tabletop_profile_20261110/README.md)
record IK1000, URDF-rated arm torques and bounded held-transfer subgoals. Legacy
behavior stays selected by default. Three saved programs completed, one bottle
descent failed; execution completion is not independent task success. No new
model calls were made.
