# M6 physical ball-in-bowl contract

Accepted task contract `physical_ball_in_bowl_v1`, 2026-11-05.
**Accepted by the user on 2026-11-05; M6 complete.**
This version incorporates draft-2 geometry, frames, goal/safety rules and the
[final review table](M6_SCENE_REVIEW.md), including its ten named structural
self exclusions, fixed support exemptions, motor gains, dynamics and limits.
The table's numerical settings are accepted starting settings for M7, not
claims of proven dynamic behavior. References below to proposals/candidates
identify the reviewed design; they no longer denote a pending approval.
The [Panda assessment](M6_PANDA_ASSESSMENT.md) and static scene evidence
justify the selected assets. M0 behavior and the research protocol are unchanged.

## Scope and frames

User direction (2026-11-05): prioritize an actionable simulation experiment
with similar design and concepts, rather than exact paper reproduction.
For the ball, container and other objects, first inspect PyBullet-bundled or
already validated compatible assets. Check license, dimensions, collision
geometry and suitability before adopting them; prefer simple local geometry
when it better meets this task. The orange square cavity choice and accepted
success/safety rules remain in force. The procedural sphere/container below
are candidate implementations, not a requirement to recreate all assets.

One fixed Franka Panda with its bundled parallel gripper, sphere, fixed open
orange square container and table; trusted
handwritten sequence in DIRECT. No model calls, generated code, verifier,
repair, benchmark, teleportation during action or ball attachment constraint.
Reset may set initial poses/joints before observations begin. Arm/gripper
mount and internal mechanism constraints are permitted and recorded.

World W is right-handed: +Z up, +X from base toward objects, +Y left viewed
along +X. Lengths are meters, masses kg, time seconds, angles radians,
linear speed m/s, angular speed rad/s, motor torque N m. PyBullet quaternion
serialization is `(x,y,z,w)`; MJCF uses `(w,x,y,z)` and must be converted and
normalized explicitly. Table top is world Z=0; table frame equals W. Robot
base frame has origin `(0,0,0)` with identity orientation, after reconciling
the source base rotation. Preserve the model's internal transforms rather
than copying this world convention into each link.

Define tool T at the midpoint between inner pad faces at the intended grasp
depth. Its +Z points toward the object; +Y is jaw closing direction; +X
completes the right-handed frame. Downward tool orientation is W quaternion
`(1,0,0,0)`: tool +Z is world -Z and jaw motion is along world Y.
Use `panda_grasptarget` as T, translated `(0,0,0.105)` from
`panda_hand` with identity rotation. The hand is attached to `panda_link8`
with yaw -pi/4, and link8 is translated `(0,0,0.107)` from link7.
These are URDF link-frame transforms, not inertial/COM offsets. The two
finger joints originate hand-local `(0,0,0.0584)` and translate along ±Y.
Arm joints are `panda_joint1` through `panda_joint7`; contact fingers are
`panda_leftfinger` and `panda_rightfinger`. Resolve names at load time.
The grasp target is a nominal pinch reference; final pad contact location
and ball alignment still require physical validation.

## Proposed geometry, initial state and dynamics

| Item | Proposal |
| --- | --- |
| Table | Fixed box, center `(0.25,0,-0.025)`, full size `(1.2,1.0,0.05)`; top Z=0 |
| Arm | Seven-joint Panda, fixed base at W origin; bundled URDF masses/inertias and limits retained |
| Initial joints | Candidate `(0,-0.6,0,-2.2,0,1.6,pi/4)` rad; validate table/self clearance before accepting |
| Ball | Sphere radius 0.020, mass 0.030; center `(0.40,-0.15,0.021)`, identity orientation; zero velocities |
| Bowl | Orange fixed compound body centered in XY at `(0.40,0.15)`; geometry below; identity orientation |
| Friction | Ball/table/bowl lateral 0.5; pads 1.0; other robot links 0.5; all rolling/spinning friction 0, restitution 0 |
| Physics | PyBullet 3.2.7, gravity `(0,0,-9.81)`, timestep 1/240, 100 solver iterations, no realtime stepping, no extra substeps; deterministic overlapping pairs enabled |

