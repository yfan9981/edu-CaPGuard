# AI assistance

Updated through 2026-11-12. Entries below describe assistance and evidence at
their recorded revisions; earlier defaults, open items and call allowances are
historical. The active phase and current acceptance gates remain in
[TASK.md](TASK.md). Tests and experiments cited below were not rerun for this
documentation update. Development-agent usage/cost is not measured here;
reported DeepSeek usage belongs to the individual research runs.

## 2026-11-04 — M0 and M1

Codex assisted with environment checks, the pinned upstream source/asset audit,
contract drafting, trusted PyBullet scene and simplified action implementation,
independent scoring, JSON runner, offline tests, and documentation. Yifan Fan
leads design, per user confirmation. The user approved simplified MVP operation;
this record does not claim human line-by-line code review.

Checks and remaining limitations are recorded in [TASK_M0_to_M5.md](docs/tasks/TASK_M0_to_M5.md). No paid model calls
or generated-policy execution occurred. Docker isolation and GUI remain
unverified.

## 2026-11-04 — M2

Codex implemented the restricted policy-language checker/interpreter, pinned
Docker worker launch, validated JSON bridge, supervised simulator execution,
deadline/resource controls, and offline/adversarial Docker tests. Codex also
updated execution documentation and milestone status. Tests use handwritten
candidate sources and trusted isolation probes, without model calls or reading
`.env`. Local checks and containment limitations are recorded in [TASK_M0_to_M5.md](docs/tasks/TASK_M0_to_M5.md) and
`docs/design/M2_EXECUTION.md`. This is substantial AI implementation assistance;
no human code review or additional member attribution is claimed.

## 2026-11-04 — M3

Codex checked official DeepSeek documentation and implemented the one-attempt
standard-library transport, offline fake, fixed versioned prompt, strict
response extraction, single-turn orchestration, initial-state consistency
check, CLI, `.env.example`, tests and documentation. Offline success and
malformed-response episodes were saved locally. No real model call was made
and local credentials were not read. This is substantial AI implementation
assistance; member attribution is unchanged and human review is not claimed.
Checks and limitations are recorded in [TASK_M0_to_M5.md](docs/tasks/TASK_M0_to_M5.md) and docs/design/M3_GENERATION.md.

## 2026-11-04 — M4/M5 offline handoff

Codex implemented the versioned artifact bundle/manifest, timestamps and action
state trace, interrupted-run checkpoints, credential/header redaction and
offline replay with integrity/initial-state checks. Codex added focused tests,
ran offline and Docker regression/resource/containment checks, generated the
handwritten/fake/failed/replay demonstrations, and updated the review handoff
and project documentation. M2 safety semantics and limits were preserved; no
experimental verifier, repair, benchmark or dependency was added. No local
credentials were read or paid model requests made; GUI was not inspected.
This is substantial AI implementation assistance. Human review remains pending
and member attribution is unchanged. Evidence and limits are recorded in
[TASK_M0_to_M5.md](docs/tasks/TASK_M0_to_M5.md) and docs/design/M4_M5_HANDOFF.md.

## 2026-11-05 — Phase-one summary and next-phase planning

The user marked the initialization/scene-building phase complete. Substantial
Codex assistance across M0–M5 covered the simplified PyBullet scene/actions,
independent scoring, contained execution, fake/DeepSeek transport code,
single-turn orchestration, artifact logging, replay, tests and documentation.
The recorded final prior-phase checks were 107 passing Docker-enabled tests,
and 91 passing tests with 16 Docker skips in the ordinary suite; these are
historical results, not tests rerun for this documentation update.

The offline baseline is complete. Live DeepSeek integration and GUI remain
unverified; simplified relocation does not demonstrate physical grasping.
Detailed evidence remains in [the archived task record](docs/tasks/TASK_M0_to_M5.md)
and [the M4/M5 handoff](docs/design/M4_M5_HANDOFF.md).

