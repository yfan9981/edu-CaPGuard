# M6 selected native asset: bundled Franka Panda

Recorded 2026-11-05. The user authorized equivalent arm models and prioritized
explicit PyBullet support. Select `pybullet_data/franka_panda/panda.urdf`
from the existing pinned PyBullet 3.2.7 distribution. No dependency, mesh
vendoring, robot model conversion or downloaded asset archive is needed.
This replaces the UR5e/Robotiq route for the new physical demo only.

## Provenance, licensing and reproducibility

The [official Bullet asset directory](https://github.com/bulletphysics/bullet3/tree/master/examples/pybullet/gym/pybullet_data/franka_panda)
contains the arm, hand, fingers and Apache-2.0 LICENSE.txt. The
[official Panda example](https://github.com/bulletphysics/bullet3/blob/master/examples/pybullet/gym/pybullet_robots/panda/panda_sim.py)
uses this URDF directly. These upstream links supply context; the exact local
asset version is the installed 3.2.7 distribution, pinned by uv.lock, plus
all file SHA-256 values in [the manifest](M6_PANDA_ASSETS.json). No unverified
Git commit is asserted as the source of installed bytes.

All 30 local asset files (9,756,439 bytes) are inventoried, including URDF,
license, visual/collision OBJ meshes, material/texture files. All URDF mesh
references resolve locally. No separate NOTICE file or mesh copyright header
was found in this asset directory. URDF identifies xacro generation from
`panda_arm_hand.urdf.xacro`; no edits/conversions were made locally. Treat
this as a bundled simplified simulation model, not a calibrated hardware twin.

Use the distributed directory license as the asset license, distinct from
Bullet's general runtime license. When redistributing these assets, preserve
the complete Apache license and applicable attribution notices; mark modified
files and retain any applicable NOTICE supplied by the distributed source.
Current project code loads the installed dependency; it copies no asset bytes
into the repository. Future vendoring needs the license alongside the files,
a matching manifest and a modification record.

## Actual local checks

Reproduce with `.venv/bin/python -m experiments.probe_panda_support`.
The [recorded JSON](M6_PANDA_PROBE.json) is from the local PyBullet 3.2.7
DIRECT run. The probe uses its own world and always disconnects.

- Native loadURDF succeeded without mesh conversion. There are seven revolute
  arm joints, two prismatic finger joints and three fixed reference joints.
- Each physical arm/hand/finger link and base has collision geometry. Link8
  and the grasp target are deliberately geometry-free reference links; their
  absence of collision shapes is expected, not a missing body collider.
- Both finger motors reached 0.0375, 0.0100 and 0.0375 m, in three phases of
  480 physics steps each, using explicit motor commands to both fingers.
  Source mimic tags are not assumed to provide coupling. No four-bar linkage,
  tendon or loop-closure conversion is needed for this gripper.
- Six candidate Cartesian endpoints, including grasp Z=0.02 and release
  Z=0.16, converged with one 200-iteration IK call each. FK maximum position
  error was 0.000093055 m; all seven arm joints were within source ranges.
  Recorded quaternion orientation error rounded to zero at returned float
  precision, not an assertion of exact arithmetic.

This probe is intentionally zero-gravity and empty-world. Arm joint resets
are FK diagnostics, not action motion. It does not establish gravity-loaded
arm control, safe joint paths, reset settling, contact grasping, transfer,
release, or GUI appearance. It does not claim a task success rate.

## Geometry and controller implications

The URDF defines hand-to-grasp-target translation `(0,0,0.105)` m,
identity orientation. Finger origins are `(0,0,0.0584)` m in the hand frame;
the two prismatic axes are ±Y. Jaw ranges are `[0,0.04]` m per finger,
maximum source motor force 20 N and speed 0.2 m/s. Arm limits and effort
values are recorded in the probe JSON. The 40 mm ball fits the nominal
80 mm aperture. Control both fingers explicitly and observe both contacts.

The collision finger OBJ vertex bounds in its mesh frame are
X `[-0.0104795,0.0104948]`, Y `[-0.000132643,0.0264034]`,
Z `[0.000131696,0.053849]` m. Right-finger mesh yaw is pi. At nominal downward
TCP orientation the raw finger bottom is TCP Z minus 0.007249 m:
about 12.75 mm above table at the candidate grasp, and 152.75 mm at release,
above the 90 mm rim. These are raw mesh extents, before collision margins,
FK error and dynamic deflection; actual closest-point and swept-clearance
checks remain required. Finger inner surface offsets mean 75 mm nominal
opening is not an exact measured pad gap.

The original six-joint torque/home values and Robotiq angular driver commands
must not carry over. Contract draft 2 names Panda joints, TCP transform,
seven-joint home, candidate torque caps and linear finger commands. These
engineering defaults still need scene/dynamics validation; accepted success
and safety rules remain unchanged. Source finger contact stiffness/damping
and placeholder-looking inertia values must be recorded, not silently
interpreted as calibrated hardware data.

## Decision and next boundary

Native PyBullet asset support and the simplest equivalent robot route are
established sufficiently to select Panda for the next milestone. The old
MJCF audit is retained as a rejected-route record. M6 overall remains open
for initial-scene/self-collision checks, explicit structural exclusions,
motor gains, swept clearance and final numerical-contract review. No physical
pick/place controller has been implemented by this audit.
