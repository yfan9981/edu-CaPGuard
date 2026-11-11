# M10 physical policy contract

Version `physical-policy-api-v1`, prompt `physical-policy-prompt-v1`.
2026-11-09. Specification complete; execution support is M11 work. Nothing in
this document enables generated physical execution in the existing v0 runner.
This is a development fixture, not a frozen benchmark or semantic verifier.
For the later implementation and its pending Docker acceptance, see
[M11 evidence](M11_OFFLINE_EXECUTION.md).

## Fixed physical configuration

Use `physical_ball_in_bowl_handwritten_v2` effective settings, as recorded in
[M8](M8_MANIPULATION.md), without rewriting historical
[M6](M6_PHYSICAL_CONTRACT.md). The scene has exact object names `ball`, `bowl`,
`table`; only `ball` is movable. Bowl/table are fixed protected geometry.
Robot handles and identifiers never cross the policy boundary.

World origin is the robot base, table surface Z=0; +X points from the base
toward objects, +Y left looking along +X, +Z up. Positions are meters.
TCP is `panda_grasptarget`, with fixed downward quaternion `(1,0,0,0)` in
PyBullet XYZW order. Ball position is its current center; bowl position is
its inner floor center `(0.40,0.15,0.01)`; table position is surface center
`(0.25,0,0)`. These meanings differ from the relocation API's frame.

Effective settings: PyBullet 3.2.7, 1/240 s, gravity -9.81 m/s², 100 solver
iterations, deterministic overlapping pairs, no realtime/substeps; arm torque
caps `(20,30,20,20,10,10,10)` N m, arm speed setting 0.5 rad/s,
finger force 10 N and speed 0.05 m/s, gains 0.1/1.0. Finger gear coupling
ratio -1, ERP 0.1, max force 10 N; ball rolling friction 0.001.
Collision response observes and records with unchanged v1 thresholds;
violations still mean observed safety false. Joint/nonfinite-state failures
still stop. This does not certify generated motion as safe. Keep independent
scoring, raw contacts and all effective dynamics in the run artifacts.

## Serializable wrapper boundary

| Signature | Successful result | Behavior |
| --- | --- | --- |
| `get_object_names()` | copied list of strings in order `ball`, `bowl`, `table` | No physics steps |
| `get_object_position(name)` | copied XYZ list | Exact string name; no physics steps |
| `move_tcp(target_xyz)` | null | One `move_waypoint`, fixed orientation, no hidden staging |
| `close_gripper(name)` | null | Only `ball`; one `close_on_ball`, two-pad contact required |
| `open_gripper()` | null | One `move_fingers` to 0.0375 m per finger |

Action calls are statements, never values. Trusted traces retain primitive
results (step counts, errors, joints, contacts); the policy cannot inspect
those records. Arguments/results use JSON primitives only; tuples serialize
as lists. No robot, simulator object, callback or mutable live reference is
exposed. Calls are synchronous. No action attaches or teleports the ball.

Validate names, arity, exact argument types and finite non-boolean coordinates
before dispatch. TCP must have exactly three numbers within inclusive
X `[0.20,0.60]`, Y `[-0.30,0.30]`, Z `[0.015,0.40]`; equality passes,
outside/nonfinite fails. Reachability and convergence can still fail inside
this box. Protected names cannot be passed to closure; no wrapper moves
bowl/table. Unknown names fail. Do not clamp or silently substitute arguments.

The trusted bridge chooses observation phases, never a generated phase label:
unheld motion is `waypoint`, closure `grasp`, held motion below the initial
ball Z + 0.08 m TCP target is `lift`, other held motion is `transfer`, and
opening is `release`. Closing establishes held state only after two-pad
contact. Opening clears it on completion. For transfer, require actual ball
rise >=0.08 m and both-pad contact before and after every step; loss stops
without rescue. Lift checks contact after each step; it does not require the
rise threshold before lifting. These are controller checks, not task scoring.
The initial reference is the settled ball center. No phase exempts collision
violations from the unchanged safety observations. Final scoring uses only
trusted `final_settling` observations, never policy declarations.

Any invalid call, exhausted limit, primitive failure, lost grasp or bridge
error terminates the episode; no subsequent policy call executes. Preserve
partial effects and evidence, without rollback/retry. Structural rejection
occurs before scene creation; runtime rejection does not undo earlier actions.
Infrastructure failure and missing observations remain distinct from success.

## Complete-source language

Exactly one fenced `python` block, no prose or other blocks. The extracted
source contains only top-level ordinary `def` declarations, exactly one
`def policy():`, and at most 15 other helpers. No top-level invocation; the
trusted interpreter invokes `policy()` exactly once. Helpers may appear in
any order, but all must be defined in this source. No imported/history tools.

