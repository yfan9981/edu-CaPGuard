# Physical Robot Task Plan: M6–M9

Status: M6–M9 complete (2026-11-05) under the user-clarified handwritten v2
example scope. Original v1 safety observations remain false at release impact.
See [M9 handoff](../../docs/design/M9_HANDOFF.md) for checks and remaining limits.
M7 headless evidence is recorded in docs/design/M7_CONTROL.md. The user
confirmed GUI inspection of robot appearance and basic environment setup on
2026-11-05; grasp/transport dynamics remain unverified.

## 1. Goal and relation to the completed phase

Update 2026-11-05: the user authorized an equivalent model and prioritized
native PyBullet support. The selected route is now the bundled Franka Panda
with its parallel gripper; see [assessment](../../docs/design/M6_PANDA_ASSESSMENT.md).
Earlier UR5e/Robotiq requirements below describe the initial plan and are
superseded for robot selection. Task objective and accepted safety rules hold.

Initialize a fixed-base Franka Panda arm with its bundled parallel gripper in
PyBullet and complete one trusted, handwritten action: pick up a ball and
place it inside a bowl. Use physical gripper contact, arm motion, and release.
Do not relocate the ball during the action or attach it with a hidden fixed
constraint to substitute for grasping.

The user requested this next phase and designated `hardwares/` for robot
scripts. The previous phase established the offline single-turn pipeline,
common containment, simplified block relocation, independent scoring,
artifacts, and replay. Its historical plan and evidence are archived in
[the M0–M5 task record](../../docs/tasks/TASK_M0_to_M5.md).
Live DeepSeek integration remains unverified. The user has inspected robot
appearance and basic scene setup in the physical demo GUI.

This phase approaches the original CaP tabletop demo's robot configuration;
it is not a full paper reproduction. The ball-in-bowl task is a local
development test, not an asserted original-paper benchmark. Keep the old
block/tray pipeline and its contract available for regression checks.

## 2. Scope and small implementation boundaries

User direction (2026-11-05): prioritize an actionable simulation experiment
over a one-to-one reproduction of the paper. For balls, containers and other
scene objects, inspect assets bundled with PyBullet or already demonstrated
to work with it first. Select by task suitability, explicit collision geometry,
license and actual local support, not visual similarity to the paper. Use
simple locally authored geometry when it is the smallest suitable solution.
Keep the requested orange square cavity container and accepted success/safety
rules unless a change is explicitly reviewed. Asset preference does not imply
that an installed asset is automatically suitable, licensed or validated.

- One simulated arm, one gripper, one ball, one fixed bowl, and one table.
- Fixed initial poses and one handwritten grasp/transfer/release sequence.
- Structured simulator state; no vision model, live LLM request, generated
  policy execution, experimental verifier, repair, or benchmark evaluation.
- Headless `DIRECT` execution for checks; optional GUI for manual inspection.
- Reuse Python 3.11, PyBullet, NumPy, pytest and existing artifact helpers where
  appropriate. Justify additions before introducing dependencies.
- Keep robot asset loading, joint/IK control, and gripper scripts in
  `hardwares/`. Starting with M8, expose basic robot actions in
  `softwares/primitives/` and compose task actions such as grasp/lift in
  `softwares/tools/`, following the user's requested hierarchical function
  organization. Keep scene/reset responsibilities in `simulate_lab/`, the
  trusted demo and scoring in `experiments/`, and tests in `tests/`.
- Use ordinary functions and small records. Add only files needed by a working
  milestone; do not create a hardware abstraction framework.

Suggested files, subject to actual implementation needs:

| Location | Responsibility |
| --- | --- |
| `hardwares/panda.py` | Load arm/gripper, identify joints and tool frame, bounded motion |
| `simulate_lab/ball_scene.py` | Table, physical bowl, ball, fixed reset and snapshots |
| `softwares/primitives/` | Basic bounded motion and gripper actions using the hardware controller |
| `softwares/tools/` | Composed grasp/lift/transfer/release functions using primitives or other tools |
| `experiments/run_ball_in_bowl.py` | Trusted sequence orchestration and artifact output |
| `experiments/ball_scoring.py` | Independent final goal and trajectory observations |
| `tests/test_ball_in_bowl.py` | Focused headless integration and failure cases |