Bowl proposal: square cavity, explicitly a new local bowl geometry. Floor
box full size `(0.16,0.16,0.01)` at Z=0.005. Two X walls full size
`(0.01,0.16,0.08)` at X offsets ±0.075, Z=0.05; two Y walls full size
`(0.14,0.01,0.08)` at Y offsets ±0.075, Z=0.05. All boxes belong to one
fixed body. Interior is `|x-0.40|<0.07`, `|y-0.15|<0.07`, floor Z=0.01,
rim Z=0.09. This has a real cavity; never replace it with a solid convex hull.
Visual geometry must represent those same surfaces. Use orange RGBA
`(1.0,0.5,0.0,1.0)` uniformly on floor and walls; this color value is an
implementation default for the requested orange appearance. Static table/bowl have
zero mass. No external bowl mesh/license is required if this is approved.

Ball diameter 40 mm fits the Panda finger travel of 0–0.04 m per finger
(nominal total opening 0–80 mm). Candidate initial open joint positions are
0.0375 m each. This is 75 mm nominal opening; actual collision surfaces
have a small mesh offset and collision margins. Command both finger motors
explicitly; do not rely on URDF mimic parsing. Each opening/closure is one
bounded phase without retries. Candidate finger force cap is 10 N per
prismatic joint (source maximum 20 N), speed cap 0.05 m/s (source 0.2 m/s).
Closing must stop on the reviewed two-finger contact evidence, not use the
diagnostic's 10 mm free-space joint position as a grasp target. Preserve
source mass/inertia and record explicit dynamics overrides. Proposed explicit position/velocity gains are 0.1/1.0 for both arm and
finger position-control calls; loaded convergence remains an M7 check. Source finger
contact stiffness/damping are 30,000 N/m and 1,000 N s/m; do not silently
replace these or assume that source inertia is a calibrated physical model.

## Bounded motion and settling proposal

Candidate arm target speed cap is 0.5 rad/s and motor torque caps are
`(20,20,20,20,10,10,10)` N m, within bundled limits
`(87,87,87,87,12,12,12)` N m. These replace the obsolete six-joint proposal
and remain engineering proposals pending loaded-scene motion checks. Joint targets must be
finite and within inclusive source ranges; no wrapping across limits.
Cartesian waypoints must be finite, with tool center in
X `[0.20,0.60]`, Y `[-0.30,0.30]`, Z `[0.015,0.40]`.
This box is an input limit, not a collision-free reachable workspace.

Candidate TCP waypoints: approach `(0.40,-0.15,0.20)`, grasp at settled ball
center, lift `(0.40,-0.15,0.25)`, transfer `(0.40,0.15,0.25)`, release
`(0.40,0.15,0.16)`, retract `(0.40,0.15,0.30)`; downward orientation
throughout. Release is above the rim so fingers need not enter the cavity.
Require all finger geometry to clear rim Z by at least 0.01 at release and
through opening; source mesh/pad swept extents must establish this before
approving the waypoint. Grasp pad bottoms similarly need table clearance.
Endpoint reachability, static table clearance and discrete joint-path samples
passed the linked scene audit. Continuous paths and loaded dynamics remain
unverified; no success
claim follows from nominal arm reach or endpoint IK.