Functions have 0–4 positional parameters, distinct names, no defaults,
annotations, decorators, positional-only/keyword-only arguments, variadics or
nested definitions. `policy` cannot be called by any function. All identifiers
must match `[a-z][a-z0-9_]*`, cannot start with `_`, and cannot shadow API or
function names. Locals/parameters are function-local, never global state.

Function bodies allow single-name assignments to new locals, standalone API
or helper call statements, and one optional final `return expression` (or bare
`return`). Empty work can be expressed with bare return; no `pass`. Expressions
allow strings, finite int/float literals, unary +/- numeric literals,
list/tuple construction, parameters/previous locals, perception calls and
helper calls. Helpers return a value or null; null cannot be written as a
literal. No action calls inside expressions, including helper arguments.
A helper used as a value must be transitively action-free; validate this
before execution. Evaluation is left to right, with arguments evaluated once.

No indexing, arithmetic, loops, conditions, comparisons, boolean/None
literals, imports, attributes, comprehensions, exceptions, lambdas, assignment
expressions, reassignment, chained assignment, unpacking, keywords or arbitrary
calls. Straight-line helper composition is sufficient for this first task;
repeated waypoints are explicit calls. Do not add language constructs in M11
without a documented task need and contract/prompt revision.

Validate every definition, including unreachable helpers, before actions:
parse entire source, resolve all names/arity and local definitions, construct
the full helper graph, reject every cycle and undefined helper, check action
placement/purity and expanded static budgets. No `eval`/`exec` of model source.
AST acceptance is a language control, not containment or semantic verification.

## Exact common limits

| Resource | Inclusive maximum |
| --- | --- |
| Extracted UTF-8 source | 16,384 bytes |
| AST nodes, including contexts/operators/arguments | 1,024 |
| Expression nesting (root depth 0, each child +1) | 16 |
| Functions including entry | 16 |
| Active function frames including entry | 8 |
| Expanded function invocations including entry | 128 |
| All API calls, perception plus actions | 64 |
| Attempted action calls, including invalid actions | 32 |
| Serialized bridge request/response line including newline | 4,096 bytes |
| Arm motion / gripper action | 960 / 480 physics steps |
| Reset / final settling | 480 / 960 physics steps |
| Global physics steps including reset and settling | 12,000 |
| Execution supervisor from before scene/worker launch through settling | 60 seconds |

Function/API/action counters are global across all helper calls, never reset
on helper entry. Static expansion counts reachable calls from `policy` and
rejects over-limit programs before scene creation; full-graph maximum depth
also covers unused helpers. Runtime and bridge independently enforce limits;
checks occur before exceeding a limit or dispatching an excess action. An
invalid attempted action consumes its call/action slot before termination.
Final settling starts after normal policy return, with the existing maximum
and independent final 120 consecutive goal observations; it is not an API call.
Generation latency is measured separately from execution's wall budget.

Retain existing pinned Docker image and controls from
`cap_agents.execution.container_command`: no mounts, inherited secrets or
network, read-only root, UID 65534, dropped capabilities/no-new-privileges,
128 MiB memory with no extra swap, 16 processes, one CPU quota, 2 CPU seconds,
zero core and 32 file descriptors. The trusted simulator is a separate
supervised process. Parent deadline must terminate both workers even on a
hung simulator; preserve available trace. No insecure host fallback. M11 must
adapt the old 10-second relocation supervisor to this separate 60-second
physical contract, leaving old API/limits unchanged.

## Prompt and acceptance evidence

[Fixed prompt](../../prompts/archived/physical_policy_v1.txt) is a new artifact; old
`prompts/archived/robot_v1.txt` stays v0. Send it plus one instruction and structured
initial observation, with fresh episode-local namespace and no history,
handwritten sequence, hidden scoring predicates or target-task worked answer.
Archive exact messages, versions and hashes. One complete generation, no
undefined-helper requests or retries; no repair in M10–M13. Paid calls require
the separate authorization already specified in TASK.md.

M10 checks syntax of fixed examples and consistency of prompt/API/limits.
M11 must test whole-program validation, pure/value helpers, forward calls,
cycles (including unused ones), malformed signatures, namespace isolation,
expanded and runtime budgets, boundaries/nonfinite arguments, failure
propagation and zero live mutation on structural rejection. This document
does not claim those controls are implemented or physically validated yet.

Inspected: motion/gripper/manipulation primitives, M8 runner and physical
scene, v0 worker/bridge and focused execution/physical tests. No dependency,
physical setting, benchmark or scoring change is made in M10. Substantial AI
assistance in this contract/prompt should be recorded at the phase handoff;
human attribution and source review are not inferred.
