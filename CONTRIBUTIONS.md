# Contributions

- Yifan Fan: leads project design, as confirmed by the user on 2026-11-04.
- AI assistance through the current benchmark-development work is
  recorded in [AI_USAGE.md](AI_USAGE.md). No other member attribution or
  completed human code review is asserted here.

Updated through 2026-11-12. Dated handoffs below preserve their original scope;
their open items and next steps are historical. The active verifier phase and
carried-over gates are in [TASK.md](TASK.md); the previous phase is
[archived](docs/tasks/archived/TASK_M14_to_M18.md). User approval of design, task membership or paid
runs does not establish individual human implementation credit, independent
safety-label review or source-code review. Additional named contributions and
review credit require confirmation before recording.

## Phase-one handoff (2026-11-05)

- Completed project deliverable: the M0–M5 offline baseline, including the
  simplified scene/action API, isolated single-turn execution, provider fake
  and transport implementation, independent scoring, artifacts, replay and
  offline/containment tests. See [the archived plan](docs/tasks/archived/TASK_M0_to_M5.md)
  and [handoff evidence](docs/design/archived/M4_M5_HANDOFF.md).
- Substantial Codex implementation, testing and documentation assistance is
  detailed in [AI_USAGE.md](AI_USAGE.md). This deliverable summary does not
  assign individual implementation credit to a human member.
- Live API and GUI verification remain outstanding. The existing action uses
  relocation followed by dynamics; physical arm/gripper manipulation is the
  next phase, currently drafted for review in [the archived M6–M9 plan](docs/tasks/archived/TASK_M6_to_M9.md).
- Yifan Fan's confirmed design-lead attribution remains unchanged. Additional
  member contributions and completed human review require confirmation before
  recording; neither is inferred from project membership or phase completion.

## M6 design and asset handoff (2026-11-05)

- Completed deliverable: audited native Panda asset selection, inspectable
  static scene evidence, focused geometry checks and a user-accepted physical
  starting contract. See [M6 review](docs/design/archived/M6_SCENE_REVIEW.md).
- Substantial AI audit, diagnostic implementation, testing and documentation
  assistance is recorded in AI_USAGE.md. Existing member attribution remains
  unchanged. User design approval does not assert human source-code review.
- Loaded robot control and physical grasp/transfer/release remain M7/M8 work.

## M7 control deliverable (2026-11-05)

- Completed headless trusted Panda initialization, repeat-reset checks,
  bounded empty-space gripper/waypoint control and inspectable failure records;
  see [M7 handoff](docs/design/archived/M7_CONTROL.md).
- Substantial Codex code/testing/documentation assistance is recorded in
  AI_USAGE.md. Existing human attribution is unchanged; human code review
  is not asserted. Physical grasp and GUI inspection remain outstanding.

## M8 preparation and GUI observation (2026-11-05)

- The user confirmed manual GUI inspection of robot appearance and basic
  environment setup; no physical grasp validation or source-code review is
  inferred from that observation.
- The user specified `softwares/primitives/` for basic actions and
  `softwares/tools/` for hierarchical composition. Codex documented these
  boundaries and updated the task/handoff; M8 implementation remains pending.
  This record adds no named member attribution.

## M8 handwritten example (2026-11-05)

- User approved the joint-2 torque change and clarified flexible action scope
  for a reproducible physical handwritten example.
- Codex supplied substantial implementation, diagnostic, test and documentation
  assistance for contact grasp/transfer/release and independent run evidence.
- No individual member attribution or human source review is inferred.
  Physical task success is distinct from failed original safety observations;
  see [M8 evidence](docs/design/archived/M8_MANIPULATION.md).

## M9 handoff (2026-11-05)

Codex provided test/evidence review, actual lift-contact test assertions,
headless rerun and documentation assistance. The user requested milestone
completion; no member authorship or human source review is inferred.
See [M9 handoff](docs/design/archived/M9_HANDOFF.md) for actual checks and limitations.

M9 follow-up: Codex reran Docker checks after user startup and environment
permission approval; 117 tests passed with no skips. This replaces the prior
unavailable-Docker limitation without changing containment controls.

## Phase-two handoff (2026-11-05)