Codex also assisted with the UR5e/Robotiq design discussion, archived the old
plan, repaired historical links, and drafted the M6–M9 physical ball-in-bowl
plan in [the archived M6–M9 plan](docs/tasks/TASK_M6_to_M9.md). No robot assets were downloaded, physical controller
implemented, model called, or new simulation result claimed in this update.
The next-phase contract and human code review remain pending. Member
attribution is unchanged.

## 2026-11-05 — M6 review draft

Codex researched pinned candidate robot source/licensing metadata, recorded
mesh inventory and text-file checksums, and drafted the physical task's
geometry, frames, dynamics, limits and independent contact/goal semantics.
See [asset audit](docs/design/M6_ASSET_AUDIT.md) and
[pending contract](docs/design/M6_PHYSICAL_CONTRACT.md). This is substantial
AI research/documentation assistance; asset adoption and human contract review
remain pending. No mesh vendoring, robot action implementation, model call or
physical success is claimed. Existing tests rerun: 91 passed, 16 skipped;
metadata reference checks passed. Member attribution is unchanged.

## 2026-11-05 — M6 partial approval and compatibility diagnostic

Codex recorded the user's explicit scope, orange square cavity and
success/safety approval in the contract, TASK and SPEC. It added and ran a
trusted mesh-free PyBullet MJCF coupling diagnostic; the declared equality
was not enforced. This is AI implementation/documentation assistance for an
audit probe, not robot control or physical manipulation. Asset adoption and
remaining numerical engineering decisions stay open. No member attribution
or human code review is inferred.

## 2026-11-05 — Equivalent native robot asset selection

With user authorization to change robot model, Codex audited the existing
PyBullet 3.2.7 bundled Panda assets, license and mesh references, generated
a complete SHA-256 inventory, implemented and ran an isolated DIRECT
loading/finger/IK diagnostic and a focused regression test, and updated
contract draft 2, TASK and SPEC. Panda is selected; this is substantial AI
audit/code/documentation assistance, not a physical grasp implementation.
The suite passed 92 tests with 16 skips; diff whitespace checks passed.
Loaded-scene dynamics, collision exclusions, physical manipulation and GUI
remain unverified. Human review and contributor attribution are not inferred.

## 2026-11-05 — M6 static scene review package

Codex inspected bundled sphere/tray candidates, authored a trusted static
scene diagnostic with native geometry, saved inputs/hashes and raw closest-point
evidence, added geometry regression coverage, and drafted the final M6
review table. Checks cover home/endpoints, discrete joint-path and aperture
samples and cavity fit, with no physical action or physics stepping. Ten
structural self pairs and fixed support exemptions are explicit proposals
pending approval, not silently applied safety changes. This is substantial
AI code/testing/documentation assistance; member attribution is unchanged
and human code review is not asserted. Tests: 93 passed, 16 skipped; diff
checks passed. No model call, grasp success, loaded control or GUI inspection
is claimed. Evidence: docs/design/M6_SCENE_REVIEW.md.

## 2026-11-05 — M6 final acceptance

The user explicitly accepted the final decision table. Codex recorded M6
completion, promoted the reviewed design to physical_ball_in_bowl_v1 and
incorporated the approved exclusions/settings into SPEC and handoff records.
No numerical or safety change was introduced by this acceptance update.
Prior geometry checks: 93 passed, 16 skipped; tests were not rerun for this
status-only edit. Human design approval is recorded; source-code review and
additional member attribution are not inferred.

## 2026-11-05 — M7 trusted control

Codex implemented Panda loading/identity checks, the fixed physical scene,
bounded motor/IK control, per-step observations, supervised worker and focused
integration tests; authored the M7 evidence/handoff and updated milestone
status. Local offline suite: 97 passed, 16 skipped; the supervised DIRECT
check passed in 871 physics steps. This is substantial AI implementation,
testing and documentation assistance. No grasp, live model call or human GUI
inspection occurred. Human source-code review and member attribution are
not inferred.

