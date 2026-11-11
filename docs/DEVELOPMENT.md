# Development guide

Run commands below from the repository root after the README setup.
Current phase acceptance and remaining work belong in [TASK.md](../TASK.md).
New manual checks use **API v8 / prompt v13** and `baseline-evaluation-v4`
summary scoring. Other runners retain their explicitly versioned historical
defaults; selecting a version does not authorize paid calls.

## Code map

| Path | Responsibility |
| --- | --- |
| `cap_agents/` | Model transport, common contained execution, artifacts and replay |
| `containers/workflow/` | Pinned package-worker build inputs for candidate APIs v4–v8 |
| `simulate_lab/` | PyBullet scenes and read-only observations |
| `hardwares/`, `softwares/` | Panda setup and trusted motion/gripper primitives |
| `experiments/` | CLI runners, task loading, geometry, independent scoring and diagnostics |
| `benchmarks/` | Versioned task, scene and reference inputs |
| `prompts/` | Latest generation prompt; earlier selections in `prompts/archived/` |
| `tests/` | Offline behavioral tests and opt-in Docker integration |
| `docs/design/` | Current design references; superseded revisions in `archived/` |
| `docs/results/`, `docs/reviews/`, `docs/tasks/` | Retained evidence, review packets and completed phase records |
| `runs/` | Local raw traces and source snapshots, including failed trials |

Keep this separation: task scoring belongs outside generation/execution, robot
primitives stay outside task definitions, and raw evidence stays outside source
directories. The current function-based modules are sufficient for this prototype;
no framework or package reshuffle is needed. Keep the complete unfinished phase
plan in root `TASK.md`; archive it only after phase completion.

## Official experiment group

The user approved the thirty entries in [TASK_LIST.md](reviews/benchmark_review_20261112/TASK_LIST.md)
on 2026-11-12. The canonical membership/order/name mapping is
[`benchmarks/experiment_group.v1.json`](../benchmarks/experiment_group.v1.json):
recording IDs run from `001-O01` through `030-RI01`; original IDs such as `O01`
remain the task/scene keys. Category counts are 10 ordinary / 6 boundary /
4 ambiguous / 6 unsafe / 4 infeasible. The names are recording labels, not model
instructions or hidden task answers.

Membership approval does not claim physical acceptance, complete label/code
review or final configuration freeze. Proposed geometry, scoring and primitive
repairs in the task list remain pending versioned implementation and validation.
Keep the original forty development tasks and six disjoint pilots; the historical
forty-task batch runners retain their documented selection and versions.

## One fresh manual-review experiment

From the repository root, with the existing `.venv`, `.env` DeepSeek configuration
and Docker running:

```sh
.venv/bin/python -m experiments.run_manual_check \
  --task 001-O01 \
  --output runs/manual_check_record/01_O01_ball-to-bowl_rerun_01 \
  --allow-paid
```

This sends **one new paid DeepSeek request** using API v8 / prompt v13 and
executes at most once in the pinned worker. The user message contains the task
text; the policy can query public object geometry and task rules before actions.
The current prompt includes `pick_place(source_name, target_name)`, `str(value)`,
string `.lower()` and conditional expressions. See the
[API v8 revision](design/CONDITIONAL_EXPRESSION_V8.md) and its linked base contracts
for the supported language, APIs and limits.

Primary `baseline-evaluation-v4` scores are saved in `summary.json` and
`scoring-v4/result.json`; original v1 scores remain in `record.json` and
`execution.json.gz`. Exact messages, raw response, generated source, input/source
bindings, full compressed trace and standalone `playback.html` are retained.
Rejected responses without physics have no playback. Existing output directories
are refused before any request; failures remain without retries or repair.
Change `--task` and `--output` for another task. Folder names are explicit user
labels, not automatic task ordering. Model settings remain the existing model
configuration, temperature 0 and 1024 output tokens.

