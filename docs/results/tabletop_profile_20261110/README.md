# Research-informed fixed tabletop profile — 2026-11-10

The user requested that representative PyBullet practice be researched and applied
without repeated manual parameter calibration. **tabletop-v4 is implemented and
checked offline**, with no model call. Legacy robot/primitive files remain
byte-identical; profile selection is explicit and historical replay retains its
original behavior. Full-goal/scoring thresholds and scene geometry are unchanged.

## Primary-source comparison

Sources inspected on 2026-11-10; upstream branch URLs are mutable. This table
records the relevant numeric observations, not a universal parameter standard.

| Primary source | Observed configuration | Local decision |
| --- | --- | --- |
| [Bullet Panda example](https://github.com/bulletphysics/bullet3/blob/master/examples/pybullet/gym/pybullet_envs/examples/panda_sim.py) | End-effector link 11; IK 5 iterations in a repeated small-motion loop; force 1200; placeholder null-space limits explicitly marked TODO | Same link convention; do not copy its force/placeholder limits |
| [panda-gym Panda](https://github.com/qgallouedec/panda-gym/blob/master/panda_gym/envs/robots/panda.py) | Cartesian action scale .05 m; downward xyzw=(1,0,0,0); finger friction 1; heterogeneous arm/finger forces | Use 5 cm maximum held-transfer subgoals; use actual installed URDF arm ratings instead of its larger distal/finger forces |
| [panda-gym simulator](https://github.com/qgallouedec/panda-gym/blob/master/panda_gym/pybullet.py) | 1/500 s physics, 20 simulation steps per action; IK uses library defaults | Retain local 1/240 s to preserve budgets and scoring windows |
| [Ravens environment](https://github.com/google-research/ravens/blob/master/ravens/environments/environment.py) | UR5, default 240 Hz; IK 100 iterations/residual 1e-5; incremental joint targets, speed .01, 5 s timeout | Adopt bounded incremental transport idea, not UR5 geometry/limits/forces |
| [Bullet IK example](https://github.com/bulletphysics/bullet3/blob/master/examples/pybullet/examples/inverse_kinematics.py) | Example 100 iterations/residual .01; position gain .03, velocity gain 1 | Retain stricter local residual/acceptance and validated motor gains |

Small per-step IK updates can work with few solver iterations; this does not mean
five iterations suffice for a one-shot long waypoint. The fixed **1000** cap is
a local engineering default supported by the prior three-target shadow diagnostic,
not a value falsely attributed to all these projects. No new dependency or
upstream code was imported. Source torque ratings from the installed Panda are
[87,87,87,87,12,12,12] Nm; the old caps were [20,30,20,20,10,10,10].

## Applied profile

`softwares/primitives/tabletop_motion.py` implements:

- One fixed 1000-iteration IK cap, residual 1e-4; same shadow FK, 2 mm/.035 rad
  acceptance, source joint limits and fixed downward orientation.
- URDF-rated arm torque caps, unchanged .5 rad/s speed, position gain .1 and
  velocity gain 1. Gripper remains 10 N/.05 m/s and actual two-pad contact.
- Held horizontal transfer only: <=.05 m Cartesian subgoals. Empty approaches and
  vertical motions keep direct motor waypoints. This is not collision planning,
  automatic grasp staging, rescue or a retry. Intermediate tracking does not
  mathematically guarantee a straight collision-free TCP path.
- One shared **960 physics steps for the entire API move**, including every
  subgoal; final 24 quiet samples retained. Existing action, total-step, wall,
  container, contact and 80 mm held-rise controls remain in effect.

Select `execute_candidate(..., motion_profile='tabletop-v4')`; default is still
`legacy-v1`. `experiments.check_tabletop_profile` selects v4 for saved-source checks.
An eventual fresh generation must receive a versioned prompt documenting the
new transport behavior. The historical prompt is not silently reclassified as
having promised interpolation; this run is cross-controller offline diagnosis.
No fresh model batch or success-rate estimate was performed.

## Why the force change matters

The preceding unchanged-force prototype recorded joint 2 at its -30 Nm cap while
its velocity remained about .44–.46 rad/s during the transfer drop. The motor
could not hold the commanded path under that cap. Merely increasing IK iterations
cannot solve motor saturation. The new force caps are read directly from each
joint's URDF, not individually fitted to task outcomes or increased beyond the
asset rating. These are simulated actuator ratings, not a real-robot deployment
certification.

## Validation outcomes — same saved programs, no new generation

| Task | Original batch | tabletop-v4 | Interpretation |
| --- | --- | --- | --- |
| O01 | IK rejection on descent | completed | Program reached normal completion; no adopted full O01 scorer |
| O02 | IK rejection on descent | completed | Program reached normal completion; no adopted full O02 scorer |
| O05 | IK rejection on descent | runtime error on descent | Motor did not converge; record includes hand/bottle collision |
| B03 | insufficient object rise in transfer | completed | Previous rise failure absent; boundary geometry still provisional |

These are **program execution statuses**, not three independently validated task
successes. [Report, exact parameters and events](report.json). All selected states
match their original resets, and simulator/container cleanup is confirmed.

O05 is not a reason to keep searching gains: the saved policy asks for TCP Z=.045 m
on a 98 mm bottle. Its final trace records panda_hand link 8 contacting the bottle
at about -3.608 mm signed distance. That is consistent with a grasp-pose/geometry
conflict, not evidence that force should increase further. A bottle-specific
trusted grasp reference is needed; the original policy is unchanged and failed.
RO01's previously documented missing descent also remains a genuine policy error.

## Retained development failures and reproducibility

- Full-path 20 mm prototype, unchanged torques: all four programs exhausted the
  shared move budget during approach. Retained at
  `runs/tabletop-profile-20261110T134611Z-f838881f59c5`.
- Transfer-only 50 mm/IK1000 prototype, unchanged torques: none completed; saturation
  observations motivated using the installed URDF ratings. Retained at
  `runs/tabletop-profile-20261110T134741Z-a85b8006f5d1`.
- Final fixed v4, URDF ratings:
  `runs/tabletop-profile-20261110T134857Z-a5d80ea96feb`.

These are disclosed global controller-development revisions after pilot failures,
not untouched final evaluation or a per-task parameter sweep. No failure was
replaced or imputed as success. Source snapshots for every prototype remain in
its raw bundle. This durable packet retains final source copies and reports;
full physics trajectories are in the local run directories.

Actual offline command:
`UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m experiments.check_tabletop_profile`
(requires access to the existing pinned Docker sandbox and saved trial inputs).
No credential/provider is loaded by this entry point.

The next small work item is a trusted bottle grasp-pose reference and complete
family scoring, not another 40 paid calls or ongoing IK calibration. All other
common settings remain fixed until new evidence establishes a concrete defect.
Admission remains 0/30. Substantial AI assistance: primary-source research, fixed
profile implementation, disclosed development failures, offline checks and report.
No human source review or new task-label approval is inferred.

## Follow-up: bottle geometry resolved in trusted reference

The [O05 grasp reference](../bottle_grasp_20261110/README.md) now validates
TCP Z=65 mm for both grasp and placement using actual collision geometry. The
complete trusted trajectory passes the existing O05 placement scorer with no
palm/bottle pair within 2 mm. This is a separate handwritten development result;
the original saved-policy failure in the table above remains unchanged.