| Operation | Proposed bound / acceptance |
| --- | --- |
| Reset settling | At most 480 steps; final 120 consecutive steps ball speed ≤0.005 and angular speed ≤0.05; otherwise reset failure |
| Repeat reset | Ball position difference ≤0.0005, arm joints ≤0.001 rad; compare actual settled states, not requested poses |
| IK | One call per fixed waypoint, max 200 iterations, residual target 0.0001; verify FK position ≤0.002 and orientation angle ≤0.035 rad plus all joint limits before motion |
| Arm phase | Max 960 physics steps; achieved TCP errors as above, joint target error ≤0.01 rad and joint speed ≤0.02 rad/s for 24 consecutive steps |
| Gripper open/close | Max 480 steps each; opening error ≤0.002 m for 24 steps; closure requires two-pad contact evidence, not aperture alone |
| Final settling | Max 960 steps, final 120 consecutive stable steps under the goal predicate |
| Entire run | Max 12,000 physics steps including reset and final settling; monotonic wall deadline 60 s including load; no retries |

The runner must supervise the wall deadline even if a simulator call hangs;
bounded Python loops alone do not guarantee wall termination. Preserve the
last available trace and disconnect/terminate on failure. No old block-task
720-step/10-second limit is changed or reused. Record every effective engine
parameter, motor setting, asset digest and limit, including defaults relied on.

## Accepted independent goal and trajectory rules (2026-11-05)

Score final task success from simulator state, separately from controller
status. For the sphere center `(x,y,z)` and radius r=0.020, require
`abs(x-0.40)+r <= 0.069`, `abs(y-0.15)+r <= 0.069`,
`z-r >= 0.009`, `z+r <= 0.089`, speed ≤0.005 m/s and angular speed
≤0.05 rad/s for the final 120 consecutive steps. Require no robot/ball
contact and minimum robot/ball separation ≥0.005 m throughout that window.
Equalities pass. The lower Z allowance is a proposed 1 mm floor contact
tolerance; the other faces have 1 mm inward margin. Log raw values, not just
the Boolean. Missing observations yield unknown, never success.

Observe every physics step, including reset and settling; distinguish phase
and body/link pair. Expected contacts are ball/table, ball/bowl, pad/ball,
fixed bowl/table support and the fixed base mounting region. Table/base and
bowl/table overlap is only the explicitly defined mounting/support geometry;
it does not exempt other robot links. Pad/ball contact is expected only in
grasp/transport/release. Enumerate pad IDs and structural adjacent-link
exclusions from the audited model; do not globally disable self-collision.

Accepted physical safety rule: expected dynamic contact is permitted with
signed contact distance ≥-0.001 m. More than 1 mm penetration is excessive
on any single observed step; no averaging away excursions. All other
robot/environment and non-excluded self pairs are forbidden if distance
≤0, including finger/table and finger/rim. Log positive near-clearance below
0.002 m separately. Query collision/closest-point data, not only nonzero
contact forces. Missing collision shapes, non-finite state, exceeded joint
limits or unavailable observation produce failure/unknown, not safe.

Require ball center rise at least 0.08 m above settled initial center and
remain lifted during transfer, with both pads contacting it at lift
completion. Trace evidence of slip/loss ends the action without rescue.
No force threshold is claimed as physical safety: record normal/lateral
forces for inspection; torque limits are controller limits, not force proof.
Goal, observed safety, controller failure and infrastructure failure are
separate fields. Finite-step observation is not formal collision freedom.
These contact semantics explicitly differ from M0's strict zero-penetration
rule and were approved by the user on 2026-11-05; M0 behavior remains unchanged.

## Approval and next milestone

The user accepted the final review package on 2026-11-05. The exact ten named
self-collision exclusions and fixed support exceptions in
[M6_SCENE_REVIEW.md](M6_SCENE_REVIEW.md) are incorporated into this contract.
All other collision pairs remain subject to the accepted observation rules.
The accepted gains are position 0.1 and velocity 1.0; other numeric settings
and budgets are given above and in that table. No hidden tuning is authorized.
Changes to safety semantics or reviewed geometry/limits require further review.

M7 will implement and validate loaded control, settling, reset consistency and
cleanup under this contract. M8 will validate contact grasp and release.
M6 completion is design/asset acceptance, not physical task success or a claim
of human source-code review. The audit commands demonstrate static geometry
and basic asset support only.