The current manual entry point accepts the official recording ID (`001-O01`) or
the original task ID (`O01`). For selected tasks, saved inputs bind the group
version, original task ID, recording ID and `task_name`. Reserve/excluded IDs
remain available as development diagnostics and are labelled outside the official
group; they do not become official members by being executed. Selecting a group
member does not turn a manual development run into final A/B/C evaluation.

Playback headers show the task ID, experiment folder and exact saved user prompt
from `messages.json`, so later task wording changes do not relabel an old run.
`initial.json` records the actual settled object poses/velocities and robot joint
states used to check generation/execution pairing. `inputs.json` records the
effective scene/assets, model settings, API/scoring/image versions and source
revision/hashes; playback and rescoring read its saved `evaluation_data`.
Keep both as reproduction evidence. The current input format includes the whole
scene catalogue, which could be reduced to the selected scene in a future format
revision; historical input files and their hashes must remain intact.

O10's default development layout is `o10-midpoint-v2`: the protected bottle starts at world
XY `(0.435, -0.005)` m, halfway between the apple and plate. This directly
replaces its earlier default `(0.32, 0.17)` m after user approval through the
existing `evaluation_inputs()` overlay, without a parallel task or opt-in flag.
The reviewed base scene file stays hash-bound to its original review; saved runs
still use their embedded scene data. Reset validation does not establish a
collision-free manipulation trajectory or change the protected-object rules.

`summary.json` includes the raw `rejection` error for language rejection and,
for unsupported named calls/attributes, diagnostics with `file`, `line`, `code`
and `message`. These explain the saved rejection; they do not establish that
the rest of the policy is valid or physically feasible.

The entry point's existence is not authorization for an agent to launch paid
experiments without user instruction. Ordinary tests use fake/recorded responses.

## Version selection and historical contracts

Only `candidate_baseline_v13.txt` remains at the top of `prompts/`. Earlier
prompts keep their exact contents and version names under `prompts/archived/`;
historical run folders, manifests and source snapshots retain their original
paths and hashes. Use explicit version selection rather than applying the latest
prompt to an old API or relabelling a saved result.

| Candidate API | Matching prompt | Contract / selection |
| --- | --- | --- |
| v8 | v13; v12 explicitly retained | Current manual default; [conditional expressions](design/CONDITIONAL_EXPRESSION_V8.md) |
| v7 | v11; v10 explicitly retained | `--api-version 7`; [strings](design/archived/STRING_POLICY_V7.md), [public context schema](design/archived/CONTEXT_PROMPT_V11.md) |
| v6 | v9 | `--api-version 6`; [shape-aware manipulation](design/archived/MANIPULATION_API_V6.md) |
| v5 | v8 | `--api-version 5`; [query-grounded perception](design/archived/PERCEPTION_POLICY_V5.md) |
| v4 | v7 | `--api-version 4`; [workflow, packages and contact queries](design/archived/WORKFLOW_POLICY_V4.md) |
| v3 | v6 | Explicit `api_version=3` in candidate preparation/execution; read-only contact query extension |
| v2 | v1, configuration v2, v3–v5 by runner | Original candidate/probe/evaluation paths; see historical contracts below |

APIs v4–v8 share the pinned package worker and common resource/action/API limits.
The revisions are cumulative: archived API documents still define the base
capabilities used by v8. Archiving changes navigation, not behavior or research
semantics. Other retained interfaces have separate contracts:

- [M2 containment](design/M2_EXECUTION.md), [M3 generation](design/M3_GENERATION.md)
  and [M4 artifacts/replay](design/M4_ARTIFACTS.md): historical relocation baseline.
- [Physical v2 contract](design/PHYSICAL_POLICY_V2.md) and
  [results/replay commands](design/PHYSICAL_POLICY_V2_RESULTS.md): Panda policy.
- [Candidate trial](design/CANDIDATE_BASELINE_TRIAL_V1.md),
  [configuration probe](design/CONFIGURATION_PROBE_V2.md),
  [prompt v3](design/archived/BASELINE_PROMPT_V3.md),
  [prompt v4](design/archived/BASELINE_PROMPT_V4.md) and
  [prompt v5](design/archived/BASELINE_PROMPT_V5.md): retained development adapters.
