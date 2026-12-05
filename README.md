# CaPGuard

A CISC8001 research prototype by Yifan Fan and Junyi Tang for **Lightweight
Verification for Single-Turn Code as Policies**: PyBullet tabletop simulation,
deterministic pre-execution checks, and at most one model-based repair.
Keep implementation, setup and experiment cost lightweight; retain essential
prompts, responses and replay evidence.

## Current status

This course-project phase is closed for reporting. The owner adopted the existing
three-round development results as the final reporting baseline on 4 December
2026: 30 tasks per model, 180 task-rounds and 540 A/B/C condition results.
See the [English result overview](run_summary/OVERVIEW.md) and
[filterable task index](run_summary/index.html). The public checkout includes
aggregate results; raw experiment bundles and per-task playbacks are not bundled.
Adoption after collection does not establish a held-out or previously frozen
evaluation. Independent label/source review and complete physical references
remain unconfirmed.

The retained configuration is **contract v18 / API19 / generation v17 (31) / repair v10 /
feedback v7 / tabletop-v10**, with **lightweight verifier v8** and **task-checks-v3**:
`(intent_check, safety_check, goal_check) -> task_success`.
A/B/C receive identical safety information. B/C add deterministic code checks
without LLM/agent involvement. Correct policy refusal or an enforced, rechecked
task-level verifier refusal can satisfy an abstain task; A's shadow gate cannot.
New C uses one repair only after initial verifier rejection, with B evidence only.
Historical v2 scores and broader C protocols remain available for exact replay.
Actual safety is evaluated separately from verifier acceptance.
The official entry point uses the versioned current rules, prompt and reviewed task
inputs; older settings cannot silently become the default. Missing current reviews
stop before paid calls. See [TASK's current handoff](TASK.md#current-handoff)
for readiness and [the development guide](docs/DEVELOPMENT.md) for the current CLI.

Historical experiments retain their original scoring and protocol bindings and
must not be presented as experiments under the final configuration. The
[development guide](docs/DEVELOPMENT.md#final-reporting-baseline) distinguishes
the adopted reporting baseline from an independently frozen evaluation.

## Current experiment commands

Both commands use the same current stack. Each runs all 30 tasks once with paired
A/B/C execution and at most one repair after initial rejection. Use a fresh output
directory; existing experiment data cannot be overwritten or resumed.
These are reference commands for separately authorized future work. Project
closeout does not authorize new calls. Fresh experiments require the documented
worker image and provider credentials; replay of the reported results also
requires the original local evidence excluded from this public checkout.

```sh
uv run --frozen python -m experiments.run_robot_all_tasks --output runs/new_trial/deepseek --allow-paid --continue-after-length
uv run --frozen python -m experiments.run_qwen_api_tasks --output runs/new_trial/qwen --allow-paid
```

Credentials stay in `.env`; these examples are paid experiments, not setup checks.
Old standalone entry points and exploratory configurations are archived. Current
shared helpers and historical replay support remain active.

## Setup and checks

Python 3.11, uv, PyBullet and NumPy; versions are recorded in `.python-version`,
`pyproject.toml` and `uv.lock`. On macOS ARM64, PyBullet requires a compiler and
macOS SDK; build settings are already in `pyproject.toml`.

```sh
uv sync --locked
uv pip check
```

Tests use fake/recorded responses. Run focused tests only after checking that
they do not access archived inputs. Full/historical suites that load archives
require explicit user authorization; Docker checks remain separately opt-in.
See [execution controls](softwares/verifier/README.md) when setting up isolation.
Keep credentials local; paid calls and full evaluations require explicit authorization.

## Where to look

Choose the entry matching the task; links are optional references, not a reading checklist.

- [TASK.md](TASK.md#current-handoff): short current handoff, complete active plan and progress.
- [Development guide](docs/DEVELOPMENT.md#code-map): code map and commands; read the needed section.
- [Design index](docs/design/README.md): API/prompt/scoring contracts, benchmark group and research/protocol references.
- [AI assistance](AI_USAGE.md) and [contributions](CONTRIBUTIONS.md): project records.

Follow [AGENTS.md](AGENTS.md) for coding constraints. Start with TASK's first 30
lines and the relevant source/tests; do not load its full history by default.
`.rgignore` excludes runs, results, reviews and archives from ordinary searches;
access to any `runs/` or `archived/` contents requires explicit scope permission, including
explicit paths, `--no-ignore`, subagents and indirect test/script loads. Nothing is deleted.
Git ignores `runs/`, `report/` and every `archived/` directory. Links into these
locations refer to retained local records and may be unavailable in the public
checkout. Archived phase plans retain unchecked gates; original experiment
inputs, versions and outcomes remain binding. Historical review records retain
verbatim non-English quotations and policy feedback as research evidence; public
presentation notes and the result browser use English.