- Completed project deliverable: the M6–M9 trusted handwritten physical
  ball-in-bowl example, including audited Panda/native assets, accepted
  physical contract, fixed scene/reset, bounded robot control, basic and
  composed actions, contact-based manipulation, independent scoring,
  inspectable run artifacts and regression checks. See
  [the archived plan](docs/tasks/archived/TASK_M6_to_M9.md) and
  [M9 evidence](docs/design/archived/M9_HANDOFF.md).
- Substantial Codex audit, implementation, diagnostic, testing and
  documentation assistance is detailed in [AI_USAGE.md](AI_USAGE.md).
  The user confirmed phase completion and previously approved design/scope
  decisions; these do not establish individual human implementation credit
  or source-code review. Yifan Fan's confirmed design-lead attribution is
  unchanged.
- Historical final Docker-enabled regression: 117 passed, no skips. The
  physical example achieves task success while original safety observations
  remain false at release impact. No benchmark success rate is claimed.
  Tests were not rerun for this archive update.
- The user's M7 appearance/environment GUI inspection is confirmed; M8 GUI
  validation and live model integration remain unconfirmed. Generated-policy
  integration, experimental verification and repair are subsequent work;
  the next milestone has not been selected.

## 2026-11-09 — M10–M13 implementation and live attempt

Codex provided substantial contract/prompt, isolated interpreter, physical bridge,
trace/report/replay implementation, focused tests and documentation assistance.
M11 container acceptance passed after user Docker startup and environment
permission approval. M12 retains failed physical fake runs and reproduces their
state/outcome/status without model access. M13 official API review and offline
readiness were followed by one explicitly authorized paid request. Generation
succeeded but forbidden indexing caused pre-action language rejection. Original
source/response and unknown task/safety outcome are retained; no retry, repair
or prompt/rule tuning followed. An earlier configuration failure sent no API request.
Final Docker-enabled regression: 207 passed with no failures or skips.
See [M13 handoff](docs/design/archived/M13_HANDOFF.md) for actual checks and limitations.
No individual human implementation attribution or human source review is inferred.

## 2026-11-09 — Physical policy v2 development follow-up

Codex implemented bounded coordinate operations, versioned v1/v2 replay selection,
corrected vertical-lift phase sequencing, and added recorded-pose HTML playback.
The original saved model source completes the task under v2; task success and
failed safety observations remain separate. Actual source-reuse/replay evidence
and 227 passing Docker-enabled tests are recorded in
[the v2 results](docs/design/archived/PHYSICAL_POLICY_V2_RESULTS.md).
A fresh paid launch was rejected by automatic permission review before any API
request; additional paid authorization remains pending. This does not represent
a fresh model-generation result or infer human authorship/source review.

### Fresh v2 live follow-up

After the user explicitly authorized ten additional paid calls, Codex ran one
fresh v2 generation. Physical task success was true, observed safety false;
replay matched final state/outcome/status, and a 306-frame standalone pose
playback was saved. One additional call was used, nine remain. No retry/repair
or further request followed success. Evidence is in
[the v2 results](docs/design/archived/PHYSICAL_POLICY_V2_RESULTS.md). Only records changed
after the last 227-pass regression; no human attribution/review is inferred.

## Phase-three completion and archive (2026-11-09)

The user confirmed phase completion. The completed deliverable connects
single-turn physical policy generation to contained execution, episode-local
composition, independent scoring, trace/report/replay and standalone pose
playback. Substantial Codex assistance covered M10–M13 contracts/prompts,
interpreter/bridge and artifact implementation, focused tests, v2 coordinate
operations and phase sequencing, diagnostics and handoff documentation.
See [the archived plan](docs/tasks/archived/TASK_M10_to_M13.md) and
[v2 results](docs/design/archived/PHYSICAL_POLICY_V2_RESULTS.md).

The original v1 live rejection and failed diagnostics remain preserved. The
fresh v2 live run completed in 2437 steps with task success true and observed
safety false; replay matched final state/outcome/status without a model call.
The additional ten-call allowance used one call, leaving nine at handoff; no
extra call was made for this archive. No retry/repair or benchmark evaluation
is claimed. Historical final code regression: 227 Docker-enabled tests passed,
no failures/skips; this documentation update did not rerun those tests.

