# Design references

Start with the current development configuration below. Historical revision
notes live in [`archived/`](archived/); some contain base definitions still
inherited by the current API/scorer. Their statements about defaults describe
the revision when it was introduced. The [development guide](../DEVELOPMENT.md)
records current entry points and explicit historical selections.

| Topic | Current reference |
| --- | --- |
| Generation | [Prompt v13](../../prompts/candidate_baseline_v13.txt), single-turn task-only input |
| Policy language/API | [API v8](CONDITIONAL_EXPRESSION_V8.md), with links to inherited contracts |
| Development scoring | [Scoring v3](BASELINE_SCORING_V3.md), 5 mm marked-region allowance and explicit failure reasons |
| Benchmark candidates | [Catalogue](BENCHMARK_CANDIDATES.md) and [task format](TASK_SPEC_FORMAT.md) |
| Scene construction | [M15 scene contract](M15_CANDIDATE_SCENES.md) |
| Research/evaluation | [Research plan](RESEARCH_PLAN.md) and [draft protocol](EXPERIMENT_PROTOCOL_DRAFT.md) |

Milestone contracts and validation records retain their original names because
they describe distinct components/evidence, rather than competing current
versions. The unfinished phase plan remains in root [TASK.md](../../TASK.md).