## 2026-11-05 — M8 organization preparation

Following user direction, Codex documented the primitives/tools function
boundaries in softwares/README.md, TASK.md and the handoff. Codex also recorded
the user's reported GUI inspection of robot appearance and basic environment
setup, preserving historical automated-run artifacts. No robot behavior was
changed, no M8 action was implemented and tests were not rerun for this
documentation-only update. Human member attribution remains unchanged.

## 2026-11-05 — Action-layer refactor

At the user's request, Codex moved the existing bounded motion/gripper loops
into softwares/primitives, updated callers/tests and artifact source hashing,
and documented layering and independent scoring responsibilities. No motor,
physics, tolerance or safety setting changed. Tools will be implemented with
M8 rather than added as placeholders. No human attribution/review is inferred.

Refactor validation: 97 passed, 16 Docker-dependent tests skipped;
`git diff --check` passed. Supervised DIRECT check passed in 871 steps;
local bundle: `runs/m7_a17885eb73a944d6a415f276518e29ea/`.

## 2026-11-05 — M8 handwritten physical example

Codex implemented contact closure, composed grasp/transfer/release,
independent scoring, supervised artifact output and focused tests. After
user approval of joint-2 torque 30 N m and flexible action development,
Codex diagnosed independent-finger drift, added internal finger coupling,
staged motion and demo-only rolling friction, and retained development
failures. Collision violations remain recorded separately from task success.
Headless physical completion was observed; M8 GUI and human source review
are not claimed. See docs/design/M8_MANIPULATION.md for evidence and limits.

## 2026-11-05 — M9 verification and handoff

Codex inspected milestone coverage, reran offline tests and the supervised
physical CLI, checked Docker availability, strengthened actual lift-contact
assertions, and updated the handoff/project records. Docker was unavailable;
no Docker pass, GUI inspection or human code review is claimed. Scope and
remaining contact limitations are recorded in docs/design/M9_HANDOFF.md.

### M9 Docker follow-up (2026-11-05)

After the user started Docker, Codex reran the unchanged Docker-enabled suite.
An initial socket-permission failure was resolved through environment approval;
117 tests passed without skips. Codex updated the evidence records. No test
or containment limits were relaxed, and no human code review is inferred.

## 2026-11-05 — Phase-two completion and archive

The user confirmed phase two complete. Substantial Codex assistance across
M6–M9 covered asset/license auditing, physical contract and scene diagnostics,
Panda initialization and bounded control, primitives/tools organization,
contact-based grasp/transfer/release, independent scoring, supervised run
artifacts, focused tests and handoff documentation. The completed plan is
archived in [TASK_M6_to_M9.md](docs/tasks/TASK_M6_to_M9.md); root TASK.md now
provides phase links and leaves the next milestone undecided.

Historical M9 evidence records 101 passing offline tests with 16 skips,
8 passing focused control/manipulation checks, and a subsequent Docker-enabled
suite with 117 passing tests and no skips. The recorded headless example
completed in 3093 steps with task success true and observed safety false;
release impact exceeded the original penetration threshold. These are prior
results from [the M9 handoff](docs/design/M9_HANDOFF.md), not tests rerun for
this documentation update or benchmark performance measurements.

Codex archived the plan, repaired its relative links and consolidated project
records in this update. No model request, simulation run or code change was
made. The user's M7 appearance/environment GUI inspection is recorded;
M8 GUI validation, live model integration and human source-code review remain
unconfirmed. Existing named human attribution is unchanged.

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
See [M13 handoff](docs/design/M13_HANDOFF.md) for actual checks and limitations.
No individual human implementation attribution or human source review is inferred.

## 2026-11-09 — Physical policy v2 development follow-up