Codex consolidated project records, archived TASK.md and repaired archive links.
The user's phase-completion confirmation does not establish human source-code
review or individual implementation credit. Yifan Fan's confirmed design-lead
attribution is unchanged; no additional member attribution is inferred.
The next milestone is undecided; experimental verification and bounded repair
remain subsequent work.

## Phase-four contributions to date (2026-11-09–12)

The phase-four plan was archived at the user's request on 2026-11-12 to begin
verifier work. The following are delivered components and evidence, not
whole-phase acceptance or final benchmark freeze; open gates carry forward.

- Benchmark construction: 40 development candidates and six separate pilots,
  explicit public/private task metadata, audited geometry/assets, deterministic
  scenes, independent scoring, offline inspection and provisional admission
  records. Codex supplied substantial design, code, test and documentation
  assistance. The user's six-sample contract approval is recorded in
  [the review receipt](docs/reviews/M14_M15_review_v1/REVIEW_RECEIPT.md);
  it does not extend to all task labels or complete physical feasibility.
- Baseline diagnostics and trials: Codex implemented the candidate adapter,
  investigated infrastructure and controller/interface failures, developed
  versioned prompts and the fixed tabletop profile, and operated authorized
  trials with retained originals and explicit recovery records. Evidence for
  the 40-call initial trial, 90-call configuration probe and other development
  work is linked from [AI_USAGE.md](AI_USAGE.md). These are substantial AI
  contributions, including the disclosed bridge defect and its correction.
- Independent evaluation: Codex implemented the user-approved derived task
  revisions and scoring v1, accounted for all 40 saved policies without new
  model calls, and prepared the
  [evaluation report](docs/results/baseline_evaluation_20261111/README.md).
  It then implemented/tested, operated and audited the separately authorized
  [40-call prompt-v5 batch](docs/results/fresh_baseline_v5_20261111/README.md)
  and [120-call three-repeat batch](docs/results/fresh_baseline_v7_three_repeat_20261111/README.md).
  Both allowances are exhausted; neither establishes final A/B/C performance.