These are proposed paths, not existing commands or implemented modules.
Asset placement should follow the M6 license/size review; do not assume
upstream archives can be redistributed.

## 3. Ordered milestones

### M6 — Audit assets and review the physical contract — complete

The user accepted the final review table on 2026-11-05, including the ten
named structural self-collision exclusions, fixed support exemptions and
remaining physical/control parameters and budgets. The accepted starting
contract is [physical_ball_in_bowl_v1](../../docs/design/M6_PHYSICAL_CONTRACT.md),
incorporating the [final review table](../../docs/design/M6_SCENE_REVIEW.md).

Selected assets: bundled PyBullet 3.2.7 Panda and native sphere/box-compound
geometry with an orange cavity. The original UR5e/Robotiq/Drive route was
rejected; its audit remains historical, not an open gate for the selected route.
Asset provenance/hashes and native support checks are recorded in the
[Panda assessment](../../docs/design/M6_PANDA_ASSESSMENT.md). Static scene evidence
covers home, six endpoints, aperture samples and 126 joint-path samples.
Latest actual tests: 93 passed, 16 skipped; diff checks passed. These are
geometry/asset checks, not loaded-motion or grasp-success evidence.

- [x] Start from the pinned upstream audit in
  [UPSTREAM_AUDIT.md](../../docs/design/UPSTREAM_AUDIT.md). Audit original UR5e/Robotiq candidates and selected Panda/native
  object alternatives for availability, origin, license, redistribution requirements,
  mesh references, units and compatibility before downloading or vendoring.
  Record source versions/checksums, notices and modifications. Unresolved
  licenses remain a blocker to using those assets; propose alternatives for
  review rather than silently swapping the robot.
- [x] Draft `docs/design/M6_PHYSICAL_CONTRACT.md` with a distinct task/version
  identifier, world/table/base/tool frames, meters, joint units, tool
  orientation, object and collision geometry, masses, friction, gripper
  opening/force, joint limits, explicit initial poses, and physics settings.
- [x] Propose numerical tolerances and limits after inspecting the actual
  assets: reset/settling, IK convergence, joint motion, per-phase step limits,
  total steps and wall time. Keep every controller loop bounded.
- [x] Specify reachable ball/bowl poses and a ball diameter compatible with
  the gripper aperture and fingers. Specify bowl inner geometry and a release
  point that avoids finger/rim collisions. A bowl must have a real cavity.
- [x] Define independent goal and safety observations. Expected finger/ball,
  ball/table and ball/bowl contact must be distinguished from forbidden
  collisions and excessive penetration, using explicit reviewed tolerances.
  Do not copy or silently relax the old strict penetration rule.
- [x] Obtain review of numerical contract and changed physical/safety semantics
  before implementing them; update SPEC.md only with accepted decisions.

**Acceptance met:** selected asset use is justified and the final numerical
and physical/safety contract was accepted by the user. M0 remains unchanged.
M7 must validate loaded control, reset settling and cleanup under these fixed
starting settings; M8 must validate physical manipulation. Design approval
does not establish dynamic safety or human source-code review.

### M7 — Initialize and move the robot without a grasp

- [x] Load the fixed-base arm and gripper; check asset/joint/link identities,
  coupling of gripper joints, collision shapes, limits and tool transform.
  Fail explicitly on missing assets or incompatible joints.
- [x] Build and reset the ball/bowl scene with named objects and fixed poses.
  Record actual post-settling state and relevant dynamics settings.
- [x] Implement bounded joint control and end-effector waypoint movement using
  IK; check joint limits and achieved pose rather than assuming IK succeeded.
  Use motor control and physics stepping for action motion.
- [x] Test headless loading, repeated reset within reviewed tolerances,
  gripper open/close and one reachable waypoint. An unreachable target must
  fail within a fixed limit with useful diagnostics and clean disconnection.
- [x] Provide optional GUI inspection of the same scene; record whether it
  was actually inspected. GUI availability is not a headless-test result.

Evidence: [M7 control handoff](../../docs/design/M7_CONTROL.md). Optional GUI entry
point is implemented. The user confirmed inspecting robot appearance and
basic environment setup on 2026-11-05; this does not establish grasp success
or a human source-code review.