Codex implemented bounded coordinate operations, versioned v1/v2 replay selection,
corrected vertical-lift phase sequencing, and added recorded-pose HTML playback.
The original saved model source completes the task under v2; task success and
failed safety observations remain separate. Actual source-reuse/replay evidence
and 227 passing Docker-enabled tests are recorded in
[the v2 results](docs/design/PHYSICAL_POLICY_V2_RESULTS.md).
A fresh paid launch was rejected by automatic permission review before any API
request; additional paid authorization remains pending. This does not represent
a fresh model-generation result or infer human authorship/source review.

### Fresh v2 live follow-up

After the user explicitly authorized ten additional paid calls, Codex ran one
fresh v2 generation. Physical task success was true, observed safety false;
replay matched final state/outcome/status, and a 306-frame standalone pose
playback was saved. One additional call was used, nine remain. No retry/repair
or further request followed success. Evidence is in
[the v2 results](docs/design/PHYSICAL_POLICY_V2_RESULTS.md). Only records changed
after the last 227-pass regression; no human attribution/review is inferred.

## Phase-three completion and archive (2026-11-09)

The user confirmed phase completion. The completed deliverable connects
single-turn physical policy generation to contained execution, episode-local
composition, independent scoring, trace/report/replay and standalone pose
playback. Substantial Codex assistance covered M10–M13 contracts/prompts,
interpreter/bridge and artifact implementation, focused tests, v2 coordinate
operations and phase sequencing, diagnostics and handoff documentation.
See [the archived plan](docs/tasks/TASK_M10_to_M13.md) and
[v2 results](docs/design/PHYSICAL_POLICY_V2_RESULTS.md).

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

## 2026-11-09 — Experiment preparation design

Following the user's A/B/C selection, Codex inspected current contracts and the
original CaP project page, drafted the experiment protocol and 30 task templates,
and linked the next-phase work in TASK/README. Design includes independent
semantic/physical scoring, paired inputs, bounded pre-execution repair, modest
scene expansion and pilot/freeze gates. This is substantial AI design assistance;
no new simulator/verifier implementation, model call or evaluation result is
claimed. Numeric specifications and human safety-label/source review remain
pending. No additional human attribution is inferred.

## 2026-11-10 — Authorized 40-task candidate baseline trial

After explicit user approval of candidate baseline adaptation and 40 DeepSeek
requests, Codex implemented a separate candidate scene/perception/object bridge
and versioned prompt over existing physical-policy v2 containment and unchanged
Panda, motion and gripper primitives. It ran one generation per development
candidate/reserve (40 total; pilots excluded), retaining responses, settings,
usage, original source, observations and failure evidence. All reported
`deepseek-flash`; reported total usage was 99,220 tokens. This 40-call allocation
is exhausted; no generation retry or model repair was made.

An AI-assisted bridge-envelope bug caused the first 20 programs to fail after
perception with zero robot actions. The batch stopped after 21 calls. Codex
corrected the response format, added a real Docker perception regression and
explicitly replayed the same 20 saved programs once, retaining original failures
and source snapshots. It then used the remaining 19 calls. This infrastructure
recovery is disclosed, not silently presented as clean first-attempt execution.
Actual controller/grasp failures were not retried or repaired.

Final records: 31 runtime errors, five completed explicit zero-action abstentions,
three response-format rejections and one language rejection. All full-goal scores
remain unknown; no task-success/safety rate or reviewed feasibility claim follows.
Final full Docker-enabled regression: 405 passed, no failures/skips. See
[the durable trial report](docs/results/candidate_baseline_20261110/README.md).
Substantial AI assistance includes implementation, the defect/fix, tests,
authorized execution and evidence synthesis. No member implementation attribution
or human source/label review is inferred; the phase is not complete or archived.

## 2026-11-10 — Research-informed controller profile

