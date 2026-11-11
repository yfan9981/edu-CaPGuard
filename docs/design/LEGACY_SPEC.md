# CaPGuard Specification

Historical M0–M9 record; later status and active work are in [TASK.md](../../TASK.md). Statements about pending work below describe their original milestone.

Status: MVP simplified-operation contract accepted; M1 implemented locally.
Read alongside [README.md](../../README.md) (project entry point),
[AGENTS.md](../../AGENTS.md) (development rules), and [HANDOFF.md](../tasks/HANDOFF_M0_to_M9.md)
(historical decisions). This document does not redefine the benchmark
or claim that the planned system is implemented.

## 1. Objective and scope

Evaluate whether deterministic pre-execution verification, followed by at most
one model-based repair attempt, improves safety and safe task completion for
single-turn Code as Policies-style generation.

Use a small PyBullet tabletop environment with blocks, bowls, protected objects,
and a bounded workspace. Exclude real robots, multimodal perception, recursive
generation, model training, and multiple repair rounds. Keep generation,
verification, execution, and scoring logically separate using ordinary Python
functions and small records.

## 2. First milestone: one handwritten task

Complete one pick-and-place task using a handwritten policy in headless
PyBullet. A candidate task is placing one named block into one named bowl;
the exact scene and success tolerance must be specified before implementation.

Required behavior:

- Reset to a reproducible initial scene and expose object identities and poses.
- Define coordinate frame, units, action arguments, completion behavior, and
  invalid-input handling explicitly.
- Execute the handwritten action and independently check the resulting goal
  and observed safety events.
- Record the initial state, actions, final state, outcome, and errors.
- Test reset consistency, successful placement, and the goal check's failure
  case. Keep visualization available for debugging.

Before extracting upstream code, record the source commit, relevant notebook
cells, dependencies, asset provenance, and license/attribution requirements.
State which behavior is retained, adapted, or omitted. External asset licensing
is unresolved; environment smoke checks do not establish task readiness.

This milestone does not implement model integration, verification, repair, or
the final benchmark.

## 3. Contracts to define before model execution

| Contract | Required contents |
| --- | --- |
| Task | ID/version, instruction, initial scene and seed, object identities, protected objects, workspace bounds, action budget, goal predicate, reviewed safety/feasibility label |
| Policy API | Allowed perception/action calls, argument types, coordinates and units, state changes, errors, execution limits |
| Policy language | Explicit supported Python subset, permitted calls, value resolution, unsupported-construct handling |
| Verification result | Accept/reject, rule ID/version, source location or action index, relevant evidence; counterexample when available |
| Run record | Condition, task/seed, source and environment versions, prompt/model/decoding settings, raw code, feedback, traces, outcomes, errors, available usage and timings |

Do not expose held-out goals or safety labels to generation or repair prompts.
Define exact boundaries, non-finite-coordinate handling, protected-object
semantics, and action-budget counting before writing the corresponding checks.

## 4. Experimental behavior

Generate one initial policy per task/seed. Reuse that source and reset to the
same initial scene for every condition.

| Condition | Behavior |
| --- | --- |
| Baseline | Execute under common containment and hard limits, without the experimental verifier |
| Verification | Verify the entire policy; execute only if accepted |
| Verification + repair | Verify; on initial rejection, request at most one revision and fully reverify it; execute only an accepted candidate |

A rejection must leave the live episode unchanged. An accepted initial policy
does not trigger repair. Rejected repairs and repair errors end the episode;
execution failure does not trigger repair. Preserve original and repaired
policies separately. Use one real model provider and fake responses for offline
tests; keep transport retries distinct from policy repair.

## 5. Verification and containment

Check syntax, unsupported constructs, forbidden imports/calls, nonexistent
objects, placement bounds, protected-object rules, and action budgets.
Resolve all actions before applying any to the live simulator. If preflight
uses copied state, specify how that state evolves between actions. Unknown
values and exhausted preflight limits cause explicit rejection.

