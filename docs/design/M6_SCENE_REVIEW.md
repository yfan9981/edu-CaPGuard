# M6 scene geometry evidence and final review

Recorded 2026-11-05. Final decision table accepted by the user; M6 complete.
The approved table and structural exclusions are incorporated into
`physical_ball_in_bowl_v1`. Measurements remain static diagnostic evidence.
Task scope, orange container, goal and contact rules were already approved.
No controller, physical grasp or loaded-motion success is claimed here.

## Object choice after inspecting bundled candidates

Inspected installed PyBullet 3.2.7 `sphere_small.urdf`, `sphere2.urdf`,
`tray/traybox.urdf` and `tray/tray.urdf` before selecting scene geometry.
Their file hashes and the exact diagnostic script hash are in
[M6_SCENE_INPUTS.json](M6_SCENE_INPUTS.json); existing uv.lock pins the
source distribution. No third-party object source/geometry was copied.

- sphere_small uses radius 0.03 m, mass 0.1 kg, textured mesh visuals and
  different friction/inertia. sphere2 uses radius 0.5 m, mass 10 kg. Both
  could be adapted but would need explicit scaling/dynamics overrides.
  A native `GEOM_SPHERE` at reviewed radius 0.02 m and mass 0.03 kg is
  simpler, uses analytic collision geometry and needs no texture asset.
- traybox has a 0.6 m floor and inclined walls; tray uses mesh collision.
  Neither directly matches the requested 0.14 m square cavity with vertical
  orange walls. A compound of five native `GEOM_BOX` shapes is clearer and
  preserves an open cavity without mesh-convexification ambiguity.

Select the native sphere and box compound. These are established PyBullet
primitives, not an attempt to reproduce paper objects. The new definitions
are project-authored; no extra object license, dependency or mesh is needed.
The diagnostic renders matching orange floor/wall visual boxes; GUI appearance
has not been inspected. Table and sphere have collision geometry only in
this diagnostic; final scene visuals belong to M7.

## Reproducible diagnostic

Command: `.venv/bin/python -m experiments.probe_physical_scene`.
Raw output is preserved in [M6_SCENE_PROBE.json](M6_SCENE_PROBE.json).
The script loads the audited Panda with self-collision enabled in a private
DIRECT world, builds the proposed scene and queries actual collision shapes.
No physics steps occur. Joint resets are kinematics inspection, not robot
motion. The ball stays at its initial position during all robot samples;
transported-ball clearance is not evaluated. A separate ball reset tests the
cavity and then restores its initial position. No action rescue is involved.

| Check | Actual observation |
| --- | --- |
| Initial ball/table gap | 1 mm |
| Ball inside cavity at `(0.4,0.15,0.031)` | Nearest bowl surface 1 mm away; cavity is not filled by a convex hull |
| Home and six waypoint snapshots | No robot/bowl or non-base robot/table intersections |
| Open collision-shape finger gap | 72.785 mm, versus 40 mm ball diameter |
| Grasp at initial center Z=0.021 | Minimum finger/table distance about 12.829 mm |
| Release aperture samples | Joint positions 0, 0.01, 0.02, 0.03, 0.0375, 0.04 m per finger |
| Release finger minimum AABB Z | At least 0.148808 m, about 58.808 mm above rim |
| Release finger/bowl distance | At least 63.951 mm across opening samples |
| Six straight joint segments | 21 samples each, endpoints included; no nonstructural self overlap or forbidden environment intersection at those samples |
| Sampled non-base robot/table distance | Minimum about 12.829 mm |
| Sampled robot/bowl distance | Minimum about 64.627 mm |

Only the documented sequence of IK solutions was sampled. Other branches,
continuous intervals, motor lag, deflection, gravity and ball dynamics are not
covered. Opening samples are discrete; continuous release rim clearance also
has a conservative bound because prismatic axes are nearly horizontal and
finger-bottom Z exceeds the rim by over 58 mm at both travel extremes.
Do not turn sampled geometric clearance into a claim of safe execution.

## Structural exclusions for review

Raw closest-point queries expose overlapping joint/attachment meshes even
when the importer ordinarily suppresses adjacent collision response. Propose
only these ten named self pairs (unordered) as structural exclusions:

- `panda_link0`/`panda_link1`
- `panda_link1`/`panda_link2`
- `panda_link2`/`panda_link3`
- `panda_link3`/`panda_link4`
- `panda_link4`/`panda_link5`
- `panda_link5`/`panda_link6`
- `panda_link6`/`panda_link7`
- `panda_link7`/`panda_hand` (rigid mount through geometry-free link8)
- `panda_hand`/`panda_leftfinger`
- `panda_hand`/`panda_rightfinger`

These are immediate physical joint or rigid-mount neighbors, not arbitrary
pairs chosen to mask a failed trajectory. All observed self overlaps in this
audit belong to these pairs. Do not exclude finger/finger or nonadjacent arm
pairs. At M7 load time resolve names, assert joint/parent relationships and
apply explicit pair filters; keep non-excluded pairs observed by closest-point
queries. The probe itself does not apply these filters or hide raw overlaps.

The only mounting exemption is fixed `panda_link0`/fixed table: current raw
mesh penetration is about 1.033 mm. It is structural, not an allowed dynamic
contact under the 1 mm rule. Bowl/table is likewise a fixed support pair.
Do not exempt moving robot links or ball contacts. Missing physical collision
shapes remain errors; geometry-free link8 and grasp target are reference frames.

## Final decision table

| Remaining decision | Concrete proposal | Evidence or subsequent validation |
| --- | --- | --- |
| Object assets | Native 20 mm sphere and orange five-box cavity, dimensions in contract draft 2 | Bundled alternatives inspected; actual cavity and fit queried |
| Frames and starting poses | Panda TCP and home plus table/ball/container poses in draft 2 | Static initial clearance and endpoint checks above; repeat reset settling is M7 |
| Collision exclusions | Exactly ten named self pairs and fixed support pairs above | Raw pairs retained; no forbidden sampled overlap |
| Physics | Gravity -9.81, 1/240 s, 100 solver iterations, deterministic pairs, no substeps/realtime | Proposed fixed settings, not validated dynamics |
| Contact dynamics | Draft-2 friction and retained source finger stiffness/damping; explicitly set restitution and rolling/spinning friction | M7 must log effective dynamics, including mesh margins; no hidden tuning |
| Controller caps | Draft-2 seven torque caps, 0.5 rad/s arm; 10 N/finger and 0.05 m/s fingers | Within asset limits; loaded performance remains M7 work |
| Initial motor gains | Position gain 0.1, velocity gain 1.0 on arm/fingers, explicit per motor call | Conservative starting proposal, not physically calibrated |
| Budgets and tolerances | Draft-2 IK, phase/reset/settling bounds; 12,000 total steps and 60 s supervised wall limit | Fixed acceptance limits, not timing or convergence guarantees |

Final approval accepts these as the M7 starting contract, not as proven
physics behavior. Failure at the fixed settings must be recorded; any later
safety/geometry/limit change requires review. M7 will implement and validate
bounded movement, motor tracking, reset repeatability and cleanup. M8 will
validate contact grasp, ball transport/release and independent outcomes.