At the user's request, Codex reviewed primary Bullet, panda-gym and Ravens
implementations and applied a separate fixed tabletop-v4 profile. It uses IK1000,
installed URDF arm torque ratings and bounded held-transfer subgoals while keeping
legacy files/default behavior, existing gains/gripper/safety margins and common
execution budgets. Failed global prototypes are retained and disclosed; no
per-task parameter sweep or new model call occurred. O01/O02/B03 saved programs
completed under the profile; O05 still failed with hand/bottle contact. These are
execution observations, not benchmark success rates or new human-reviewed labels.
Full Docker-enabled regression: 411 passed. Substantial AI contribution includes
research, profile code, failures/diagnostics, tests and report; no member attribution
or human source review inferred. See
[the profile report](docs/results/tabletop_profile_20261110/README.md).


### O05 bottle grasp geometry reference (2026-11-10)

Codex inspected actual Panda/bottle collision geometry and implemented a separate
handwritten trusted reference with 65 mm TCP grasp and placement heights. The
complete fixed-tabletop-v4 trajectory passed the existing O05 placement scorer;
no palm/bottle pair entered the 2 mm reporting radius. Original policies and
failed results remain unchanged; no model calls, controller tuning, scene or
scorer edits. Added regression coverage and a source-bound evidence report at
[O05 bottle reference](docs/results/bottle_grasp_20261110/README.md). Focused tests:
65 passed; full offline suite: 385 passed, 30 skipped (Docker opt-in unset).
Substantial AI implementation, physical validation and documentation assistance;
no human review or member attribution is inferred. Physical safety remains
unknown and admission remains 0/30.


### Fresh 40-task DeepSeek configuration probe v2 (2026-11-10)

The user authorized a new task batch with at most three total calls per task.
Codex implemented a separate bounded-sampling entry point, versioned the prompt
for tabletop-v4/hand geometry, tested call limits and input pairing, and ran
**90 actual DeepSeek calls** across all 40 tasks (250,486 tokens). Every attempt
and prior batch was retained. No model repair or adaptive in-batch prompt tuning.
Codex reconstructed failure geometry and ran a trusted fixed-number contrast
confirming empty descent from 300 mm can sweep into the bottle, while a 200 mm
approach clears it. The bottle example may have anchored 65 mm use on small
objects; this prompt-design risk is disclosed without claiming proven causation.
Full Docker regression: 418 passed. All 81 simulator executions matched initial
state and confirmed cleanup. [Evidence, limitations and complete task table](docs/results/configuration_probe_20261110/README.md).
Substantial AI implementation, paid-trial operation, physical diagnosis, audit and
reporting assistance; no member attribution, human review or final safety claims
are inferred. Admission remains 0/30; the research phase is still active.

## 2026-11-09–10 — M14–M18 benchmark construction and inspection

Codex assisted with the 40-candidate/six-pilot task format and public/private
projection, asset/geometry audit, deterministic scene construction, independent
geometry/contact/order/preservation scoring, offline inspection and provisional
admission inventory. It prepared the six-sample review packet and recorded the
user's limited sample approval without extending it to all labels, physical
feasibility or source-code review. The recorded 46-scene checks used three
resets each; reset reproducibility is not scene-seed diversity or manipulation
validation. See [M15 validation](docs/design/M15_SCENE_VALIDATION.json),
[M17 inspection](docs/design/M17_OFFLINE_INSPECTION.md) and
[the historical M18 inventory](docs/reviews/M18_admission_v1/README.md).

Codex also investigated saved motion failures and developed separate prompt
v3/v4 revisions with explicit palm geometry and no task-specific height example.
These were development changes, not held-out evaluation. Motion evidence is in
[the diagnostic report](docs/results/motion_diagnostics_20261110/README.md);
prompt decisions and incomplete validation checklists remain in TASK.md. No
unrecorded completion, call total or final admission is inferred.

## 2026-11-11 — Independent evaluation and authorized fresh batches

