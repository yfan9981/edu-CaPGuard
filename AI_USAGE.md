# AI assistance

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