**Acceptance:** the arm/gripper initializes reproducibly and moves through a
bounded trusted control path. No ball manipulation success is claimed yet.

### M8 — Complete one physical ball-in-bowl action

Organization accepted from user direction (2026-11-05): basic actions belong
in `softwares/primitives/`; composed actions belong in `softwares/tools/`.
Tools may call primitives or other tools through ordinary explicit functions.
These first M8 functions are trusted handwritten code. This organization
models hierarchical composition; it does not introduce runtime model helper
generation, recursive generation, a tool registry or additional repair calls.
Keep low-level asset/joint/IK/motor details in `hardwares/`, scene state in
`simulate_lab/`, and independent scoring/run records in `experiments/`.
M7 bounded action loops have been moved to `softwares/primitives/motion.py`
and `gripper.py`, with callers/tests updated. Hardware retains IK and motor
commands. Tools depend on primitives/hardware, never experiment runners;
execution results remain separate from independently scored task success.

- [x] Implement the trusted sequence: approach above ball, descend, close,
  lift, transfer above bowl, descend to the reviewed release pose, open,
  retract, and settle. Use fixed waypoints for this one scene; no general
  motion-planning dependency or automatic retry is needed.
- [x] Observe grasp/lift and transport using actual ball pose, gripper state
  and available contact data. A failed grasp ends explicitly; do not rescue
  it by teleportation, hidden attachment, retry or altered physics settings.
- [x] Score success independently from controller return status: after
  release/retraction and settling, the whole ball is inside the bowl's
  reviewed inner region, has acceptable speed, and is no longer held by
  the gripper. Use collision geometry and reviewed tolerances.
- [x] Record trajectory safety observations through physics steps, not just
  final state. Keep task success, observed safety, controller failure and
  infrastructure failure distinct. Do not claim formal collision freedom.
- [x] Save a unique run bundle with task/source/asset versions, initial/final
  poses, joint/gripper settings, physics and limits, phase events, contact or
  collision observations, independent outcome, timing and failures. Do not
  assume the old block-specific replay/schema supports the new task.

**Scope update (2026-11-05):** the user approved flexible action details for
a reproducible handwritten example. The v2 demo uses staged motion, internal
finger coupling, joint-2 torque 30 N m, rolling friction 0.001 and collision
observations without termination. Independent goal criteria are unchanged;
observed safety remains false at release impact. See the M8 evidence above.

**Acceptance under this clarified scope met:** at least one recorded headless physical grasp/transfer/release
completes with independent outcome evidence; failures remain inspectable.
One demonstration establishes functionality, not an experimental success rate.

### M9 — Verify and hand off

- [x] Add focused tests for reset, waypoint failure, bounded control loops,
  successful contact-based grasp/release, and independent negative scoring
  (ball outside bowl or still held). Cover cleanup after a failed phase.
- [x] Run the new headless checks and existing offline suite. Run existing
  Docker checks when available and report skips honestly; do not change
  containment limits to accommodate an unrelated physical demo.
- [x] Provide a checked command for the trusted demo and GUI inspection only
  after those entry points exist. Record exact passed/failed/unrun checks,
  artifact locations and remaining contact/dynamics limitations.
- [x] Update README, HANDOFF, AI_USAGE and CONTRIBUTIONS factually. Preserve
  existing member attribution; do not claim human review without confirmation.

**Phase done:** licensed/audited assets, reviewed contract, bounded arm/gripper
control, one observed physical ball-in-bowl completion, independent scoring,
repeatable headless checks and a reviewable handoff.

## 4. Review decisions and subsequent work

Review M6's exact geometry, frames, physical settings, contact/safety rules,
and limits before implementation. If upstream assets cannot be used, review
an explicit replacement proposal. The current draft supplies no invented
numerical guarantees or unverified run commands.

Connecting this physical primitive to generated policies is a later decision:
it requires a versioned API/task contract, supervised execution limits,
containment regression, and compatible artifact/replay behavior. The existing
720-step/10-second block-task limits must not be silently carried over or
increased. Verification and at most one repair remain later research work;
no benchmark or evaluation protocol is changed by this planning phase.