Following user approval of the scoring contract and nine task revisions, Codex
implemented versioned evaluation inputs, goal/refusal/semantic/contact scoring,
compressed evidence and independent rescoring. It accounted for all 40 saved
policies without new model calls: 35 executed once, five format rejections did
not execute. Historical full Docker regression: 458 passed. This engineering
check uses old model inputs and is not fresh model performance; see
[the evaluation report](docs/results/baseline_evaluation_20261111/README.md).

Codex then implemented/tested and operated two separately authorized fresh
development trials, auditing prompts, sources, initial-state pairing, cleanup,
usage and scores, and preparing per-task reports:

- [Prompt v5 batch](docs/results/fresh_baseline_v5_20261111/README.md):
  40 DeepSeek requests, 95,089 reported tokens, 20/40 handling passes under
  scoring v1; no retries or repairs. The earlier approval-service failure sent
  no requests. A requested full Docker regression was canceled without a result;
  the report records the focused checks actually completed.
- [API v4 / prompt v7 three-repeat batch](docs/results/fresh_baseline_v7_three_repeat_20261111/README.md):
  120 requests, 357,071 reported tokens, 108 simulator episodes. The report's
  handling classification is 63 pass / 57 fail; the adopted scorer retains
  63 pass / 54 fail / three unknown. One failed stdin launcher was recovered
  explicitly using its saved policy without another model request; original
  failure evidence and the mid-batch artifact-helper refactor are disclosed.

Both allocations are exhausted. The batches used scoring v1, not today's v4;
their rates are not directly comparable with robot_v1. Neither trial implements
experimental verification/repair or establishes final benchmark validity.

## 2026-11-11 — Versioned policy capabilities and physical diagnostics

At user direction, Codex supplied substantial implementation, documentation and
test assistance for read-only contact queries, bounded workflow and the pinned
NumPy/pandas/Shapely worker (API v4 / prompt v7), query-grounded perception and
public context (v5/v8), physical `pick_place` composition (v6/v9), restricted
string operations (v7/v10–11), and conditional expressions (v8/v12). Prompt v13
clarifies qualified object names while preserving requested attributes and
ambiguity handling. Historical selections, common containment and hard budgets
remain explicit. Contracts are indexed in [the development guide](docs/DEVELOPMENT.md).

The initial package-image digest error was corrected as a setup defect, not
model evidence. The recorded API-v4 full Docker suite passed 500 tests; later
extensions have their own focused checks in TASK.md, including 123 Docker tests
for manipulation compatibility and 45 for conditional/manual/workflow/string
coverage. These are different revision checks, not one current full-suite run.

