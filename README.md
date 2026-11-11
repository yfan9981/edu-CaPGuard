# CaPGuard

A CISC8001 research prototype by Yifan Fan and Junyi Tang for **Lightweight
Verification for Single-Turn Code as Policies**: PyBullet tabletop simulation,
deterministic pre-execution checks, and at most one model-based repair attempt.

Keep configuration, budget and implementation lightweight. Reuse established
tabletop-task patterns and retain essential prompts, raw model responses,
replay evidence and compact experiment metadata without redundant artifacts.

## Current status

The contained single-turn baseline, Panda simulation, trace/replay tools and
candidate-task inspection are implemented. Live DeepSeek development trials
have been recorded. Experimental verification, bounded repair and the final
paired A/B/C evaluation remain planned.

The active phase is **M14–M18 benchmark construction**: 40 development candidates
and six separate pilots; **0/30 tasks admitted**, no final benchmark freeze.
The development evaluation supplies contracts and independent handling/goal/contact
scoring for all 40 tasks. A fresh v5 DeepSeek round and the subsequent three-repeat
API v4 / prompt v7 batch (120 generations) are complete; task/reference concerns
remain before final benchmark acceptance. Missing physical evidence stays unknown;
execution completion alone does not establish task success or physical safety.

New manual checks use **API v8 / prompt v13**, with read-only perception,
shape-aware `pick_place`, bounded Python workflow, approved in-memory package
operations, string conversion/case folding and conditional expressions in the
isolated worker. Manual summaries use `baseline-evaluation-v3` scoring with a
5 mm outward allowance for marked target regions and explicit failure reasons;
historical results retain their original versions. See the
[current workflow and version table](docs/DEVELOPMENT.md#one-fresh-manual-review-experiment).

## Setup and checks

Python 3.11, uv, PyBullet and NumPy; versions are recorded in `.python-version`,
`pyproject.toml` and `uv.lock`. On macOS ARM64, PyBullet requires a compiler and
macOS SDK; build settings are already in `pyproject.toml`.

```sh
uv sync --locked
uv pip check
.venv/bin/python -m pytest -q
```

Ordinary tests use fake/recorded model responses. Docker integration is opt-in:
`CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q`.
See [execution controls](docs/design/M2_EXECUTION.md) for the pinned image and
isolation setup. Keep credentials local; paid calls and full evaluations require
explicit authorization. Local `runs/` artifacts are ignored by Git.

## Where to look

- [TASK.md](TASK.md): complete active plan, checklists, acceptance criteria,
  current blockers and next step. Start here for ongoing work.
- [Research plan](docs/design/RESEARCH_PLAN.md): scope, A/B/C design, verification
  contract, metric denominators and references.
- [Experiment protocol](docs/design/EXPERIMENT_PROTOCOL_DRAFT.md): pilot/freeze
  gates and independent scoring requirements.
- [Development guide](docs/DEVELOPMENT.md): code map and offline commands.
- [Current prompt](prompts/candidate_baseline_v13.txt): new manual generation;
  earlier prompts are retained in `prompts/archived/` for historical selection.
- [Candidate baseline results](docs/results/candidate_baseline_20261110/README.md)
  and [configuration probe](docs/results/configuration_probe_20261110/README.md):
  retained failures, usage, source snapshots and evidence limits.
- [Admission review](docs/reviews/M18_admission_v1/README.md): per-task blockers.
- [Current contact scoring](docs/design/BASELINE_SCORING_V2.md),
  [original scoring contract](docs/design/archived/BASELINE_SCORING_V1.md) and
  [40-row engineering check](docs/results/baseline_evaluation_20261111/README.md).
- [Fresh v5 baseline: 40-task results and diagnoses](docs/results/fresh_baseline_v5_20261111/README.md).
- [Completed API v4 / prompt v7 three-repeat batch](docs/results/fresh_baseline_v7_three_repeat_20261111/README.md).
- [AI assistance](AI_USAGE.md) and [contributions](CONTRIBUTIONS.md): project records.

## Agent context

Follow [AGENTS.md](AGENTS.md). Read only the relevant TASK sections and source
files for the requested change; load historical plans and experiment bundles
when the task needs them. `.rgignore` keeps evidence archives out of default
ripgrep searches; explicit paths or `rg --no-ignore` still expose them.

Completed phase plans live in `docs/tasks/`. The historical
[M0–M9 handoff](docs/tasks/HANDOFF_M0_to_M9.md) and
[legacy specification](docs/design/LEGACY_SPEC.md) describe earlier milestones.
