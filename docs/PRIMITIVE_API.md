# Current primitive API review — API19

Updated 2026-11-16. The user's requested grasp improvement is implemented in
[the isolated primitive worker](../cap_agents/workflow_policy_worker.py),
[registry API19](../softwares/primitives/registry.api19.json) and
[contract v18](../softwares/verifier/CONTRACT_V18.md). Only trusted code imports
packages; policies still execute entirely in the pinned resource-limited worker.

## One geometry-aware grasp attempt

`grasp(id)` queries current geometry and executes approach, descent, close and
vertical lift. Rounded shapes use COM; bottles use an observed upper slender cylinder centre. Other compound shapes use COM; upright single boxes use AABB
upper Z +6 mm. Approach/lift height is max(COM Z +120 mm, grasp Z +80 mm, 180 mm).
It requires a movable object narrower than 75 mm in world Y and an empty open
gripper. All endpoints and remaining shared budget are checked before motion.
No opening, attachment or retry is hidden inside the helper. It uses one query,
four primitive actions (five API calls total) and one helper invocation. All
expanded calls pass through normal verification and containment in A/B/C.

Use it when the documented route is suitable; check permissions and whole-robot
clearance first. Region placement still needs explicit transfer/lower/open code.
`close_gripper` retains its current-pose-only meaning, and `pick_place` retains
its existing eight-action plan. Contact criteria, physical controller, safety
rules, primary scorer and common limits are unchanged. API17 saved bindings do
not acquire the new helper. Generation v17 / repair v10 describe its use.

## Library ownership and simple color queries

Policies can use `math`, `colorsys`, `numpy`/`np`, `pandas`/`pd` and `shapely`
without writing imports. These are lazy facades over the existing allowlisted
exports, not unrestricted modules. Unused numerical packages are not loaded.
Explicit supported top-level imports remain valid. Filesystem/network/process
operations, reflection and shadowing these names remain forbidden.

Prefer `h, s, v = get_object_hsv(object_id)` for color filtering. The primitive
reads current public RGBA once and performs RGB-to-HSV conversion internally;
all three outputs are in [0,1], hue degrees equal `h * 360`, and alpha is ignored.
It supplies no named color label or task answer. Existing public purple thresholds
and all request semantics are unchanged. Direct `colorsys.rgb_to_hsv(r,g,b)` is
also available without imports. The helper consumes one query and one helper
invocation, with zero primitive actions, under the unchanged common budgets.

API16 and earlier retain their original explicit-import behavior and signatures.
Previous missing-import failures and their saved scores are not rewritten.

## Reviewed call contracts

| Primitive | Input / return | Accounting and limits |
| --- | --- | --- |
| `detect_objects()` | Exact current object IDs; excludes table | One read-only query; preferred inventory |
| `get_object_names()` | Legacy inventory including table | One query; table is not a movable object or a valid `get_object_info` target |
| `get_object_position(id)` | World COM XYZ in metres | One query; documented table sentinel remains historical compatibility |
| `get_object_info(id)` | Public geometry/state record | One query; world asset origin and COM differ; local component/interior frames are explicit |
| `get_object_hsv(id)` | Current observed HSV, each [0,1] | One info query plus one helper; no motion or hidden color classification |
| `get_task_context()` | Public rules and marked XY regions | One query; region IDs are coordinates, not graspable object IDs |
| `move_tcp(xyz)` | Three finite world metres; returns None | One action/API call; closed bounds X 0.20–0.65, Y −0.30–0.30, Z 0.015–0.40 |
| `grasp(id)` | One movable ID; returns None | One info query + four actions, five API calls, one helper; current geometry, no retry |
| `close_gripper(id)` | Exact movable object ID; returns None | One action/API call; current pose only; up to 480 steps for initial two-pad contact |
| `open_gripper()` | No arguments; returns None | One action/API call; opens and releases; no automatic placement correction |
| `has_two_finger_contact(id)` | Current simultaneous contact Boolean | One query; current contact does not establish future retention |
| `pick_place(source,target)` | Movable source, fixed bowl/plate; returns None | Two info queries + eight actions, ten API calls total, one helper invocation |
| `raise_error_message(reason)` | Nonblank string, at most 256 characters | Terminal normal refusal; zero API calls/actions; propagates through helpers |

Actions have no usable return value. Unsupported signatures and invalid IDs,
shapes, nonfinite coordinates or exceeded budgets stay explicit terminal errors;
the implementation does not silently rewrite a policy or retry a failed action.

## Controller/documentation consistency

Held motion uses tabletop-v10 with subgoals at most **0.010 m (10 mm)** apart.
Position arrival and IK checks use **0.005 m (5 mm)** tolerance. Orientation,
joint settling, contact checks and the shared 960-step budget remain fixed. Registry controller metadata and the actual spacing function
must agree on spacing and position tolerance, and the move description must
state the same values. Prompt
rendering rejects stale metadata or old 3 mm wording before a model request.
The materialized generation prompt must also equal the current dynamic rendering.

Signatures are checked against the actual policy namespace. Both the parent
preflight helper-event allowlist and the worker register `get_object_hsv`; its
underlying info query receives normal source tracking, copied-state uncertainty
checks, budget accounting and object validation.

## Physical limits retained

`pick_place` remains one deterministic attempt using observed initial geometry.
Its source world-Y AABB width must be strictly below 75 mm; its fixed route does
not decide task permissions, target fit, obstacle clearance or eventual success.
It does not regrasp, retry, attach objects or infer that a commanded move succeeded.
Grasp loss, controller exhaustion and safety telemetry remain separately visible.
Library/interface correctness does not certify every grasp or physical trajectory.

For an isolated verifier rejection witnessing `close_gripper` fail to establish
two-pad contact, repair requirements v3 ask the model to check approach, alignment
and the actual commanded contact waypoint before closure. No contact alone does
not establish the cause or that lowering is correct. A general TCP-to-pad
calibration is not supplied. Use the documented grasp primitive geometry rather
than inventing offsets for hand-written poses. Public COM/AABB
values, data shapes and source/call evidence are supplied in failure_focus and
public_geometry. Feedback v6 also retains observed helper arguments, safety action
context, public components and orientation. A witnessed failure inside grasp
requires examining that earlier segment; later transfer edits alone cannot fix it.
Repair v10 preserves the single complete revision after initial rejection and full
reverification. Historical repair-v7/requirements-v2 retains its lower-contact hint.

The scorer, task pack, safety boundaries and repair eligibility are unchanged.
This review authorizes no new model experiment. Fixed-policy isolated checks are
capability/regression evidence, not a replacement for the retained model results.

## API19 common motion capability

Bottle grasps select a public upper slender cylindrical component centre and rotate it from
asset frame; unsupported geometry rejects before motion. One query/four actions, no retry.
Bottle transport uses quintic progress with existing motor ceilings and a shared 960-step cap.
Other moves use checked joint waypoints. A shadow checks every link and an observed rigid
carried-geometry proxy against forbidden columns, with <=0.01 rad sampling and 1 mm planning
clearance. At most five routes are considered; this does not guarantee a path exists or certify
continuous collision freedom. Real objects remain contact-held. Controller stops are recorded
separately and apply equally to A/B/C; independent 5-degree safety and task scoring are unchanged.

Release feedback v7 preserves measured gap and fresh bottom geometry. The 100 mm
release ceiling is a safety limit, not a stable-placement height. Preceding commanded
TCP values are labelled commands, not measured TCP or hardware calibration.