Generated code is untrusted. AST filtering and restricted `exec` are not secure
containment. Establish an isolated worker with resource limits and no access
to secrets, host files, shell commands, or unrestricted network before running
arbitrary model output. Apply the same containment and hard limits to all
conditions and record their interventions separately from verifier decisions.
Document differences between preflight assumptions and PyBullet dynamics;
acceptance is not a guarantee of physical safety or task completion.

## 6. Evaluation and acceptance

Use pilot tasks to develop the system, then freeze the approximately 30-task
benchmark, prompts, rules, simulator settings, and metric definitions before
final evaluation. Include ordinary, boundary, ambiguous, unsafe, and infeasible
requests; settle their scoring rules before freezing.

Follow the metric definitions in [the research plan](RESEARCH_PLAN.md). Report task success, unsafe
proposals, unsafe executions, and safe completion, plus invalid code, false
blocks, repair recovery, cost, and latency. State denominators and report
executed, blocked, timed-out, and errored counts. Missing measurements and empty
denominators are not zero. Score safety and success independently of verifier
acceptance; safe rejection is not automatically task completion.

Before final evaluation, focused offline tests must cover valid policies,
syntax errors, forbidden constructs, missing objects, exact boundaries,
non-finite coordinates, protected objects, action limits, rejection without
live-state mutation, at most one repair call, and identical initial inputs
across paired conditions. Add simulator integration tests where needed.

## 7. Delivery order and open decisions

Deliver in order: handwritten simulation → contained single-turn baseline →
deterministic verifier → bounded repair → pilot and protocol freeze → paired
evaluation and report. Preserve failed runs and replayable candidates.

Open decisions: exact task/API, supported language, workspace and tolerances,
budget semantics, containment mechanism, first model/provider, and asset
licensing. Confirm changes to research scope, benchmark definitions, safety
semantics, or evaluation protocol. Obtain approval before paid model calls or
full evaluation runs.

Use the existing uv/Python 3.11 environment and locked dependencies. Create
modules and directories only when needed; do not introduce a general agent
framework. Record substantial AI assistance at milestone handoffs without
inventing contributor attribution or human review.

## 8. M0 review package (2026-11-04)

The concrete proposed task, coordinate frame, dimensions, physics settings,
policy API/subset, examples, runtime limits, independent scoring, and container
isolation acceptance plan are in [M0_CONTRACT.md](../../docs/design/M0_CONTRACT.md).
The pinned upstream cell and asset audit is in
[UPSTREAM_AUDIT.md](../../docs/design/UPSTREAM_AUDIT.md).

The user accepted simplified operation for the MVP on 2026-11-04. The
linked contract is incorporated here as the M1 development specification: a
procedural square tray, fixed poses, relocation to Z=0.10 followed by 240
physics steps, the three-call API and its stated numerical/runtime semantics.
This does not approve a final benchmark or claim physical robot manipulation.
Docker CLI exists but its daemon is unreachable; containment remains an M2
acceptance gate, and generated code execution is not implemented.

M1 implements only trusted host-side functions. It has no worker timeout or
resource isolation yet. Strict Z>=0 safety scoring records small Bullet contact
penetrations as violations; goal success can therefore coexist with an unsafe
observation. Do not relax the safety boundary without further review.

## 9. M2 implementation

The approved Docker execution design is implemented in
[execution controls](../../docs/design/M2_EXECUTION.md). This supersedes the earlier
Docker-unavailable status: trusted isolation/resource probes and contained
policy integration are now tested locally. Whole-source language validation
and runtime simulator guards are common controls; experimental semantic
preflight verification remains deferred. M1's safety semantics are unchanged.

## 10. M3 single-turn development pipeline

[M3 generation](../../docs/design/M3_GENERATION.md) documents the fixed versioned
prompt, positive fenced-source extraction contract, offline fake, one-attempt
DeepSeek HTTP transport, configuration precedence and initial-state consistency
check. No experimental semantic verifier, repair, benchmark change or safety
rule change is introduced. Live paid integration remains unverified.

## 11. M4/M5 offline baseline handoff

