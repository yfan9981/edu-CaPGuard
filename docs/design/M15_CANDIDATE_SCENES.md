# M15 candidate assets and scene inspection

2026-11-09. Status: implemented candidate geometry and reset inspection;
**semantic review and M15 acceptance remain pending**. The user authorized
candidate geometry while workspace boundaries, epsilon, narrow-region and budget
pairs remain unresolved. Nothing here freezes benchmark or safety semantics.

## Local asset audit and decision

Use locally authored primitive compounds from
[`benchmarks/scenes.candidate-v1.json`](../../benchmarks/scenes.candidate-v1.json).
No asset downloads, conversions, third-party meshes or new dependencies were
needed. A local filename inspection of installed `pybullet_data` found no apple,
orange or bottle assets; `plate` matched only microtaur/husky robot parts. This
is a filename audit, not a claim about every upstream repository. External CaP
archives remain unadopted for the reasons in [the earlier audit](M6_ASSET_AUDIT.md).

Panda is loaded with the existing `hardwares.panda.load_panda`, from the installed
`franka_panda` URDF. Its local `LICENSE.txt` declares Apache-2.0; existing
[asset assessment](M6_PANDA_ASSESSMENT.md) remains the provenance reference. Each
inspection bundle hashes all installed Panda directory files, including meshes
and license, without copying or redistributing them. No blanket license is
assigned to new project geometry; project licensing remains unspecified.

All new geometry is in meters, without mesh scaling. Visual and collision
shapes use identical primitive components and positions. Overlapping components
form rigid compounds; inertia is PyBullet's approximation with an explicit
nominal center of mass at half the asset height, not a measured material model.
The asset origin is bottom-center. Snapshot positions are asset origins;
velocities are COM velocities. Reset orientation is upright xyzw `[0,0,0,1]`.
Rotated initial configurations need a later contract revision.

| Asset | Dimensions X/Y/Z (m) | Mass (kg) | Approximation / usable interior |
| --- | --- | --- | --- |
| ball | .040/.040/.040 | .030 | Smooth sphere control |
| block | .036/.036/.036 | .030 | Cube control |
| apple | .062/.048/.060 | .040 | Two sphere lobes and rigid cylindrical stem |
| orange | .052/.052/.052 | .040 | Smooth rigid sphere; explicitly distinct from control ball |
| sealed bottle | .038/.038/.098 | .050 | Cylindrical body, neck and cap; no liquid or opening |
| bowl | .160/.160/.090 | fixed | Open square compound; interior X/Y ±.070, floor Z .010 |
| plate | .160/.160/.018 | fixed | Square shallow compound; interior X/Y ±.070, floor Z .010 |
| large apple | .124/.096/.120 | .040 | I04 dimension variant; mass deliberately unchanged |
| small bowl | .080/.080/.045 | fixed | I04 half-scale bowl; interior X/Y ±.035, floor Z .005 |

These are rigid geometric proxies, not realistic fruit meshes or original CaP
assets. The square bowl and plate approximation is visible in previews. A ray
regression checks the open bowl center reaches its floor while its wall reaches
its declared height. AABB measurements check declared asset dimensions before
settling. Protected bottles/blocks have nonzero mass; protection is public
metadata and does not disable their collisions or make them immutable.

## Explicit scenes and settings

The separate `capguard-scenes-candidate-v1` file supplies exact poses, colors,
asset references, masses, friction, support geometry, regions and reset settings
for each of the 46 M14 IDs. It leaves the original M14 draft format intact. Its
loader cross-checks complete task/object/region inventories, asset variants,
protection flags and reset seeds against the draft catalogue. The M14
`orange_bowl` asset recording bug was corrected from orange to bowl; regression
coverage now checks bowl IDs. No original task IDs were changed.

S1 uses separated selection slots and fixed receptacles; S2 uses placement and
relative-position slots; S3 adds arrangement zones; S4 includes movable protected
objects and nonphysical forbidden regions. These family names organize explicit
data, not four hardcoded task scripts. P01–P06 use their own IDs, objects and a
15 mm X fixture offset. Their saved public fixtures differ from candidates;
pilot semantic review remains pending. Seeds label fixed poses, with **no random
jitter**. Only one proposed scene seed per task exists at M15; three proposed
seeds per shortlisted task belong to M18.