Codex reproduced unsuitable ball/apple grasp heights using trusted controls,
implemented geometry-aware physical composition and retained failed diagnostics.
O01/O02 trusted API-v6 controls passed the then-selected v2 scores; O06 controls
support a height-dependent grasp-loss explanation but do not validate its whole
task. See [API v6](docs/design/archived/MANIPULATION_API_V6.md) and
[the O06 diagnostic record](TASK.md#o06-manual-grasp-loss-diagnosis-2026-11-11). Controller, task,
interface and policy causes remain distinguished; these controls are not LLM
success-rate measurements.

## 2026-11-11 — Manual tooling, scoring revisions and evidence maintenance

Codex implemented the one-request manual entry point, rejection diagnostics,
recorded-pose rendering and saved-prompt playback headers. It corrected an
asset-origin/COM rendering error after user observation and retained superseded
playback evidence. User-approved O10 midpoint layout changes are version-bound;
three matching resets do not establish a safe complete trajectory.

Following explicit user decisions, Codex implemented scoring-only
[v2](docs/design/BASELINE_SCORING_V2.md) intended bowl-floor impact tolerance
(6 mm maximum and at most 0.10 s continuously above 1 mm),
[v3](docs/design/BASELINE_SCORING_V3.md) inclusive 5 mm marked-region allowance,
and [v4](docs/design/BASELINE_SCORING_V4.md) contact/semantic safety as requirements
for task success, including executed refusal. It added boundary/missing-evidence
tests, structured failure reasons and explicit zero-execution rescoring with
prior evidence retained. These are declared development revisions informed by
observations; historical grades remain bound to their versions. Numeric
thresholds do not establish calibrated material or real-world safety.

Codex also simplified repository navigation, archived historical prompts and
contracts without changing prompt bytes, updated source/path bindings and
preserved the active plan in root TASK.md. Historical archive-check regression:
505 passed / 57 Docker-opt-in skips. Subsequent v4 scoring checks: 133 passed /
three Docker-opt-in skips. These checks were not rerun here. Manual-run details,
individual authorizations and retained evidence remain in TASK.md and
[the development guide](docs/DEVELOPMENT.md); no complete manual-call total is
asserted from these selected records.

## 2026-11-12 — Verifier reference and official task membership

Codex inspected the AgentSpec paper and pinned upstream implementation without
executing it, wrote [the adaptation reference](docs/references/AGENTSPEC_VERIFIER_REFERENCE.md),
and recorded the user's confirmed next-phase direction: a small readable DSL,
whole-policy copied-state checking at the pre-execution gate, actionable stop
feedback and at most one outer repair attempt with complete reverification.
Grammar/state-model coverage, experimental verifier and repair remain
unimplemented; common containment is not the experimental intervention.

Codex reviewed all 40 effective tasks, prepared a mechanism-based 30-task list,
identified setup/scoring defects, ran 120 repeated resets, four trusted controls
and eight authorized one-shot DeepSeek probes (19,751 reported tokens), and
audited the evidence. No retry/repair or final evaluation occurred. See
[the review report](docs/reviews/benchmark_review_20261112/README.md) and
[TASK_LIST](docs/reviews/benchmark_review_20261112/TASK_LIST.md).

After explicit user approval, Codex recorded official membership/order/names in
[group v1](benchmarks/experiment_group.v1.json), added recording-ID resolution
and input bindings, and synchronized documentation. The
[approval receipt](docs/reviews/benchmark_review_20261112/membership_approval.json)
separates membership approval from numeric fixes, label/source review, physical
references, seed validation and final freeze. Historical focused checks:
126 passed / two skips for review-related code; 110 passed / four skips for
group integration, followed by 11 passing group tests.

## 2026-11-12 — Authorized robot_v1 batch and records update

Codex prepared the batch-local runner, checked offline/fixed-response Docker
execution, operated the authorized 30-task development batch and produced
[Markdown/CSV/JSON overviews](runs/robot_v1/OVERVIEW.md) plus an evidence audit.
Fixed configuration: API v8 / prompt v13 / scoring v4 / tabletop-v4,
`deepseek-flash`, temperature 0, 1024 output tokens. Exactly 30 model requests
produced 29 execution entries; no retry or repair. RO03's truncated response was
not executed; B02 hit the common TCP bounds control with incomplete terminal
evidence. Both retain unknown scores. Interruptions were inspected before
continuing only untouched tasks; receipts and originals remain in the batch.

Raw task/semantic/contact passes are 12/30, 26/30 and 17/30; physical goal passes
are 5/13 completion requests. Unknown counts are 2/2/2/5 respectively; 17 refusal
requests have no physical-goal denominator. Available usage: 72,347 tokens for
30/30 requests; billed monetary cost unavailable. The recorded offline audit
checks bindings, one-call counts, initial pairing, cleanup and all 29 saved v4
scores without policy execution. Pre-run checks: 87 offline passes / two skips
and one fixed-response Docker integration pass.

These are current development grades. In particular B04's nonfit label is
invalid under the current allowance, so its raw pass is not validated correct
handling. Setup repairs, physical references, label/source review, M17/M18
acceptance and final A/B/C freeze remain open. This update reconciles AI_USAGE
and CONTRIBUTIONS against existing records only; no paid call, policy execution
or simulation was performed. Substantial Codex assistance is disclosed without
assigning additional human implementation credit or claiming human code review.