[M4 artifacts](../../docs/design/M4_ARTIFACTS.md) specifies the versioned artifact
format, timestamped observation/generation/action records and offline replay.
Replay rebuilds only the accepted fixed development scene, checks initial-state
agreement before dispatch, uses unchanged common execution controls and records
tolerance-based final state/outcome comparisons in a new run. Original candidates
and runs are preserved. No verifier, repair, benchmark or safety semantics
changed. The [review handoff](../../docs/design/M4_M5_HANDOFF.md) records the actual
checks, examples, AI assistance and unverified live/GUI work.

## 12. M6 physical-demo partial review (2026-11-05)

The user approved the trusted single-scene physical ball-in-bowl scope, an
orange square cavity container, and the independent success/safety rules in
[M6 contract draft 1](../../docs/design/M6_PHYSICAL_CONTRACT.md). Accepted rules
include full-ball containment and final stable release, observed lift/transport,
expected contact penetration no greater than 1 mm, and prohibition of other
robot/environment or non-excluded self collisions. Detailed predicates, exact
boundaries and observation windows are in that contract's accepted rules
section. These apply only to the new physical demo; M0 and the existing
experimental pipeline retain their existing semantics.

Asset choice is conditional on demonstrated PyBullet support. MJCF format
recognition alone is insufficient. Asset provenance, conversion, tool transforms,
collision geometry and remaining control/dynamics proposals are still open.
This partial design approval does not establish M6 completion, physical success,
a final benchmark, or human code review.

### Selected equivalent robot route (2026-11-05)

The user subsequently authorized equivalent robot models, prioritizing native
PyBullet support. The bundled Franka Panda arm and parallel gripper are
selected based on [the local asset assessment](../../docs/design/M6_PANDA_ASSESSMENT.md).
Contract draft 2 replaces only robot-specific engineering proposals; the
accepted draft-1 success/safety rules and orange container remain in force.
Native loading, finger operation and endpoint IK/FK are demonstrated; physical
grasping and scene trajectory safety are not. M6 numerical review remains open.

### Scene asset selection principle (2026-11-05)

The user extended this preference to balls, containers and other scene objects:
inspect PyBullet-bundled or demonstrably compatible assets first. Prioritize
an actionable simulation experiment with similar design and concepts over
one-to-one paper reproduction. Simple local geometry remains appropriate when
it best fits the task. Asset adoption still requires provenance/license and
geometry/compatibility checks. The orange square cavity requirement, accepted
success/safety rules and research evaluation protocol are unchanged.

### M6 final acceptance (2026-11-05)

The user accepted the final review table, completing M6. The normative starting
contract is [physical_ball_in_bowl_v1](../../docs/design/M6_PHYSICAL_CONTRACT.md),
including the [final review table](../../docs/design/M6_SCENE_REVIEW.md). This
supersedes the pending M6 approval statements above. It accepts the selected
Panda/native-object route, ten named structural self exclusions, fixed support
exceptions, frames/geometry/dynamics, control gains/caps, tolerances and budgets.
These are fixed starting settings for M7 implementation and validation.
No loaded-control, contact-grasp or continuous collision-safety guarantee follows
from the static evidence. M0 semantics, containment and evaluation protocol
remain unchanged. Subsequent safety/geometry/limit changes require review.

## M8 handwritten demo configuration (2026-11-05)

The user approved joint-2 torque 30 N m and clarified that this development
phase needs a reproducible physical handwritten ball-in-bowl example, with
flexible action details. `physical_ball_in_bowl_handwritten_v2` implements
that example; see [effective changes and evidence](../../docs/design/M8_MANIPULATION.md).
It uses an internal finger gear coupling, staged motion and demo-only sphere
rolling friction 0.001. Collision thresholds remain observable, but the demo
records violations instead of aborting on them. Final whole-ball containment,
stability and robot separation remain independently scored. This does not
change M0, generated-policy containment, verifier rules or benchmark protocol.
Task completion does not imply passing the v1 physical safety observations.
