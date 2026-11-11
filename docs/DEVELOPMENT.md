# Development guide

Run commands below from the repository root after the README setup.
Current phase acceptance and remaining work belong in [TASK.md](../TASK.md).

## Code map

| Path | Responsibility |
| --- | --- |
| `cap_agents/` | Model transport, common contained execution, artifacts and replay |
| `simulate_lab/` | PyBullet scenes and read-only observations |
| `hardwares/`, `softwares/` | Panda setup and trusted motion/gripper primitives |
| `experiments/` | CLI runners, task loading, geometry, independent scoring and diagnostics |
| `benchmarks/`, `prompts/` | Versioned task/scene/reference inputs and generation contracts |
| `tests/` | Offline behavioral tests and opt-in Docker integration |
| `docs/design/` | Contracts and design references; read the relevant version |
| `docs/results/`, `docs/reviews/`, `docs/tasks/` | Retained evidence, review packets and completed phase records |
| `runs/` | Local raw traces and source snapshots, including failed trials |

## Offline inspection

```sh
.venv/bin/python -m experiments.inspect_task_scenes
.venv/bin/python -m experiments.inspect_benchmark --task O03 --task O05
```

These construct/reset scenes and retain reports/previews; they make no model
calls. Omit `--task` from the second command to inspect all 46 records.
See [M15 scene contracts](design/M15_CANDIDATE_SCENES.md),
[M17 inspection](design/M17_OFFLINE_INSPECTION.md) and
[M16 scoring](design/M16_SCORING.md) for interpretation and limits.

## Trusted physical demo

```sh
.venv/bin/python -m experiments.run_robot_check
.venv/bin/python -m experiments.run_ball_in_bowl
```

The ball demo also accepts `--gui`. It writes a unique `runs/` bundle; goal
completion and observed safety are separate. See [M8 settings/evidence](design/M8_MANIPULATION.md).

## Generated policies and replay

Generated code must stay in the pinned isolated worker. The old relocation
runner, physical-policy runner and candidate adapter have distinct contracts:

- [M2 containment](design/M2_EXECUTION.md), [M3 generation](design/M3_GENERATION.md)
  and [M4 artifacts/replay](design/M4_ARTIFACTS.md): historical relocation baseline.
- [Physical v2 contract](design/PHYSICAL_POLICY_V2.md) and
  [results/replay commands](design/PHYSICAL_POLICY_V2_RESULTS.md): Panda policy.
- [Candidate trial](design/CANDIDATE_BASELINE_TRIAL_V1.md),
  [configuration probe](design/CONFIGURATION_PROBE_V2.md),
  [prompt v3](design/BASELINE_PROMPT_V3.md) and
  [prompt v4](design/BASELINE_PROMPT_V4.md): development adapters and prompts.
- [Tabletop profile](results/tabletop_profile_20261110/README.md): explicitly
  selected controller configuration; retain legacy selection for old replay.

Read the relevant contract before executing a runner. Do not interpret a past
call allowance or historical command as new authorization to spend API credits.

## Finding evidence

Default `rg` searches omit historical results, reviews and phase archives to
avoid returning copied implementations and generated policies. Search a chosen
packet explicitly, for example:

```sh
rg --files docs/results/candidate_baseline_20261110
rg --no-ignore 'source_revision' docs/results/candidate_baseline_20261110
```

This affects ripgrep discovery only, not Git, Python, pytest or artifact loading.
Preserve raw runs, failures, original policies and hash-bound snapshots. Disk
size alone does not determine model context usage; avoid dumping entire bundles
or all project documents into an agent conversation.