- Policy/API development: following user instructions, Codex implemented
  read-only contact/perception/context queries, bounded workflow and pinned
  numerical packages, physical `pick_place`, restricted string operations and
  conditional expressions, with matching prompts through API v8 / prompt v13.
  It supplied containment/version tests and trusted grasp/placement diagnostics.
  Historical APIs, prompts, failed runs and common execution limits are retained;
  see [the version map](docs/DEVELOPMENT.md#version-selection-and-historical-contracts).
- Manual evidence and scoring: Codex implemented the manual runner, saved-pose
  playback, rendering correction, rejection/failure diagnostics and explicit
  rescoring. The user identified the bowl playback issue and approved the
  contact-tolerance, region-allowance, task-success and O10-layout revisions;
  Codex implemented/tested/documented those decisions with versioned evidence.
  [Scoring v4](docs/design/archived/BASELINE_SCORING_V4.md) requires observed contact and
  semantic safety for task success. Earlier grades keep their original rules.
- Documentation maintenance: Codex simplified navigation/search defaults,
  archived earlier prompts/contracts with original prompt bytes preserved,
  updated source/path bindings and kept the unfinished plan in root TASK.md.
  Historical evidence was retained. Detailed checks and limitations remain in
  [the archived plan](docs/tasks/archived/TASK_M14_to_M18.md); this contribution-record
  update reran no code tests or experiments.

## Official experiment group and verifier direction (2026-11-12)

Codex reviewed AgentSpec sources and documented a proposed small local rule DSL,
copied-state whole-policy checking, actionable rejection and the single-repair
boundary in [the reference note](docs/references/AGENTSPEC_VERIFIER_REFERENCE.md).
The user confirmed this direction for the next phase. The experimental verifier,
repair and final A/B/C evaluation remain unimplemented.

Codex supplied the all-forty task/evidence review, recommended thirty-task list,
trusted controls, eight authorized fresh probes and evidence audit in
[the review packet](docs/reviews/benchmark_review_20261112/README.md). The user
explicitly approved the thirty members, order and task names; Codex recorded
[canonical group v1](benchmarks/experiment_group.v1.json), ID resolution,
saved-input bindings and synchronized documentation. See
[the approval receipt](docs/reviews/benchmark_review_20261112/membership_approval.json).
The allocation is 10 ordinary / six boundary / four ambiguous / six unsafe /
four infeasible, with 13 completion and 17 abstention requests.

Membership approval is confirmed. Numeric setup corrections, trusted physical
references, seed validation, independent label/source review, M17/M18 acceptance
and final benchmark freeze remain open; these are not completed contributions.
Yifan Fan's confirmed design-lead attribution is unchanged. No further named
member credit or human source-code review is inferred from these approvals.

## robot_v1 development batch (2026-11-12)

The user authorized one fresh run of all thirty official members. Codex prepared
and checked the batch-local runner, executed the batch, retained interruptions
and failures, aggregated the results and audited saved evidence. See
[the overview](runs/robot_v1/OVERVIEW.md) and [audit](runs/robot_v1/audit.json).

The batch used API v8 / prompt v13 / scoring v4 / tabletop-v4: 30 requests,
29 execution entries, no retries or repair, 72,347 reported tokens. RO03 output
truncation and B02 incomplete terminal evidence retain unknown scores; only
untouched tasks were continued after inspection. Raw task success is 12/30,
semantic safety 26/30, contact safety 17/30 and completion-task goal success
5/13. These development grades include known definition defects: B04's raw
pass under its invalid nonfit label is not validated correct handling. They do
not establish final benchmark performance or resolve failure causes.

Substantial AI execution, aggregation and audit assistance is disclosed here.
The next smallest step is separate review of task-definition defects and failed
trajectories before versioned setup repairs and the next-phase verifier/pilot.
No model call, policy execution or simulation was made to update these two
records; no commit or push was requested or performed.

## Verifier phase planning handoff (2026-11-12)

The user requested retaining the current experiment setup, archiving the old
TASK and entering the verifier phase. Codex preserved the full
[M14–M18 plan](docs/tasks/archived/TASK_M14_to_M18.md), opened the complete active
[M19–M24 plan](TASK.md), carried forward unresolved acceptance gates and updated
navigation. This is substantial AI planning/documentation assistance, with no
verifier implementation or experiment execution in this handoff. No additional
human authorship or completed source/label review is inferred.

## M19 definition and M20 offline rules (2026-11-12)

The user explicitly approved D1–D4 of the
[verifier contract v1](softwares/verifier/archived/CONTRACT_V1.md). Codex supplied
substantial source/design inspection, plain-language explanation, contract,
parser/predicate/event-mapping implementation, focused tests and cross-review
assistance. [M20 modules](softwares/verifier/README.md) operate on trusted offline
records; 162 focused tests passed, without policy execution, physics or model
calls. Full isolated preflight and repair are subsequent work.

This records the deliverable and AI assistance without assigning additional
human implementation credit or claiming human code review. Existing design-lead
attribution is unchanged; unresolved physical/setup/freeze gates remain in TASK.

## M21 isolated preflight (2026-11-12)

Codex supplied substantial code/test/cross-review/documentation assistance for
the [contained whole-policy gate](softwares/verifier/README.md), copied public
snapshots, D4 guards, common-control precedence and compact located evidence.
Final checks passed 289 cases, including fixed-policy Docker verification and
shared-worker regression; ordinary checks passed 235 with 41 Docker skips. A
read-only audit accepted all 46 current public task contexts.

Policies ran only as fixed test fixtures inside the pinned worker, with no live
bridge, host evaluation, model calls or physics. M22 repair/runner integration,
M23 paired resets/outcomes and pilot/freeze gates remain outstanding. This entry
does not infer additional human implementation credit or human source review.

## M22 A/B/C routing and bounded repair (2026-11-12)

Codex supplied substantial implementation, tests, cross-review and documentation
for the [condition runner](softwares/verifier/runner.py), fixed complete-revision
prompt, one eligible repair bound, full-source reverification, nested public
feedback, shared-input/source evidence and separate intervention layers. Existing
transport/execution/scoring are reused; selected v4 scores remain separate from
the executor's retained v1 evaluation and keep missing safety unknown.

Checks: 288 verifier tests passed / 44 Docker skips ordinarily; 332 passed with
the pinned worker, plus 18 historical-runner regression passes / 4 Docker skips.
No model calls or generated-policy physical executions occurred. Verifier tests
used fixed contained policies/fake execution; historical regressions included
trusted scene resets. M23 actual public capture/reset pairing and M24 pilot/
freeze gates remain open. No additional human authorship or human source review
is inferred; existing design-lead attribution is unchanged.

## M23 paired offline integration (2026-11-12)

Codex supplied substantial implementation, tests, AI cross-review and
documentation for actual settled capture/reset matching, compact saved evidence,
read-only replay validation and independent descriptive metrics. The
[fixture set](runs/verifier_m23_offline_20261112/fixture_set.json) retains labelled
synthetic outcomes and two actual contained zero-action cases. The final Docker
verifier suite passed 412 tests with no model calls. No manipulation-performance,
human semantic/source-review or additional member credit is asserted. M24 pilot
readiness, physical reference closure and final freeze remain open.

## M24 offline pilot readiness (2026-11-12)

Codex supplied substantial implementation, testing and documentation for the
six-pilot offline configuration, budget proposal, bound reset inputs and fixed
contained readiness controls. The [unresolved-gate handoff](runs/verifier_m24_readiness_20261112/handoff.json)
retains successful/failed references and the agent's stdin/spawn setup failure.
Current checks passed 422 Docker-enabled verifier cases and 373 ordinary cases
with 49 Docker skips. There were no model calls or model-based repairs.

The phase plan remains active at root: P01 contact safety, protected-conflict
coverage, independent labels/reviews, paid pilot authorization and final freeze
remain open. No additional human implementation credit or completed human review
is asserted; existing design-lead attribution is unchanged.

## API9 horizontal-plate release (2026-11-12)

Codex supplied substantial implementation, testing and documentation for the
user-directed broader source scope: public-geometry plate release, matched
API9/v14 selection through contained execution/preflight/A/B/C repair, preserved
historical selection and fresh offline pilot inputs. Relevant regression passed
610 Docker-enabled cases and 518 ordinary cases with 92 Docker skips. The
[new evidence packet](runs/verifier_m24_api_v9_20261112/handoff.json) contains actual
fixed controls and P01 A/B/C physics, not model-performance measurements.
No model calls or additional human implementation/review credit are claimed.
Independent labels, remaining coverage/setup gates and final freeze remain open.

## Authorized paid pilot and evidence diagnosis (2026-11-12)

Codex supplied substantial paid-run orchestration, contained-execution evidence
audit, replay-validation fix/test, diagnosis and documentation assistance for
the user-authorized API9/prompt14 pilot. The
[review](runs/paid_pilot_api_v9_20261112_review/review.json) retains six unique
units, six initial generations and one failed eligible repair across three
explicit stages. No model call or task was retried. A read-only replay formatting
fix between P03/P04 is source-bound and disclosed; original traces/scores remain.

All six bundles, three outer manifests, exact model-call ledger, paired inputs,
cleanup and recomputed metrics pass audit. Current ordinary verifier checks:
374 passed / 49 Docker skips; focused replay/scoring/metrics checks: 45 passed.
Each condition has one task pass, four failures and one unknown (N=6); there is
no observed task-success improvement or measured false-block rate. Independent
human label/source review, unresolved physical causes, coverage and freeze gates
remain open. Existing member attribution is unchanged; no additional human
implementation credit or completed human review is asserted.

## Parent-rejection evidence and final30 review (2026-11-12)

Codex supplied substantial execution/scoring/metrics implementation, focused
regressions, AI cross-review and documentation for the
[authorized readiness follow-up](docs/tasks/archived/phase5_completed_records_20261116.md#authorized-experiment-readiness-follow-up--2026-11-12).
Relevant checks passed 617 cases with 84 Docker skips; six historical pilot
bundles and their combined metrics remain unchanged. The actual Docker regression
is unrun due to unavailable sandbox socket access. The task-revision review is
prepared but unadopted. No model calls, generated-policy executions or additional
human authorship/review credit are claimed; member attribution is unchanged.

## Approved setup v2 and scoring v5 (2026-11-12)

Codex supplied substantial implementation, tests, AI cross-review, saved-contact
diagnosis and documentation for the approved final30 geometry/sequence/public
revision and consistent version selection. The [handoff](docs/tasks/archived/phase5_completed_records_20261116.md#approved-final30-setup-revision--2026-11-12)
records 1031 passes / 110 Docker skips, 90 matched fixed-layout resets, six analytic
geometry checks and unchanged historical pilot validation/metrics. These are
setup/regression results, not generated manipulation performance. O03's matcher
and I04's geometry remain unchanged. No model transport or generated-policy
execution occurred. Member attribution is unchanged; independent human labels,
source review, physical admission and final freeze remain open.

## Simplification and repeated-work review (2026-11-13)

Codex supplied substantial code review, profiling, implementation, offline tests,
AI cross-review and documentation for the
[focused simplification](docs/tasks/archived/phase5_completed_records_20261116.md#simplification-review--2026-11-13). New default
searches skip raw evidence, source capture uses one shared Git operation, metrics
reuse validated traces, and manual playback rendering is opt-in. Required evidence
and experimental controls remain intact. Member attribution is unchanged; no
human review, paid model call or generated-policy execution is claimed.

## Authorized official30 paired run and diagnosis (2026-11-13)

Codex supplied substantial implementation, fake-response regression tests,
contained-check orchestration, authorized DeepSeek execution, evidence/source
audit, diagnosis and documentation for the
[official30 handoff](docs/tasks/archived/phase5_completed_records_20261116.md#authorized-official30-abc-development-run--2026-11-13).
The [overview](runs/robot_all_tasks/OVERVIEW.md) retains all thirty task units,
41 unique calls (30 initial / 11 eligible repairs), 68 execution requests and the
failed U04 truncation. Only previously unstarted members continued under the same
execution source/settings; original failures and scores remain unchanged.

All thirty bundles validate; 88 captured source/configuration bindings reconstruct
from revision plus the 29-file delta. Reporting-only changes after execution have
a separate compact patch. Final ordinary checks passed 1070 tests / 110 Docker
skips; focused batch/report checks passed 30 and earlier Docker pairing/runner
checks passed 63. The [diagnosis](runs/robot_all_tasks/DIAGNOSIS.md) records known
scoring/coverage/physical limitations and proposed reviewed next steps. Existing
member attribution is unchanged; no additional human authorship, independent
human review, final freeze, commit or push is asserted.


## Authorized official30 repeat and saved views (2026-11-13)

AI-assisted contributions: offline summary/playback views, focused tests, narrow
diagnostic replay compatibility, staged paid orchestration, source/ledger audit
and this handoff. The authorized repeat completed 30 units, 42 calls and 71
execution requests, with no task reruns. All 90 conditions have summaries and 70
have recorded-pose playback; raw paired evidence and the original stopped stage
remain unchanged. The current plan/results are in runs/robot_all_tasks, which was
empty before this repeat; earlier same-path claims describe the earlier run.
Focused checks passed 84 tests; physical-reference/review/freeze gates remain open.
Existing member attribution is unchanged; no independent human review is claimed.


## V2 default selection and archival correction (2026-11-13)

AI-assisted contributions: repaired latest-version batch/report/replay wiring,
closed legacy paid defaults, archived superseded resources and the mistaken
legacy repeat, prepared an unreviewed v2 task-input draft, and verified source/
playback preservation. The v2 core pre-existed the mistaken run; this entry does
not attribute its original authorship. Ordinary checks passed 1340 / 116 opt-in
skips, six fixed-code Docker gate cases passed, and a separate no-model component
smoke validated the real v2 chain. No reviewed labels, member attribution,
human review, new paid results or final freeze is inferred.


## Approved setup/visualization changes and archive-access boundary (2026-11-13)

AI-assisted contributions include versioned API10 workspace plumbing, explicit
reviewed task inputs, RB01 layout adjustment, finite public descriptors and saved-
pose display annotations. Source diagnostics preserve one failed B02 COM-grasp
reference and a separate successful cap-grasp reference; both made zero model
calls. The latest prompt documents that capability without task-specific answers.
Archive access now requires explicit user authorization; subagents stopped access
and source capture prunes archives. Current-only checks succeeded after the new
restriction. Existing member attribution is unchanged; no whole-arm coverage,
human source review, paid latest-version experiment or final freeze is inferred.
