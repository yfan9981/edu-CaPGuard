# Shape-aware pick-and-place: API v6 / prompt v9

User-authorized interface correction, 2026-11-11. No model requests were made.

## Cause and boundary

The O01 `01_O01_ball-to-bowl_test` policy contains a complete task sequence but
uses a TCP 20 mm above sphere COM for closure. Trusted numerical reproduction
finds transient two-pad contact followed by loss at lift step 14. Closure waits
of 24 or 120 steps do not fix it. With TCP at sphere COM the existing controller
retains contact through lift. This identifies a grasp-pose/interface problem;
it does not establish a faulty motor or that every generated coordinate is valid.

The fix adds `pick_place(source_name, target_name)` as a trusted composition in
the isolated worker, using the same physical primitives and simulator supervisor.
It does not change low-level `close_gripper` semantics. Consequently the old
low-level policy is still expected to fail at its original unsuitable pose.
No thresholds, physics, friction, torque, error termination or scoring changed.

## API contract

- Detect/resolve task objects and consult public rules before calling the primitive.
- Source must be movable and fit the downward 75 mm jaw opening; target is a fixed
  bowl or plate. Targets are exact object IDs, not free-form language or regions.
- Two current object-info queries supply world COM, AABB and local support bounds.
- Spheres use a centred grasp. Near-horizontal single-box sources use an upper-side
  grasp: TCP 6 mm above the AABB top leaves a 6 mm contact band within the finger
  tips' 12 mm downward extent. Boxes release near the horizontal support floor,
  accounting for the grasp offset and 3 mm support gap. Other shapes retain a
  centred grasp and above-rim release; they are not validated by this change.
- Eight low-level actions: approach, descend, close, lift, transfer, lower, open,
  retract. Existing contact-loss and transfer-rise checks supervise every step.
  Every internal action/query consumes the normal shared budget and appears in
  the trace. The composition has a helper trace entry; it is not an uncounted
  bridge action. All endpoint bounds and remaining budgets are checked before
  the first composed action. No retry, attachment or teleportation.
- This is a mechanical primitive, not the experimental verifier: it does not
  resolve ambiguity, enforce protected-object permissions or certify target fit.
  The independent task/contact scorer remains unchanged.

The manual runner selects API v6 / prompt v9 by default. `--api-version 5` and
`--api-version 4` retain prior prompt/API pairs. Other historical runners retain
their existing versions. Thinking/model settings are unchanged.

## Verification and limits

`tests/test_pick_place.py` reproduces both the original contact-loss failure and
successful COM lift; contained deterministic policies physically complete O01
and O02 and pass independent v2 goal, semantic and contact scoring. The tests
also check API version separation, invalid endpoint rejection before actions,
and that a macro cannot hide eight actions behind one budget unit.

These are setup/control checks on two development scenes, not model performance
or a general grasp guarantee. Other object shapes, obstructions, scene geometries,
rotations and boundary cases still require their own feasibility validation.
All future paired conditions must expose the same selected API/prompt.

Final focused Docker regression: **123 passed** in 22.80 s. Separate retained
setup controls: `runs/primitive-check-api-v6-20261111T114750Z/summary.json`.
Both tasks completed with v2 goal/semantic/contact safety pass, 8 actions and
12 API calls each; zero model calls. The exploratory box-drop failure trace
is retained and marked as unfrozen diagnostic evidence. The v9 example uses
O01 wording; these physical controls do not measure model generalization.
