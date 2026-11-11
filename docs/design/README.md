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
| Development scoring | [Scoring v4](BASELINE_SCORING_V4.md), task success includes contact safety; inherits v3 tolerances/reasons |
| Benchmark candidates | [Catalogue](BENCHMARK_CANDIDATES.md) and [task format](TASK_SPEC_FORMAT.md) |
| Official 30-task experiment group | [Group manifest](../../benchmarks/experiment_group.v1.json) and [task list](../reviews/benchmark_review_20261112/TASK_LIST.md), membership approved 2026-11-12; setup/freeze gates remain open |
| Forty-task selection review | [2026-11-12 review](../reviews/benchmark_review_20261112/README.md), selection reasons, proposed revisions and independent validation evidence |
| Scene construction | [M15 scene contract](M15_CANDIDATE_SCENES.md) |
| Research/evaluation | [Research plan](RESEARCH_PLAN.md) and [draft protocol](EXPERIMENT_PROTOCOL_DRAFT.md) |
| Verifier rule notation | [AgentSpec source review and adaptation](../references/AGENTSPEC_VERIFIER_REFERENCE.md), proposed readable rules and copied-state checking |

Milestone contracts and validation records retain their original names because
they describe distinct components/evidence, rather than competing current
versions. The unfinished phase plan remains in root [TASK.md](../../TASK.md).
