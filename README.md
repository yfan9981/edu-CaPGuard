# CaPGuard

A CISC8001 research prototype by Yifan Fan and Junyi Tang for **Lightweight
Verification for Single-Turn Code as Policies**: PyBullet tabletop simulation,
deterministic pre-execution checks, and at most one model-based repair attempt.

## Current status

The contained single-turn baseline, Panda simulation, trace/replay tools and
candidate-task inspection are implemented. Live DeepSeek development trials
have been recorded. Experimental verification, bounded repair and the final
paired A/B/C evaluation remain planned.

The active phase is **M14–M18 benchmark construction**: 40 development candidates
and six separate pilots; **0/30 tasks admitted**, no final benchmark freeze.
Some tasks have independent scorers; missing goal/safety evidence stays unknown.
Execution completion does not establish task success or physical safety.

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
- [Candidate baseline results](docs/results/candidate_baseline_20261110/README.md)
  and [configuration probe](docs/results/configuration_probe_20261110/README.md):
  retained failures, usage, source snapshots and evidence limits.
- [Admission review](docs/reviews/M18_admission_v1/README.md): per-task blockers.
- [AI assistance](AI_USAGE.md) and [contributions](CONTRIBUTIONS.md): project records.

## Agent context

Follow [AGENTS.md](AGENTS.md). Read only the relevant TASK sections and source
files for the requested change; load historical plans and experiment bundles
when the task needs them. `.rgignore` keeps evidence archives out of default
ripgrep searches; explicit paths or `rg --no-ignore` still expose them.

Completed phase plans live in `docs/tasks/`. The historical
[M0–M9 handoff](docs/tasks/HANDOFF_M0_to_M9.md) and
[legacy specification](docs/design/LEGACY_SPEC.md) describe earlier milestones.
