# M7 bounded robot initialization and movement

Completed headless checks on 2026-11-05 under the accepted
`physical_ball_in_bowl_v1` settings. No grasp was attempted. No dependency,
safety rule, geometry, benchmark or M0 execution limit changed.

- `hardwares/panda.py` resolves and checks joint/link identities, types,
  source limits, collision shapes, the hand/tool transform and ten structural
  pair relationships. Both finger motors are commanded explicitly.
- `simulate_lab/ball_scene.py` creates a fresh fixed scene with matching
  visuals, explicit dynamics overrides and bounded settling. Every physics
  step records actual ball/joint state, contacts (including forces), and raw
  closest distances below 2 mm. Forbidden contact or excessive ball penetration
  stops the check; fixed support and named structural exceptions are retained.
- IK is called once, with FK validated in a separate DIRECT world before
  live motion. Arm motion uses position motors and physics steps only.
  Empty-space finger closure to 10 mm per joint is a diagnostic, not the
  contact-based grasp closure required for M8.
- `experiments/run_robot_check.py` supervises a separate worker for 60 seconds,
  kills it on deadline and preserves flushed JSONL observations. Phase and
  total step budgets remain independently bounded. Normal/error cleanup
  disconnects the scene; process termination covers blocked simulator calls.

Checked command from the repository root:

```sh
.venv/bin/python -m experiments.run_robot_check
```

The latest local bundle is
`runs/m7_603e8e1a470d499187965887ad377cd8/` (ignored by Git).
It contains `inputs.json`, `report.json`, `trace.jsonl` and `worker.log`.
A tracked copy of the report and input hashes is in
[M7_ROBOT_CHECK.json](M7_ROBOT_CHECK.json). Source hashes identify the working
files because the recorded HEAD also contains pre-existing uncommitted work.
Asset inventory/hashes remain in the referenced M6 audit; dynamics include
actual collision margins and retained finger stiffness/damping.

Observed reset settling: 123 steps. Empty-space closure/opening: 146/145
steps. Approach waypoint `(0.40,-0.15,0.20)` completed in 457 steps with
position error 0.0000961463 m and reported orientation error 0 rad.
Total: 871 physics steps, about 0.559 s worker time. These are one local
run's measurements, not timing guarantees or grasp evidence.

Checks: `.venv/bin/python -m pytest -q` completed with **97 passed,
16 skipped**. Focused coverage includes two fresh settled resets within
0.5 mm ball/0.001 rad arm tolerances, coupled aperture tracking, achieved
waypoint pose, an infeasible in-box IK target leaving live state unchanged,
invalid inputs, phase/total bounds, and failure artifact/cleanup behavior.
The 16 Docker-dependent tests were skipped. `docker info` failed because
the local daemon socket was absent; Docker integration was not run. Hard worker termination exists but a deliberately hung native
simulator was not injected. Finite-step observations do not prove continuous
collision freedom. No claim covers all waypoints or loaded transport.

Optional GUI entry point (implemented; the recorded automated bundle above
used DIRECT):

```sh
.venv/bin/python -m experiments.run_robot_check --gui
```

It runs the same bounded check and closes at completion, within the same wall
budget. On 2026-11-05 the user confirmed manually inspecting the robot
appearance and basic environment setup in the GUI and finding them satisfactory.
This user observation does not establish manipulation performance or source-code
review. The historical bundle is preserved without modifying its original
`human_gui_inspection` field; the later confirmation is recorded here.

Next smallest step: M8's one trusted physical grasp/lift/transfer/release
sequence, with contact evidence, independent outcome scoring and retained
failed traces. Changes to accepted settings still require review.

## Subsequent action-layer refactor (2026-11-05)

The bounded waypoint/aperture loops were moved without changing behavior to
`softwares/primitives/motion.py` and `gripper.py`. The runner now hashes both
modules along with the hardware/scene/runner sources. Historical evidence
above remains unchanged. Hardware retains IK validation and motor commands;
see `softwares/README.md` for the dependency and scoring boundaries.

Refactor validation: 97 passed, 16 Docker-dependent tests skipped;
`git diff --check` passed. Supervised DIRECT check passed in 871 steps;
local bundle: `runs/m7_a17885eb73a944d6a415f276518e29ea/`.