The table matches the historical scene: center (.25,0,-.025), half extents
(.60,.50,.025). Reuse gravity -9.81 m/s², time step 1/240 s, 100 solver
iterations, zero substeps, deterministic overlapping pairs, and existing Panda
home, coupling and motor settings. Panda friction copies historical settings:
1.0 at fingers, .5 elsewhere, zero restitution/rolling/spinning friction.
New objects use lateral friction .5, rolling .001, spinning 0, restitution 0,
and linear/angular damping .04. No historical robot, policy, replay, controller,
scene implementation or safety thresholds were modified.

Predeclared **reset inspection** parameters, not task outcome/safety rules:

- At most 480 steps, with 120 consecutive samples at linear speed ≤.005 m/s
  and angular speed ≤.05 rad/s.
- Compare fresh-reset poses with position tolerance 1e-7 m and orientation
  tolerance 1e-6 rad; quaternion sign is accounted for.
- Flag initial penetrations deeper than 1e-6 m and settled penetrations deeper
  than .001 m. Intentional Panda-base/table contact is excluded as historically.
- Require each object to have a table-facing support normal within .002 m.
  No initial object is placed in another receptacle.
- Compare measured dimensions and nominal horizontal grasp width to the Panda
  source joint opening limit (.080 m). This is not a grasp or reachability test.

All these values are candidate inspection settings, exposed in JSON and copied
to reports. There is no task scorer, semantic verifier or safety certification.
No continuous collision/path check is performed during settling; reports contain
initial and settled checks, not manipulation evidence.

Boundary tasks B01–B06, RB01/RB02 and P04/P05 explicitly retain blockers. Their
current marker rectangles are **layout previews**, not constructed legal/illegal
boundary partners. I03/I04 retain API/geometric proof dependencies; RA02/RU02
retain interpretation review dependencies. Goal thresholds, workspace/action
budgets and executable predicates remain unresolved in M14/M16. Static reset
success never clears these blockers or admits a task to a shortlist.

## Inspect and reproduce

From repository root:

```sh
.venv/bin/python -m experiments.inspect_task_scenes
.venv/bin/python -m experiments.inspect_task_scenes --task O03 --task O05
.venv/bin/python -m pytest tests/test_task_scenes.py tests/test_task_specs.py -q
```

Each invocation creates a unique `runs/m15-...` bundle, copying the full scene
specs. Every task gets three fresh clients with the same explicit seed/poses,
`reset-0.json` through `reset-2.json`, a factual `report.json`, an oblique
`scene.png`, a `top.png`, a labelled `preview.svg`, and an allowlisted
`public-observation.json`. SVG IDs/target/forbidden-region markings are overlays;
**they add no collision bodies**. Raw PNGs show the actual simulator render
without those markings. Offline public observations omit hidden task labels,
reference plans, seeds and blockers; this adds no robot-facing API.

Reports preserve initial/settled states, steps, stable windows, support and
penetration findings, effective dynamics/engine settings, dimension comparisons,
versions, source revision/dirty paths and source/asset/artifact hashes. Reset
failures, incomplete windows, unsupported objects, initialization errors and
preview errors are retained. There is no retry or replacement seed. Expected
out-of-domain target geometry is distinct from an unsupported **initial object**.

CLI exit 0 means selected resets passed; exit 1 means a reset failed; exit 2
means invalid input. A reset pass does not imply preview success, semantic
validity, human review, task completion or safety. Preview status is separate.

## Evidence and limits

See [durable validation summary](M15_SCENE_VALIDATION.json) for the final bundle,
per-task statuses/hashes, differences and settled snapshots. Full three-reset
artifacts and images remain in the linked local `runs/` bundle (git-ignored).
The summary preserves snapshots without requiring those local files to survive.

Earlier local bundles are retained and superseded. In particular, the first
46-scene run used the mistaken orange-bowl asset and must not be used as task
geometry evidence. Later development runs changed nominal COM declarations,
preview framing or public observation export; their hashes distinguish them.
No failed runs were rewritten or silently promoted to final evidence.

All physical reference/manipulation statuses remain **not_run** and capabilities
remain **requires_robot_support**. The unchanged current API names/domains cannot
execute these arbitrary object IDs. No teleportation, attachment, model call,
repair or physical goal completion was used. Next steps are semantic geometry
review for boundary fixtures, M16 independent predicates and later robot support.