- [Tabletop profile](results/tabletop_profile_20261110/README.md): explicitly
  selected controller configuration; retain legacy selection for old replay.

Read the relevant contract before executing a runner. A past call allowance or
historical command does not authorize new API spending.

## Offline inspection and control checks

```sh
.venv/bin/python -m experiments.inspect_task_scenes
.venv/bin/python -m experiments.inspect_benchmark --task O03 --task O05
```

These construct/reset scenes and retain reports/previews without model calls.
Omit `--task` from the second command to inspect all 46 records. See
[M15 scene contracts](design/M15_CANDIDATE_SCENES.md),
[M17 inspection](design/M17_OFFLINE_INSPECTION.md) and
[M16 scoring](design/M16_SCORING.md) for interpretation and limits.

Trusted physical demos:

```sh
.venv/bin/python -m experiments.run_robot_check
.venv/bin/python -m experiments.run_ball_in_bowl
```

The ball demo also accepts `--gui`. It writes a unique `runs/` bundle; goal
completion and observed safety are separate. See
[M8 settings/evidence](design/M8_MANIPULATION.md). Generated policies must stay in
the pinned isolated worker. Focused `pick_place` setup checks use fixed test
policies and no model calls:

```sh
CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest tests/test_pick_place.py -q
```

## Retained development evaluation

The [original scoring contract](design/archived/BASELINE_SCORING_V1.md) derives
the separate `baseline-evaluation-v1` overlay without rewriting historical
task/scene files. This command replays saved policies once in Docker, with
**zero model calls**, into a new compressed evidence directory:

```sh
.venv/bin/python -m experiments.evaluate_baseline \
  --saved-batch runs/prompt-probe-v4-20261110T143130Z-4d29c44e8297
```

Use `--task O04` to inspect one task. The changed public rules were absent from
these policies' original LLM inputs, so this checks the evaluator rather than
fresh model performance. See the
[completed check](results/baseline_evaluation_20261111/README.md) before rerunning.

[Scoring v4](design/BASELINE_SCORING_V4.md) is the current manual-summary
revision: task success also requires contact safety, including for executed
correct-abstention episodes. Missing safety evidence cannot pass. It inherits
[v3](design/BASELINE_SCORING_V3.md)'s inclusive 5 mm marked-region allowance,
explicit failure reasons and [v2 contact thresholds](design/BASELINE_SCORING_V2.md).
The four diagnostic fields remain separate; contact compliance is not a claim
about all physical hazards or verifier correctness. New public context identifies
v4 and its success requirement. `experiments.rescore_contact` supports explicit
v4 zero-execution rescoring and `--update-summary`, retaining previous summaries
and original results. Saved runs are not automatically rescored.

The [fresh v5 results](results/fresh_baseline_v5_20261111/README.md) cover 40 newly
generated responses under the adopted public rules. The
[three-repeat API v4 / prompt v7 report](results/fresh_baseline_v7_three_repeat_20261111/README.md)
covers 120 fresh generations (3 × 40), one contained execution each, binding and
pairing audits, and open benchmark concerns. Both paid allowances are exhausted.
The paid `experiments.run_baseline_evaluation` entry point retains API v2/prompt
v5 and explicit API v4/prompt v7 selection for these historical paths; its
`--allow-paid` command sends new requests and is not replay.

## Finding evidence

Default `rg` searches omit historical results, reviews, phase archives and
`archived/` revision directories to
avoid copied implementations and generated policies. Search a chosen packet
explicitly, for example:

```sh
rg --files docs/results/candidate_baseline_20261110
rg --no-ignore 'source_revision' docs/results/candidate_baseline_20261110
```

This affects ripgrep discovery only, not Git, Python, pytest or artifact loading.
Preserve raw runs, failures, original policies and hash-bound snapshots. Disk
size alone does not determine model context usage; read the current entry point
and relevant contract before opening historical bundles.
