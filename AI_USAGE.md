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
plan in [TASK.md](TASK.md). No robot assets were downloaded, physical controller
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
